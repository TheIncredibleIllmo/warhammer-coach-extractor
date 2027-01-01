"""python3 -m unittest discover tests"""
import contextlib
import io
import shlex
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import extract_datasheet as sheet


class DatasheetTests(unittest.TestCase):
    def test_fix_tag_repairs_small_mistakes(self):
        cases = [
            ("rapid fre 2", "RAPID FIRE 2"),
            ("TORENT", "TORRENT"),
            ("anti-tank 4+", "ANTI-TANK 4+"),
            ("anti-heavi 4+", "ANTI-HEAVI 4+"),  # never "repaired" into another ability
        ]
        for input_val, expected in cases:
            with self.subTest(input_val=input_val):
                self.assertEqual(sheet.fix_tag(input_val), expected)

    def test_fix_label_rewrites_the_brackets(self):
        cases = [
            ("Test gun (heavy, blast]", "Test gun [HEAVY, BLAST]"),
            ("Test gun", "Test gun"),
        ]
        for input_val, expected in cases:
            with self.subTest(input_val=input_val):
                self.assertEqual(sheet.fix_label(input_val), expected)

    def test_clean_repairs_numbers(self):
        cases = [
            ("06", "D6"),
            ("DG", "D6"),
            ("3^", "3+"),
            ("12i", '12"'),
        ]
        for input_val, expected in cases:
            with self.subTest(input_val=input_val):
                self.assertEqual(sheet.clean(input_val), expected)

    def test_suspicious_marks_what_cannot_be_right(self):
        cases = [
            ("skill", "3+"),
            ("ap", "-1"),
            ("d", "D6+1"),
        ]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                self.assertFalse(sheet.suspicious(key, value))

        cases_true = [
            ("skill", "7+"),
            ("ap", "1"),
            ("T", "x"),
        ]
        for key, value in cases_true:
            with self.subTest(key=key, value=value):
                self.assertTrue(sheet.suspicious(key, value))

    def test_faction_of_finds_the_folder(self):
        cases = [
            ({"FACTION KEYWORDS": ["ADEPTUS CUSTODES"]}, "custodes"),
            ({}, None),
            ({"FACTION KEYWORDS": ["TEST PEOPLE"]}, "test-people"),
        ]
        for input_data, expected in cases:
            with self.subTest(input_data=input_data):
                self.assertEqual(sheet.faction_of(input_data), expected)

    def test_render_leaves_out_empty_sections(self):
        result = sheet.render("X", {"STATS": ["M 5"], "LEADER": []})
        expected = "DATASHEET: X\n\n## STATS\nM 5\n"
        self.assertEqual(result, expected)


class DraftTests(unittest.TestCase):
    """Photos are never read here: a stand-in gives the sections."""

    HEADER = ("---\nedition: 11\nsource: photos of the owner's printed datasheet\nread: 2027-01-01\n"
              "status: unverified\nphotos: {}\n---\n")

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.drafts = Path(folder.name)
        today = self.enterContext(mock.patch.object(sheet, "date"))
        today.today.return_value = date(2027, 1, 1)

    def run_main(self, pages, *arguments):
        """Run main on these pages, one photo each. Returns what it printed."""
        photos = [f"tea-{number}.jpg" for number in range(1, len(pages) + 1)]
        output = io.StringIO()
        with mock.patch.object(sys, "argv", ["extract_datasheet.py", *photos, *arguments]), \
                mock.patch.object(sheet, "DRAFTS", self.drafts), mock.patch.object(sheet, "build_tool"), \
                mock.patch.object(sheet, "parse_page", side_effect=pages), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(output), \
                self.assertRaises(SystemExit) as end:
            sheet.main()
        self.assertEqual(0, end.exception.code)
        return output.getvalue()

    def test_the_header_names_the_edition_and_every_photo(self):
        self.assertEqual(self.HEADER.format("a, b"), sheet.frontmatter(["a", "b"]))

    def test_front_and_back_become_one_draft_with_its_upload_command(self):
        printed = self.run_main([("Tea Squad", {"STATS": ["M 5"]}), ("Tea Squad", {"LEADER": ["Cup"]})],
                                "--faction", "custodes")
        draft = self.drafts / "custodes/datasheets/tea-squad.md"
        self.assertEqual(self.HEADER.format("tea-1, tea-2") + "DATASHEET: Tea Squad\n\n## STATS\nM 5\n\n## LEADER\nCup\n",
                         draft.read_text(encoding="utf-8"))
        self.assertEqual(["tools/rules.py", "put", str(draft), "custodes/datasheets/tea-squad.md"],
                         shlex.split(printed.split("Upload: ")[1].splitlines()[0]))

    def test_an_unknown_faction_gets_no_upload_command(self):
        printed = self.run_main([("Tea Squad", {"STATS": ["M 5"]})])
        self.assertTrue((self.drafts / "unsorted/tea-squad.md").exists())
        self.assertIn("use --faction", printed)
        self.assertNotIn("Upload:", printed)


if __name__ == "__main__":
    unittest.main()
