"""python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_datasheet as sheet


class DatasheetTests(unittest.TestCase):
    def test_fix_tag_repairs_small_mistakes(self):
        cases = [
            ("rapid fre 2", "RAPID FIRE 2"),
            ("TORENT", "TORRENT"),
            ("anti-tank 4+", "ANTI-TANK 4+"),
            ("anti-heavi 4+", "ANTI-HEAVI 4+"),  # never "repaired" into another ability
        ]
        for input_val, expected in cases:
            with self.subTest(input_val=input_val):
                self.assertEqual(sheet.fix_tag(input_val), expected)

    def test_fix_label_rewrites_the_brackets(self):
        cases = [
            ("Test gun (heavy, blast]", "Test gun [HEAVY, BLAST]"),
            ("Test gun", "Test gun"),
        ]
        for input_val, expected in cases:
            with self.subTest(input_val=input_val):
                self.assertEqual(sheet.fix_label(input_val), expected)

    def test_clean_repairs_numbers(self):
        cases = [
            ("06", "D6"),
            ("DG", "D6"),
            ("3^", "3+"),
            ("12i", '12"'),
        ]
        for input_val, expected in cases:
            with self.subTest(input_val=input_val):
                self.assertEqual(sheet.clean(input_val), expected)

    def test_suspicious_marks_what_cannot_be_right(self):
        cases = [
            ("skill", "3+"),
            ("ap", "-1"),
            ("d", "D6+1"),
        ]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                self.assertFalse(sheet.suspicious(key, value))

        cases_true = [
            ("skill", "7+"),
            ("ap", "1"),
            ("T", "x"),
        ]
        for key, value in cases_true:
            with self.subTest(key=key, value=value):
                self.assertTrue(sheet.suspicious(key, value))

    def test_faction_of_finds_the_folder(self):
        cases = [
            ({"FACTION KEYWORDS": ["ADEPTUS CUSTODES"]}, "custodes"),
            ({}, None),
            ({"FACTION KEYWORDS": ["TEST PEOPLE"]}, "test-people"),
        ]
        for input_data, expected in cases:
            with self.subTest(input_data=input_data):
                self.assertEqual(sheet.faction_of(input_data), expected)

    def test_render_leaves_out_empty_sections(self):
        result = sheet.render("X", {"STATS": ["M 5"], "LEADER": []})
        expected = "DATASHEET: X\n\n## STATS\nM 5\n"
        self.assertEqual(result, expected)


if __name__ == "__main__":
    unittest.main()
