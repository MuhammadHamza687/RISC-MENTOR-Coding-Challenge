import unittest

from riscv_instruction_explorer.core import (
    build_json_extension_set,
    build_shared_extension_graph,
    cross_reference_extensions,
    extract_manual_extensions_from_lines,
    find_multi_extension_instructions,
    group_instructions_by_tag,
    normalize_json_tag,
    summarize_tags,
)


class CoreTests(unittest.TestCase):
    def test_grouping_and_summary_use_uppercase_mnemonics(self) -> None:
        entries = {
            "add": {"extension": ["rv_i"]},
            "sh1add": {"extension": ["rv_zba"]},
            "addi": {"extension": ["rv_i"]},
        }

        grouped = group_instructions_by_tag(entries)
        summary = summarize_tags(grouped)

        self.assertEqual(grouped["rv_i"], ["ADD", "ADDI"])
        self.assertIn(("rv_zba", 1, "SH1ADD"), summary)

    def test_multi_extension_instructions_are_detected(self) -> None:
        entries = {
            "andn": {"extension": ["rv_zbb", "rv_zkn", "rv_zks"]},
            "add": {"extension": ["rv_i"]},
        }

        overlaps = find_multi_extension_instructions(entries)

        self.assertEqual(overlaps, [("ANDN", ["rv_zbb", "rv_zkn", "rv_zks"])])

    def test_json_tag_normalization_splits_combined_tags(self) -> None:
        self.assertEqual(normalize_json_tag("rv64_zba"), {"Zba"})
        self.assertEqual(normalize_json_tag("rv32_c_f"), {"C", "F"})
        self.assertEqual(normalize_json_tag("rv_svinval_h"), {"Svinval", "H"})

    def test_manual_extension_extraction_uses_ascii_doc_patterns(self) -> None:
        lines = [
            '=== "Zicsr" Extension for Control and Status Register (CSR) Instructions',
            "|*Zba* |*1.0* |*Ratified*",
            "The Zve32x extension depends on the Zicsr extension.",
            "This line mentions Such words but no valid extension.",
        ]

        found = extract_manual_extensions_from_lines(lines)

        self.assertTrue({"Zicsr", "Zba", "Zve32x"} <= found)
        self.assertNotIn("Such", found)

    def test_cross_reference_reports_only_differences(self) -> None:
        result = cross_reference_extensions(
            json_extensions={"I", "Zba", "Zicsr"},
            manual_extensions={"I", "Zicsr", "M"},
        )

        self.assertEqual(result.matched, {"I", "Zicsr"})
        self.assertEqual(result.json_only, {"Zba"})
        self.assertEqual(result.manual_only, {"M"})

    def test_json_extension_set_and_graph_are_normalized(self) -> None:
        entries = {
            "hinval_gvma": {"extension": ["rv_svinval_h"]},
            "c_flw": {"extension": ["rv32_c_f"]},
            "fli_h": {"extension": ["rv_zfh_zfa"]},
        }

        json_extensions = build_json_extension_set(entries)
        graph = build_shared_extension_graph(entries)

        self.assertTrue({"Svinval", "H", "C", "F", "Zfh", "Zfa"} <= json_extensions)
        self.assertEqual(graph["Svinval"], {"H"})
        self.assertEqual(graph["C"], {"F"})
        self.assertEqual(graph["Zfh"], {"Zfa"})


if __name__ == "__main__":
    unittest.main()
