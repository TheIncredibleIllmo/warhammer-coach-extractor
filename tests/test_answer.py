"""python3 -m unittest discover tests"""
import argparse
import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ask

CHUNKS = [("core-rules/a.txt", "charge roll"), ("core-rules/b.txt", "charge move"), ("core-rules/c.txt", "shoot")]


class AnswerTests(unittest.TestCase):
    def run_answer(self, question, top=6):
        """Ask with a stand-in for the model. Returns the stand-in and what was printed."""
        output = io.StringIO()
        args = argparse.Namespace(top=top, model="test-model")
        with mock.patch.object(ask, "ollama", return_value={"response": "  Two dice.  "}) as model, \
                contextlib.redirect_stdout(output):
            ask.answer(question, CHUNKS, args)
        return model, output.getvalue()

    def test_a_question_without_a_match_never_asks_the_model(self):
        model, printed = self.run_answer("banana")
        model.assert_not_called()
        self.assertIn("Nothing in your files matches", printed)

    def test_only_the_matching_passages_are_sent(self):
        model, printed = self.run_answer("charge")
        request = model.call_args.args[0]
        self.assertEqual(request["model"], "test-model")
        self.assertIn("core-rules/a.txt", request["prompt"])
        self.assertIn("core-rules/b.txt", request["prompt"])
        self.assertNotIn("core-rules/c.txt", request["prompt"])

    def test_the_answer_names_its_sources(self):
        model, printed = self.run_answer("charge roll", top=1)
        self.assertIn("Two dice.", printed)
        self.assertIn("Searched: core-rules/a.txt", printed)
        self.assertNotIn("core-rules/b.txt", printed)

if __name__ == "__main__":
    unittest.main()
