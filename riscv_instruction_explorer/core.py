from __future__ import annotations

import json
import re
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Iterable

EXTENSIONS_REPO_URL = "https://github.com/rpsene/riscv-extensions-landscape"
ISA_MANUAL_REPO_URL = "https://github.com/riscv/riscv-isa-manual"
EXTENSIONS_REPO_NAME = "riscv-extensions-landscape"
ISA_MANUAL_REPO_NAME = "riscv-isa-manual"

SINGLE_LETTER_EXTENSIONS = set("ABCDFGHIMNPQSUVX")
FALSE_POSITIVE_TOKENS = {
    "Sha",
    "Sign",
    "Source",
    "Subsequent",
    "Such",
    "Supervisor",
}
MANUAL_EXTENSION_PATTERNS = (
    re.compile(r'^=+\s+["`]?([A-Za-z0-9]+)["`]?\s+(?:Standard\s+)?Extension\b'),
    re.compile(r'^=+\s+([A-Za-z0-9]+):\s+Extension\b'),
    re.compile(r"\b([A-Z][A-Za-z0-9]*)\s+extension(?:s)?\b"),
    re.compile(r"\|\*([A-Za-z0-9]+)\*\s*\|"),
    re.compile(r"ext:([a-z0-9]+)\[\]"),
)


@dataclass(frozen=True)
class CrossReferenceResult:
    matched: set[str]
    json_only: set[str]
    manual_only: set[str]


def ensure_repo(repo_dir: Path, repo_url: str, refresh: bool = False) -> None:
    repo_dir = repo_dir.resolve()
    git_dir = repo_dir / ".git"

    if git_dir.exists():
        if refresh:
            _run_git_command(["git", "-C", str(repo_dir), "pull", "--ff-only"])
        return

    repo_dir.parent.mkdir(parents=True, exist_ok=True)
    _run_git_command(["git", "clone", "--depth", "1", repo_url, str(repo_dir)])


def _run_git_command(command: list[str]) -> None:
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise RuntimeError("Git is required to fetch the upstream repositories.") from exc
    except subprocess.CalledProcessError as exc:
        message = exc.stderr.strip() or exc.stdout.strip() or "unknown git error"
        raise RuntimeError(f"Git command failed: {' '.join(command)}\n{message}") from exc


def find_instr_dict_path(extensions_repo: Path) -> Path:
    candidates = (
        extensions_repo / "src" / "instr_dict.json",
        extensions_repo / "instr_dict.json",
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"Could not find instr_dict.json under {extensions_repo}")


def load_instruction_entries(instr_dict_path: Path) -> dict[str, dict]:
    return json.loads(instr_dict_path.read_text(encoding="utf-8"))


def group_instructions_by_tag(entries: dict[str, dict]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for mnemonic, metadata in entries.items():
        for tag in metadata.get("extension", []):
            grouped[tag].append(mnemonic.upper())
    return {tag: sorted(mnemonics) for tag, mnemonics in grouped.items()}


def find_multi_extension_instructions(entries: dict[str, dict]) -> list[tuple[str, list[str]]]:
    overlaps = []
    for mnemonic, metadata in entries.items():
        tags = metadata.get("extension", [])
        if len(tags) > 1:
            overlaps.append((mnemonic.upper(), sorted(tags)))
    return sorted(overlaps, key=lambda item: item[0])


def summarize_tags(grouped: dict[str, list[str]]) -> list[tuple[str, int, str]]:
    return [
        (tag, len(mnemonics), mnemonics[0])
        for tag, mnemonics in sorted(grouped.items())
    ]


def normalize_json_tag(tag: str) -> set[str]:
    body = tag.lower()
    for prefix in ("rv32_", "rv64_", "rv_"):
        if body.startswith(prefix):
            body = body[len(prefix) :]
            break

    normalized = set()
    for piece in filter(None, body.split("_")):
        normalized.add(canonicalize_extension_token(piece))
    return normalized


def build_json_extension_set(entries: dict[str, dict]) -> set[str]:
    normalized = set()
    for metadata in entries.values():
        for tag in metadata.get("extension", []):
            normalized.update(normalize_json_tag(tag))
    return normalized


def canonicalize_extension_token(token: str) -> str:
    token = token.strip()
    if not token:
        raise ValueError("Extension token cannot be empty.")

    if len(token) == 1:
        return token.upper()

    if token.islower():
        return token[0].upper() + token[1:]

    return token[0].upper() + token[1:]


def looks_like_manual_extension(token: str) -> bool:
    if not token or token in FALSE_POSITIVE_TOKENS:
        return False

    if len(token) == 1:
        return token in SINGLE_LETTER_EXTENSIONS

    if not token.isalnum() or token.isupper():
        return False

    if token.startswith("Z"):
        if len(token) == 2:
            return token == "Zk"
        return True

    if token.startswith(("Sm", "Ss", "Sv", "Sh", "Sd", "Su", "X")):
        return len(token) > 2 or token == "X"

    return False


def extract_manual_extensions(src_root: Path) -> set[str]:
    found = set()
    for path in src_root.rglob("*.adoc"):
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
        found.update(extract_manual_extensions_from_lines(lines))
    return found


def extract_manual_extensions_from_lines(lines: Iterable[str]) -> set[str]:
    found = set()
    for line in lines:
        for pattern in MANUAL_EXTENSION_PATTERNS:
            for raw_token in pattern.findall(line):
                token = canonicalize_extension_token(raw_token)
                if looks_like_manual_extension(token):
                    found.add(token)
    return found


def cross_reference_extensions(
    json_extensions: set[str], manual_extensions: set[str]
) -> CrossReferenceResult:
    matched = json_extensions & manual_extensions
    return CrossReferenceResult(
        matched=matched,
        json_only=json_extensions - manual_extensions,
        manual_only=manual_extensions - json_extensions,
    )


def build_shared_extension_graph(entries: dict[str, dict]) -> dict[str, set[str]]:
    graph: dict[str, set[str]] = defaultdict(set)

    for metadata in entries.values():
        normalized = set()
        for tag in metadata.get("extension", []):
            normalized.update(normalize_json_tag(tag))

        for extension in normalized:
            graph.setdefault(extension, set())

        for left, right in combinations(sorted(normalized), 2):
            graph[left].add(right)
            graph[right].add(left)

    return {extension: set(neighbors) for extension, neighbors in sorted(graph.items())}


def render_summary_table(summaries: list[tuple[str, int, str]]) -> str:
    tag_width = max(len("Extension Tag"), *(len(tag) for tag, _, _ in summaries))
    count_width = max(len("Instruction Count"), *(len(str(count)) for _, count, _ in summaries))

    lines = [
        f"{'Extension Tag'.ljust(tag_width)} | {'Instruction Count'.ljust(count_width)} | Example",
        f"{'-' * tag_width}-+-{'-' * count_width}-+-{'-' * 7}",
    ]
    for tag, count, example in summaries:
        lines.append(f"{tag.ljust(tag_width)} | {str(count).ljust(count_width)} | {example}")
    return "\n".join(lines)


def render_multi_extension_list(overlaps: list[tuple[str, list[str]]]) -> str:
    if not overlaps:
        return "None"
    return "\n".join(f"{mnemonic}: {', '.join(tags)}" for mnemonic, tags in overlaps)


def render_cross_reference(result: CrossReferenceResult) -> str:
    json_only = ", ".join(sorted(result.json_only)) or "None"
    manual_only = ", ".join(sorted(result.manual_only)) or "None"
    return "\n".join(
        [
            f"{len(result.matched)} matched, {len(result.json_only)} in JSON only, {len(result.manual_only)} in manual only",
            "",
            "Extensions present in instr_dict.json but not mentioned in the ISA manual:",
            json_only,
            "",
            "Extensions mentioned in the ISA manual but not present in instr_dict.json:",
            manual_only,
        ]
    )


def render_graph_adjacency(graph: dict[str, set[str]]) -> str:
    lines = []
    for extension in sorted(graph):
        neighbors = ", ".join(sorted(graph[extension])) or "(no shared instructions)"
        lines.append(f"{extension}: {neighbors}")
    return "\n".join(lines)


def render_graph_dot(graph: dict[str, set[str]]) -> str:
    lines = ["graph shared_extensions {"]
    for extension in sorted(graph):
        lines.append(f'  "{extension}";')

    edges = set()
    for extension, neighbors in graph.items():
        for neighbor in neighbors:
            edges.add(tuple(sorted((extension, neighbor))))

    for left, right in sorted(edges):
        lines.append(f'  "{left}" -- "{right}";')

    lines.append("}")
    return "\n".join(lines)


def write_outputs(
    output_dir: Path,
    summary_table: str,
    overlaps: list[tuple[str, list[str]]],
    cross_reference: CrossReferenceResult,
    graph: dict[str, set[str]],
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)

    report_path = output_dir / "report.txt"
    graph_text_path = output_dir / "shared_extensions.txt"
    graph_dot_path = output_dir / "shared_extensions.dot"

    report_text = "\n".join(
        [
            "Tier 1 - Instruction Summary",
            "============================",
            summary_table,
            "",
            f"Instructions in multiple extensions: {len(overlaps)}",
            render_multi_extension_list(overlaps),
            "",
            "Tier 2 - ISA Manual Cross Reference",
            "===================================",
            render_cross_reference(cross_reference),
        ]
    )

    report_path.write_text(report_text, encoding="utf-8")
    graph_text_path.write_text(render_graph_adjacency(graph), encoding="utf-8")
    graph_dot_path.write_text(render_graph_dot(graph), encoding="utf-8")

    return {
        "report": report_path,
        "graph_text": graph_text_path,
        "graph_dot": graph_dot_path,
    }
