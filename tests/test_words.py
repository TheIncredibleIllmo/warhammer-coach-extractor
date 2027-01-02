"""python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ask


class WordsTests(unittest.TestCase):
    def test_small_words_go_and_plurals_become_one(self):
        self.assertEqual(ask.words("What is the save of my Walkers?"), ["save", "walker"])

    def test_a_number_keeps_its_plus(self):
        self.assertEqual(ask.words("Hits on 4+"), ["hit", "4+"])


if __name__ == "__main__":
    unittest.main()
