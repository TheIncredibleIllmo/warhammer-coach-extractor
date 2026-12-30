"""python3 -m unittest discover tests"""
import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import common

URLOPEN = "common.urllib.request.urlopen"

class OllamaTests(unittest.TestCase):
    def test_sends_the_body_without_streaming_and_returns_the_answer(self):
        with mock.patch(URLOPEN, return_value=io.BytesIO(b'{"response": "4+"}')) as urlopen:
            result = common.ollama({"model": "m"})
            self.assertEqual(result, {"response": "4+"})
            self.assertEqual(json.loads(urlopen.call_args.args[0].data), {"model": "m", "stream": False})

    def test_says_what_ollama_answered_when_it_refuses(self):
        error = urllib.error.HTTPError(common.URL, 404, "Not Found", {}, io.BytesIO(b"no such model"))
        with mock.patch(URLOPEN, side_effect=error):
            with self.assertRaises(SystemExit) as cm:
                common.ollama({})
            self.assertIn("Ollama error: no such model", str(cm.exception))

    def test_says_so_when_ollama_is_closed(self):
        with mock.patch(URLOPEN, side_effect=urllib.error.URLError("refused")):
            with self.assertRaises(SystemExit) as cm:
                common.ollama({})
            self.assertIn("Open the Ollama app", str(cm.exception))

if __name__ == "__main__":
    unittest.main()
