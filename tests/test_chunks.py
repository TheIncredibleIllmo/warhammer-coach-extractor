"""python3 -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ask


def book(*pages):
    """Text with page marks, the way load_chunks expects it."""
    return "start" + "".join(f"\n[PDF page {n}]\n{body}" for n, body in enumerate(pages, 1))


class ChunkTests(unittest.TestCase):
    def load(self, files, **options):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(ask, "DATA_DIR", Path(folder)):
            for name, text in files.items():
                (Path(folder) / name).write_text(text)
            return ask.load_chunks(**options)

    def test_each_long_page_is_its_own_chunk(self):
        chunks = self.load({"x.txt": book("a" * 100, "b" * 100)})
        self.assertEqual([("x.txt, page 1", "a" * 100), ("x.txt, page 2", "b" * 100)], chunks)

    def test_nearly_empty_pages_are_left_out(self):
        self.assertEqual([("x.txt, page 1", "a" * 100)], self.load({"x.txt": book("a" * 100, "b")}))

    def test_legends_only_come_when_asked_for(self):
        self.assertEqual([], self.load({ask.LEGENDS: "old"}))
        self.assertEqual([(ask.LEGENDS, "old")], self.load({ask.LEGENDS: "old"}, legends=True))


if __name__ == "__main__":
    unittest.main()
