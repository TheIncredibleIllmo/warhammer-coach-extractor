"""python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_datasheet as sheet


def line(text, y):
    return {"t": text, "y": y, "x": 0, "h": 10, "w": 50}


class BlockTests(unittest.TestCase):

    def test_weapon_names_joins_abilities_on_a_second_line(self):
        self.assertEqual(sheet.weapon_names([line("Test rifle", 0), line("[HEAVY]", 12), line("Test blade", 60)]),
            [{"t": "Test rifle [HEAVY]", "y": 5, "banner": []}, {"t": "Test blade", "y": 65, "banner": []}])

    def test_paragraphs_joins_lines_that_are_close(self):
        self.assertEqual(sheet.paragraphs([line("Stand Firm: Hold the", 0), line("line.", 12)]),
            ["Stand Firm: Hold the line."])

    def test_paragraphs_starts_again_at_a_new_ability(self):
        self.assertEqual(sheet.paragraphs([line("Stand Firm: Hold.", 0), line("Run Fast: Move.", 12)]),
            ["Stand Firm: Hold.", "Run Fast: Move."])


if __name__ == "__main__":
    unittest.main()
