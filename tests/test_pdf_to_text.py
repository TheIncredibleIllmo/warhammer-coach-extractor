"""python3 -m unittest discover tests"""
import contextlib
import io
import shlex
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pdf_to_text


class PdfToTextTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.top = Path(folder.name).resolve()

    def run_main(self, *arguments):
        """Run main with these arguments. Returns the stand-in for subprocess.run and what was printed."""
        output = io.StringIO()
        with mock.patch.object(sys, "argv", ["pdf_to_text.py", *arguments]), \
                mock.patch.object(pdf_to_text, "DRAFTS", self.top / "data"), \
                mock.patch("pdf_to_text.subprocess.run") as run, \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            pdf_to_text.main()
        return run, output.getvalue()

    def test_reads_the_pdf_into_the_chosen_folder(self):
        pdf_path = self.top / "My Rules.pdf"
        pdf_path.parent.mkdir(parents=True, exist_ok=True)
        pdf_path.write_bytes(b"x")
        run, printed = self.run_main(str(pdf_path), "core-rules")
        run.assert_called_once_with(
            ["osascript", "-l", "JavaScript", "-e", pdf_to_text.EXTRACT,
             str(pdf_path), str(self.top / "data/core-rules/My Rules.txt")], check=True)
        self.assertTrue((self.top / "data/core-rules").exists())
        self.assertIn("My Rules.txt", printed)
        command = printed.split("Upload: ")[1].splitlines()[0]
        self.assertEqual(["tools/rules.py", "put", str(self.top / "data/core-rules/My Rules.txt"), "core-rules/My Rules.txt"],
                         shlex.split(command))

    def test_the_upload_command_keeps_a_strange_name_as_it_is(self):
        pdf_path = self.top / 'Tea $5 `hot` "now".pdf'
        pdf_path.write_bytes(b"x")
        _, printed = self.run_main(str(pdf_path), "core-rules")
        command = printed.split("Upload: ")[1].splitlines()[0]
        self.assertEqual('core-rules/Tea $5 `hot` "now".txt', shlex.split(command)[-1])
        self.assertIn("'core-rules/Tea $5", command)

    def test_a_missing_file_is_named(self):
        pdf_path = self.top / "nothing.pdf"
        if pdf_path.exists():
            pdf_path.unlink()
        with self.assertRaises(SystemExit) as cm:
            self.run_main(str(pdf_path), "core-rules")
        self.assertIn("nothing.pdf", str(cm.exception))
        self.assertFalse((self.top / "data").exists())

    def test_an_unknown_folder_is_refused(self):
        pdf_path = self.top / "test.pdf"
        pdf_path.write_bytes(b"x")
        with self.assertRaises(SystemExit):
            self.run_main(str(pdf_path), "orks")

if __name__ == "__main__":
    unittest.main()
