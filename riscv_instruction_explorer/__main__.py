from __future__ import annotations

import argparse
from pathlib import Path

from .core import (
    EXTENSIONS_REPO_NAME,
    EXTENSIONS_REPO_URL,
    ISA_MANUAL_REPO_NAME,
    ISA_MANUAL_REPO_URL,
    build_json_extension_set,
    build_shared_extension_graph,
    cross_reference_extensions,
    ensure_repo,
    extract_manual_extensions,
    find_instr_dict_path,
    find_multi_extension_instructions,
    group_instructions_by_tag,
    load_instruction_entries,
    render_cross_reference,
    render_multi_extension_list,
    render_summary_table,
    summarize_tags,
    write_outputs,
)


def _repo_has_expected_layout(repo_dir: Path, expected_relative_path: Path) -> bool:
    return (repo_dir / expected_relative_path).exists()


def parse_args() -> argparse.Namespace:
    project_root = Path(__file__).resolve().parent.parent
    default_vendor_root = project_root / "vendor"
    default_output_dir = project_root / "outputs"

    parser = argparse.ArgumentParser(
        description="Parse the RISC-V extensions landscape and cross-reference it with the ISA manual."
    )
    parser.add_argument(
        "--vendor-root",
        type=Path,
        default=default_vendor_root,
        help="Directory where the upstream repositories should be cloned.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=default_output_dir,
        help="Directory for generated reports and graph files.",
    )
    parser.add_argument(
        "--fetch",
        action="store_true",
        help="Refresh existing clones with git pull before generating the report.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    project_root = Path(__file__).resolve().parent.parent

    extensions_repo = args.vendor_root / EXTENSIONS_REPO_NAME
    manual_repo = args.vendor_root / ISA_MANUAL_REPO_NAME
    fallback_vendor_root = project_root / "vendor_ext"
    fallback_extensions_repo = fallback_vendor_root / EXTENSIONS_REPO_NAME
    fallback_manual_repo = fallback_vendor_root / ISA_MANUAL_REPO_NAME

    if not _repo_has_expected_layout(extensions_repo, Path("src/instr_dict.json")) and _repo_has_expected_layout(
        fallback_extensions_repo, Path("src/instr_dict.json")
    ):
        extensions_repo = fallback_extensions_repo

    if not _repo_has_expected_layout(manual_repo, Path("src")) and _repo_has_expected_layout(
        fallback_manual_repo, Path("src")
    ):
        manual_repo = fallback_manual_repo

    ensure_repo(extensions_repo, EXTENSIONS_REPO_URL, refresh=args.fetch)
    ensure_repo(manual_repo, ISA_MANUAL_REPO_URL, refresh=args.fetch)

    instr_dict_path = find_instr_dict_path(extensions_repo)
    entries = load_instruction_entries(instr_dict_path)

    grouped = group_instructions_by_tag(entries)
    summaries = summarize_tags(grouped)
    overlaps = find_multi_extension_instructions(entries)

    json_extensions = build_json_extension_set(entries)
    manual_extensions = extract_manual_extensions(manual_repo / "src")
    cross_reference = cross_reference_extensions(json_extensions, manual_extensions)

    graph = build_shared_extension_graph(entries)
    output_paths = write_outputs(
        output_dir=args.output_dir,
        summary_table=render_summary_table(summaries),
        overlaps=overlaps,
        cross_reference=cross_reference,
        graph=graph,
    )

    print("Tier 1 - Instruction Summary")
    print("============================")
    print(render_summary_table(summaries))
    print()
    print(f"Instructions in multiple extensions: {len(overlaps)}")
    print(render_multi_extension_list(overlaps))
    print()
    print("Tier 2 - ISA Manual Cross Reference")
    print("===================================")
    print(render_cross_reference(cross_reference))
    print()
    print("Generated files:")
    for label, path in output_paths.items():
        print(f"- {label}: {path}")


if __name__ == "__main__":
    main()
