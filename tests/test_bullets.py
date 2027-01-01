"""python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_datasheet as sheet


def line(text, y, x=0.1):
    return {"t": text, "x": x, "y": y, "h": 10}


class BulletTests(unittest.TestCase):

    def test_every_bullet_starts_a_paragraph(self):
        self.assertEqual(sheet.paragraphs([line("• one", 0), line("▪ two", 12)]), ["• one", "• two"])

    def test_a_bullet_further_right_is_a_sub_bullet(self):
        self.assertEqual(sheet.paragraphs([line("• one", 0), line("• inner", 12, 0.2)]), ["• one", "  - inner"])

    def test_a_banner_belongs_to_the_weapon_below_it(self):
        names = sheet.weapon_names([line("HUNTER: big", 0), line("Test rifle", 12), line("Test blade", 24)])
        self.assertEqual([n["t"] for n in names], ["Test rifle", "Test blade"])
        self.assertEqual([n["banner"] for n in names], [["HUNTER: big"], []])


if __name__ == "__main__":
    unittest.main()
