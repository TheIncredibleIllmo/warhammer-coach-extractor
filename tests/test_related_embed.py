import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import related


def reply(body, url):
    return {"embeddings": [[float(text)] for text in body["input"]]}


class EmbedTest(unittest.TestCase):
    def test_33_texts_batches_twice(self):
        with patch("related.ollama", side_effect=reply) as call:
            texts = [str(i) for i in range(33)]
            result = related.embed(texts)
            self.assertEqual(result, [[float(i)] for i in range(33)])
            self.assertEqual(call.call_count, 2)

    def test_empty_list_returns_empty(self):
        with patch("related.ollama", side_effect=reply) as call:
            result = related.embed([])
            self.assertEqual(result, [])
            self.assertEqual(call.call_count, 0)

    def test_model_override(self):
        with patch.dict(os.environ, {"WH_EMBED_MODEL": "lamp-model"}):
            with patch("related.ollama", side_effect=reply) as call:
                related.embed(["1"])
                self.assertEqual(call.call_args.args[0]["model"], "lamp-model")
                self.assertEqual(call.call_args.args[1], related.EMBED_URL)
