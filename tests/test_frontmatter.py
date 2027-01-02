"""python3 -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common


class FrontmatterTests(unittest.TestCase):
    def test_a_draft_is_unverified_and_names_its_photos(self):
        header = common.frontmatter(["one.jpg", "two.jpg"], read_date="2026-01-31")

        self.assertIn("status: unverified\n", header)
        self.assertIn("read: 2026-01-31\n", header)
        self.assertIn("photos: one.jpg, two.jpg\n", header)


if __name__ == "__main__":
    unittest.main()
