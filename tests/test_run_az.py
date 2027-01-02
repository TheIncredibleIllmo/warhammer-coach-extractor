"""python3 -m unittest discover tests"""
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common


def answer(code, error=""):
    return mock.patch.object(common.subprocess, "run", return_value=subprocess.CompletedProcess([], code, "", error))


class RunAzTests(unittest.TestCase):
    def test_a_good_answer_says_nothing(self):
        with answer(0):
            self.assertIsNone(common._run_az(["az"]))

    def test_an_old_login_is_explained(self):
        with answer(1, "Please run az login"), self.assertRaisesRegex(SystemExit, "Run 'az login'"):
            common._run_az(["az"])

    def test_another_error_is_shown(self):
        with answer(1, "no network"), self.assertRaisesRegex(SystemExit, "no network"):
            common._run_az(["az"])


if __name__ == "__main__":
    unittest.main()
