"""python3 -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ask


class AskTests(unittest.TestCase):
    def test_words_drops_small_words_and_plurals(self):
        self.assertEqual(ask.words("What are the Phases of a turn?"), ["phase", "turn"])

    def test_words_keeps_the_plus_of_a_roll(self):
        self.assertEqual(ask.words("a 4+ save"), ["4+", "save"])

    def test_search_puts_the_best_match_first(self):
        chunks = [("a", "move the unit"), ("b", "charge roll charge roll"), ("c", "shoot")]
        self.assertEqual(ask.search("charge roll", chunks, 2), [("b", "charge roll charge roll")])

    def test_search_gives_no_more_than_the_limit(self):
        chunks = [("a", "charge"), ("b", "charge roll"), ("c", "charge again")]
        self.assertEqual(2, len(ask.search("charge", chunks, 2)))

    def test_search_without_a_match_is_empty(self):
        chunks = [("a", "charge"), ("b", "charge roll"), ("c", "charge again")]
        self.assertEqual([], ask.search("morale", chunks, 2))


    def test_load_chunks_skips_other_factions(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            for file in ("core-rules/x.txt", "custodes/y.txt", "space-marines/z.txt"):
                (folder / file).parent.mkdir()
                (folder / file).write_text("hello")
            with mock.patch.object(ask, "DATA_DIR", folder):
                self.assertEqual([("core-rules/x.txt", "hello"), ("custodes/y.txt", "hello")], ask.load_chunks(faction="custodes"))


if __name__ == "__main__":
    unittest.main()
