"""python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ask


class RankingTests(unittest.TestCase):
    def test_a_rare_word_counts_more_than_a_common_one(self):
        # Both passages below match one word each. Only the weight of the rare word puts the last one first.
        chunks = [("b", "harbor boat"), ("c", "harbor boat"), ("a", "crane boat")]
        self.assertEqual(ask.search("harbor crane", chunks, 1), [("a", "crane boat")])

    def test_a_short_passage_goes_before_a_long_one(self):
        chunks = [("long", "crane rope sail mast deck hull"), ("short", "crane")]
        self.assertEqual(ask.search("crane", chunks, 2)[0], ("short", "crane"))

    def test_one_and_many_are_the_same_word(self):
        self.assertEqual(ask.words("Boats and a boat"), ["boat", "boat"])


if __name__ == "__main__":
    unittest.main()
