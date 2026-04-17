# RISC-V Instruction Set Explorer

This project solves the RISC-V Mentorship Coding Challenge as a small standalone Python CLI.

## What it does

- Reads `instr_dict.json` from the RISC-V Extensions Landscape repository.
- Groups instructions by extension tag and prints a summary table with counts and an example mnemonic.
- Lists instructions that belong to more than one extension tag.
- Clones or refreshes the official RISC-V ISA manual repository and scans the `src/` AsciiDoc sources for extension references.
- Normalizes extension naming so tags such as `rv64_zba` can be compared to manual names such as `Zba`.
- Generates a text report plus a shared-extension graph in both adjacency-list and Graphviz DOT formats.
- Includes unit tests for the parsing, grouping, normalization, and cross-reference logic.

## Requirements

- Python 3.10+
- Git
- Internet access the first time you run the program, unless the two upstream repos are already cloned under `vendor/`

## Installation

No third-party Python packages are required.

## How to run

From the repository root:

```bash
python -m riscv_instruction_explorer
```

To refresh existing clones before running:

```bash
python -m riscv_instruction_explorer --fetch
```

## How to test

From the repository root:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

## Generated files

- `outputs/report.txt`: Tier 1 and Tier 2 report.
- `outputs/shared_extensions.txt`: text graph showing which normalized extensions share instructions.
- `outputs/shared_extensions.dot`: Graphviz DOT version of the same graph.

## Sample output

Example summary line:

```text
rv_zba | 4 instructions | e.g. SH1ADD
```

After running the program in this workspace, a full sample run is captured in `sample_output.txt`.
The sample run captured on April 17, 2026 reported `56 matched, 20 in JSON only, 103 in manual only`.

## Repository layout

- `riscv_instruction_explorer/`: CLI and core parsing/cross-reference logic.
- `tests/`: unit tests.
- `outputs/`: generated report and graph artifacts included as sample deliverables.
- `sample_output.txt`: full console output from a real run.

## Assumptions and design decisions

- Tier 1 groups instructions by the raw extension tags exactly as they appear in `instr_dict.json`.
- Tier 2 compares normalized extension names derived from those tags. For example, `rv64_zba` is normalized to `Zba`, and combined tags such as `rv32_c_f` normalize to both `C` and `F`.
- The ISA manual scan uses AsciiDoc-aware regex patterns for headings, tables, prose references, and `ext:...[]` macros. This keeps the implementation lightweight and avoids pulling in a full parser.
- Some tags in `instr_dict.json` represent combined or implementation-oriented groupings, so the JSON/manual difference lists can still contain a few families or pseudo-tags that do not map one-to-one.
