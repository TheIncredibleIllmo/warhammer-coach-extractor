"""python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_datasheet as sheet

LOW = {"t": "KEYWORDS", "y": 50, "h": 10}
HIGH = {"t": "Keywords again", "y": 20, "h": 4}


class LineTests(unittest.TestCase):
    def test_tidy_repairs_the_inch_mark(self):
        cases = [
            ("Range 24i", 'Range 24"'),
            ("Move 6° away", 'Move 6" away'),
            ("within 12iR.", 'within 12" R.'),
            ("1in", "1in"),
            ("hit it", "hit it"),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(sheet.tidy(text), expected)

    def test_find_takes_the_highest_line(self):
        self.assertEqual(sheet.find([LOW, HIGH], "keywords"), HIGH)
        self.assertIsNone(sheet.find([LOW, HIGH], "wargear"))

    def test_centre_is_the_middle_of_the_line(self):
        self.assertEqual(sheet.centre(LOW), 55)


if __name__ == "__main__":
    unittest.main()
