"""python3 -m unittest discover tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ask
import common


class LibraryTests(unittest.TestCase):
    """The texts live in the owner's private storage. These tests never touch it."""

    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        self.enterContext(mock.patch.object(Path, "home", return_value=self.home))
        self.enterContext(mock.patch.dict(os.environ))
        for name in ("WH_DATA", "COACH_LIBRARY"):
            os.environ.pop(name, None)
        self.calls = []

    def az(self, command, **_):
        self.calls.append(command)
        flags = dict(zip(command, command[1:]))
        folder = Path(flags["--destination"]) / "core-rules"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"tea{flags['--pattern'][1:]}").write_text("Tea", encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "", "")

    def test_a_folder_that_is_named_is_used_as_it_is(self):
        os.environ["WH_DATA"] = str(self.home)
        with mock.patch("common.subprocess.run") as run, common.library() as folder:
            self.assertEqual(self.home, folder)
        run.assert_not_called()
        self.assertTrue(self.home.exists())

    def test_fetches_only_texts_and_leaves_nothing_behind(self):
        os.environ["COACH_LIBRARY"] = "teashop"
        with mock.patch("common.shutil.which", return_value="az"), mock.patch("common.subprocess.run", side_effect=self.az):
            with common.library() as folder:
                self.assertEqual(["tea.md", "tea.txt"], sorted(p.name for p in folder.rglob("tea*")))
        self.assertFalse(folder.exists())
        self.assertEqual(["*.md", "*.txt"], sorted(c[c.index("--pattern") + 1] for c in self.calls))
        for call in self.calls:
            self.assertEqual(["az", "storage", "blob", "download-batch"], call[:4])
            self.assertIn("login", call)
            self.assertIn("teashop", call)

    def test_reads_the_account_from_the_settings_file(self):
        settings = self.home / ".config" / "warhammer-coach" / "library.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({"account": "teashop"}), encoding="utf-8")
        with mock.patch("common.shutil.which", return_value="az"), mock.patch("common.subprocess.run", side_effect=self.az):
            with common.library():
                pass
        self.assertIn("teashop", self.calls[0])

    def test_settings_without_an_account_are_explained(self):
        settings = self.home / ".config" / "warhammer-coach" / "library.json"
        settings.parent.mkdir(parents=True)
        self.enterContext(mock.patch("common.shutil.which", return_value=None))  # never the real one
        for text in ("[]", "null", "{}", '{"account": null}', "{ broken"):
            with self.subTest(text=text), self.assertRaisesRegex(SystemExit, "library.json"):
                settings.write_text(text, encoding="utf-8")
                with common.library():
                    pass

    def test_says_what_is_missing(self):
        with self.assertRaisesRegex(SystemExit, "library.json"), common.library():
            pass
        os.environ["COACH_LIBRARY"] = "teashop"
        with mock.patch("common.shutil.which", return_value=None):
            with self.assertRaisesRegex(SystemExit, "Azure CLI"), common.library():
                pass
        failed = subprocess.CompletedProcess([], 1, "", "Please run 'az login' to setup account.")
        with mock.patch("common.shutil.which", return_value="az"), mock.patch("common.subprocess.run", return_value=failed):
            with self.assertRaisesRegex(SystemExit, "az login"), common.library():
                pass


class MarkdownChunkTests(unittest.TestCase):
    def load(self, files, **options):
        with tempfile.TemporaryDirectory() as folder:
            for name, text in files.items():
                path = Path(folder) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            return ask.load_chunks(Path(folder), **options)

    def test_reads_markdown_without_its_header(self):
        self.assertEqual([("tea.md", "# Tea\n")], self.load({"tea.md": "---\nedition: 11\n---\n# Tea\n"}))

    def test_a_long_markdown_file_is_cut_at_its_headings(self):
        long = "x" * 5000
        chunks = self.load({"tea.md": f"# Tea\nAll about it.\n## Green\n{long}\n## Black\n{long}\n"})
        self.assertEqual([("tea.md, Green", f"## Green\n{long}\n"), ("tea.md, Black", f"## Black\n{long}\n")], chunks[1:])
        self.assertEqual("tea.md", chunks[0][0])

    def test_a_short_one_stays_whole(self):
        self.assertEqual(1, len(self.load({"tea.md": "# Tea\n## Green\na\n## Black\nb\n"})))

    def test_leaves_the_archive_and_the_register_out(self):
        self.assertEqual([], self.load({"archive/tea.md": "Old", "register.md": "| Photo |"}))


if __name__ == "__main__":
    unittest.main()
