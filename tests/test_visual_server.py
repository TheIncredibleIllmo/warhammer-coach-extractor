"""repeat: python3 -m unittest discover -s tests -p test_visual_server.py"""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from http.client import HTTPResponse
from pathlib import Path
from unittest import mock

EXTRACTOR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXTRACTOR))
from common import FACTIONS
from visual.server import Handler


class VisualServerTests(unittest.TestCase):
    def setUp(self):
        self.run_script = self.enterContext(mock.patch("subprocess.run"))
        self.run_script.return_value = subprocess.CompletedProcess([], 0, "Output\nNotice\n")
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.file = self.folder / "an empty file; $test"
        self.file.touch()

    def request(self, path, body=None, headers=None):
        if body is None:
            wire = f"GET {path} HTTP/1.1\r\nHost: localhost:8765\r\n\r\n".encode()
        else:
            data = json.dumps(body).encode()
            extra = "".join(f"{name}: {value}\r\n" for name, value in (headers or {}).items())
            wire = (f"POST {path} HTTP/1.1\r\nHost: localhost:8765\r\n{extra}"
                    f"Content-Type: application/json\r\nContent-Length: {len(data)}\r\n\r\n"
                    ).encode() + data
        connection = mock.Mock()
        connection.makefile.return_value = io.BytesIO(wire)
        Handler(connection, ("127.0.0.1", 12345), None)
        reply = b"".join(call.args[0] for call in connection.sendall.call_args_list)
        socket = mock.Mock()
        socket.makefile.return_value = io.BytesIO(reply)
        with HTTPResponse(socket) as response:
            response.begin()
            return response.status, json.loads(response.read())

    def test_lists_the_five_actions_and_their_fields(self):
        factions = list(FACTIONS)
        expected = {
            "convert-pdf": [("pdf", "file", True, None),
                            ("folder", "choice", True, ["core-rules", *factions])],
            "datasheet-photos": [("photos", "folder", True, None),
                                 ("faction", "choice", True, factions)],
            "scan-card": [("photo", "file", True, None), ("name", "text", True, None),
                          ("source", "text", True, None)],
            "check-draft": [("draft", "file", True, None)],
            "ask": [("question", "text", True, None), ("faction", "choice", False, factions),
                    ("legends", "flag", False, None)],
        }
        status, actions = self.request("/api/actions")
        self.assertEqual(200, status)
        self.assertEqual(list(expected), [action["id"] for action in actions])
        for action in actions:
            self.assertTrue(action["title"])
            self.assertTrue(action["help"])
            fields = action["fields"]
            self.assertEqual(expected[action["id"]], [
                (field["name"], field["kind"], field["required"], field["choices"])
                for field in fields
            ])
            for field in fields:
                self.assertTrue(field["label"])
                self.assertTrue(field["help"])
        self.run_script.assert_not_called()

    def test_runs_each_script_with_a_fixed_argument_list_without_a_shell(self):
        file = str(self.file)
        folder = str(self.folder)
        cases = [
            ("convert-pdf", {"pdf": file, "folder": "core-rules"},
             ["pdf_to_text.py", file, "core-rules"]),
            ("datasheet-photos", {"photos": folder, "faction": "custodes"},
             ["extract_datasheet.py", folder, "--faction", "custodes"]),
            ("scan-card", {"photo": file, "name": "my draft", "source": "my notes"},
             ["scan.py", file, "--name", "my draft", "--source", "my notes"]),
            ("check-draft", {"draft": file}, ["scan.py", "--check", file]),
            ("ask", {"question": "What now?", "faction": "custodes", "legends": True},
             ["ask.py", "What now?", "--faction", "custodes", "--legends"]),
            ("ask", {"question": "What now?"}, ["ask.py", "What now?"]),
            ("ask", {"question": "What now?", "legends": False}, ["ask.py", "What now?"]),
            ("ask", {"question": "--model=example", "legends": True},
             ["ask.py", "--legends", "--", "--model=example"]),
        ]
        for action, values, arguments in cases:
            with self.subTest(action=action, values=values):
                self.run_script.reset_mock()
                status, result = self.request("/api/run", {"action": action, "values": values})
                self.assertEqual(200, status)
                self.assertEqual({"ok": True, "exitCode": 0, "output": "Output\nNotice\n"}, result)
                self.run_script.assert_called_once()
                call = self.run_script.call_args
                command = call.args[0]
                self.assertIsInstance(command, list)
                self.assertEqual([sys.executable, str(EXTRACTOR / arguments[0]), *arguments[1:]], command)
                self.assertFalse(call.kwargs.get("shell", False))
                self.assertEqual(1800, call.kwargs["timeout"])

    def test_rejects_invalid_requests_without_running_a_script(self):
        cases = [
            ("ask", {}),
            ("unknown", {}),
            ("check-draft", {"draft": str(self.folder / "missing")}),
            ("check-draft", {"draft": str(self.folder)}),
            ("datasheet-photos", {"photos": str(self.file), "faction": "custodes"}),
            ("convert-pdf", {"pdf": str(self.file), "folder": "unknown"}),
            ("ask", {"question": "What now?", "legends": "true"}),
            ("ask", {"question": False}),
        ]
        for action, values in cases:
            with self.subTest(action=action, values=values):
                status, result = self.request("/api/run", {"action": action, "values": values})
                self.assertEqual(400, status)
                self.assertEqual({"error"}, result.keys())
                self.assertIsInstance(result["error"], str)
                self.assertTrue(result["error"])
        self.run_script.assert_not_called()

    def test_refuses_a_request_from_another_site_without_running_a_script(self):
        status, body = self.request("/api/run", {"action": "ask", "values": {"question": "x"}},
                                    {"Origin": "https://example.com"})
        self.assertEqual(status, 403)
        self.run_script.assert_not_called()

    def test_refuses_a_request_that_is_not_json(self):
        status, _ = self.request("/api/run", {"action": "ask", "values": {"question": "x"}},
                                 {"Content-Type": "text/plain"})
        self.assertEqual(status, 403)
        self.run_script.assert_not_called()

    def test_leaves_out_an_optional_choice_left_blank(self):
        status, _ = self.request("/api/run", {"action": "ask", "values": {"question": "x", "faction": ""}})
        self.assertEqual(status, 200)
        self.assertNotIn("--faction", self.run_script.call_args.args[0])

    def test_expands_home_in_paths(self):
        with mock.patch.dict("os.environ", {"HOME": str(self.folder)}):
            status, _ = self.request("/api/run", {
                "action": "check-draft", "values": {"draft": f"~/{self.file.name}"},
            })
        self.assertEqual(200, status)
        self.assertEqual(str(self.file), self.run_script.call_args.args[0][-1])

    def test_returns_script_failure_with_http_200(self):
        self.run_script.return_value = subprocess.CompletedProcess([], 2, "Failed\n")
        status, result = self.request("/api/run", {"action": "ask", "values": {"question": "Why?"}})
        self.assertEqual(200, status)
        self.assertEqual({"ok": False, "exitCode": 2, "output": "Failed\n"}, result)

    def test_returns_the_timeout_message_with_http_200(self):
        self.run_script.side_effect = subprocess.TimeoutExpired([], 1800)
        status, result = self.request("/api/run", {"action": "ask", "values": {"question": "Why?"}})
        self.assertEqual(200, status)
        self.assertEqual({"ok": False, "exitCode": None, "output": "Stopped after 30 minutes."}, result)
