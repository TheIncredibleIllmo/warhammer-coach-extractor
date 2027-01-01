"""python3 -m unittest discover tests"""
import contextlib
import io
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import scan

TODAY = date.today().isoformat()


def line(text, y):
    return {"t": text, "x": 0.1, "y": y, "w": 0.5, "h": 0.02}


class NumbersTests(unittest.TestCase):
    def test_numbers_keep_what_belongs_to_them(self):
        cases = [
            ("Roll 2D6 and add 1.", ["2D6", "1"]),
            ('Within 6" on a 4+', ["6", "4+"]),  # an inch mark is often misread, so it does not count
            ("Worsen it by -1, or D3+3", ["-1", "D3+3"]),
            ("Nothing to count", []),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(scan.numbers(text), expected)

    def test_missing_finds_what_only_the_second_reading_saw(self):
        cases = [
            ("Score 3 points", "Score 3 points", []),
            ("Score points", "Score 3 points", ["3"]),
            ("2 models, 2 points", "2 models", []),
            ("2 models", "2 models, 2 points", ["2"]),  # the same number twice is two numbers
            ("On a 4", "On a 4+", ["4+"]),
        ]
        for first, second, expected in cases:
            with self.subTest(first=first, second=second):
                self.assertEqual(scan.missing(first, second), expected)


class DraftTests(unittest.TestCase):
    def test_a_draft_says_where_it_comes_from_and_that_nobody_checked_it(self):
        text = scan.draft([("card-1", ["SAMPLE CARD", "Score 3 points."], [])], "a sample card")
        self.assertEqual(text, "\n".join([
            "---", "edition: 11", "source: a sample card", f"read: {TODAY}", "status: unverified",
            "photos: card-1", "---", "", "SAMPLE CARD", "", "Score 3 points.", ""]))

    def test_a_number_that_got_lost_is_marked_and_never_put_in(self):
        text = scan.draft([("a", ["Score points."], ["3", "4+"]), ("b", ["Done."], [])], "sample")
        self.assertIn("photos: a, b\n", text)
        self.assertIn("Score points.\n\n<-- CHECK: a second reading also saw 3, 4+. Find them in a.\n\nDone.\n", text)

    def test_a_photo_without_text_fails(self):
        with mock.patch.object(scan, "recognise", return_value=[]):
            with self.assertRaises(ValueError):
                scan.read_page(Path("empty.png"), "model")

    def test_a_page_is_read_twice(self):
        lines = [line("SAMPLE CARD", 0.1), line("Score points.", 0.5)]
        with mock.patch.object(scan, "recognise", return_value=lines), \
                mock.patch.object(scan, "read_crop", return_value={"text": "SAMPLE CARD Score 3 points."}) as crop:
            self.assertEqual(scan.read_page(Path("card.png"), "model"),
                             ("card", ["SAMPLE CARD", "Score points."], ["3"]))
        self.assertEqual(crop.call_args.args[1], (0, 0, 1, 1))
        self.assertIn("one single line", crop.call_args.args[2])  # else the model can repeat line breaks without end

    def test_a_second_reading_that_breaks_off_is_marked(self):
        with mock.patch.object(scan, "recognise", return_value=[line("Score 3 points.", 0.5)]), \
                mock.patch.object(scan, "read_crop", side_effect=ValueError):
            _, _, lost = scan.read_page(Path("card.png"), "model")
        self.assertIsNone(lost)
        self.assertIn("<-- CHECK: the second reading failed. Compare every number with card.",
                      scan.draft([("card", ["Score 3 points."], None)], "sample"))


class CheckTests(unittest.TestCase):
    DRAFT = scan.draft([("card", ["SAMPLE CARD", "Score 3 points.", "No number here.", "On a 4, stop."], ["5"])], "sample")

    def check(self, *answers):
        asked = []
        replies = iter(answers)

        def ask(text):
            asked.append(text)
            return next(replies)

        return scan.check(self.DRAFT, ask), asked

    def test_every_number_is_asked_and_nothing_else(self):
        text, asked = self.check("", "On a 4+, stop.", "-")
        self.assertEqual(asked[:2], ["Score 3 points.", "On a 4, stop."])
        self.assertTrue(asked[2].startswith("<-- CHECK"))
        self.assertEqual(len(asked), 3)
        self.assertIn("\nScore 3 points.\n", text)
        self.assertIn("\nOn a 4+, stop.\n", text)

    def test_it_is_complete_once_no_mark_is_left(self):
        text, _ = self.check("", "", "-")
        self.assertNotIn("CHECK", text)
        self.assertIn("status: complete\n", text)
        self.assertIn(f"checked: every number by a person, on {TODAY}\n---\n", text)

    def test_a_mark_can_become_the_text_that_was_missing(self):
        text, _ = self.check("", "", "Costs 5.")
        self.assertIn("\nCosts 5.\n", text)
        self.assertIn("status: complete\n", text)

    def test_a_mark_nobody_answered_keeps_it_unverified(self):
        text, _ = self.check("", "", "")
        self.assertIn("<-- CHECK", text)
        self.assertIn("status: unverified\n", text)
        self.assertNotIn("checked:", text)


class CommandTests(unittest.TestCase):
    def run_scan(self, *args):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["scan.py", *map(str, args)]), contextlib.redirect_stdout(out):
            scan.main()
        return out.getvalue()

    def test_it_writes_a_draft_and_says_what_comes_next(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(scan, "DRAFTS", Path(tmp)), \
                mock.patch.object(scan, "build_tool"), \
                mock.patch.object(scan, "read_page", return_value=("card", ["Score 3 points."], [])):
            out = self.run_scan("card.png", "--name", "core-rules/sample.md", "--source", "a sample card")
            path = Path(tmp) / "core-rules" / "sample.md"
            self.assertIn("source: a sample card\n", path.read_text())
            self.assertIn(f"scan.py --check {path}", out)
            self.assertNotIn("tools/rules.py put", out)  # only after a person looked at the numbers

    def test_checking_shows_how_to_upload(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(scan, "DRAFTS", Path(tmp)):
            path = Path(tmp) / "core-rules" / "sample.md"
            path.parent.mkdir()
            path.write_text(scan.draft([("card", ["Score 3 points."], [])], "sample"))
            with mock.patch("builtins.input", return_value=""):
                out = self.run_scan("--check", path)
            self.assertIn("status: complete", path.read_text())
            self.assertIn(f"tools/rules.py put {path} core-rules/sample.md", out)

    def test_stopping_halfway_changes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(scan, "DRAFTS", Path(tmp)):
            path = Path(tmp) / "sample.md"
            before = scan.draft([("card", ["Score 3 points."], [])], "sample")
            path.write_text(before)
            with mock.patch("builtins.input", side_effect=EOFError):
                out = self.run_scan("--check", path)
            self.assertEqual(path.read_text(), before)
            self.assertIn("Nothing was changed", out)


if __name__ == "__main__":
    unittest.main()
