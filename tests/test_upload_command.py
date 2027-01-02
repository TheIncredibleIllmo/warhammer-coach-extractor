"""python3 -m unittest discover tests"""
import shlex
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common


class UploadCommandTests(unittest.TestCase):
    def test_names_with_spaces_stay_one_word_each(self):
        command = common.upload_command(Path("my drafts/a unit.md"), "my army/a unit.md")

        self.assertEqual(shlex.split(command), ["tools/rules.py", "put", "my drafts/a unit.md", "my army/a unit.md"])


if __name__ == "__main__":
    unittest.main()