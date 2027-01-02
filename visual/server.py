"""Serve the visual extractor API on loopback."""
import json
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath

EXTRACTOR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXTRACTOR))
from common import FACTIONS


def field(name, kind, wording):
    label, help_text = wording
    choices = None
    if kind == "choice":
        choices = ["core-rules", *FACTIONS] if name == "folder" else list(FACTIONS)
    return {"name": name, "label": label, "kind": kind, "required": kind != "flag",
            "help": help_text, "choices": choices}


FACTION = field("faction", "choice", ("Faction", "Choose a faction."))
ACTIONS = [
    {"id": "convert-pdf", "title": "Turn a PDF into text",
     "help": "Save the text from a PDF as a draft.",
     "fields": [
         field("pdf", "file", ("PDF file", "Paste the path from Finder.")),
         field("folder", "choice", ("Destination folder", "Choose core rules or a faction.")),
     ]},
    {"id": "datasheet-photos", "title": "Read datasheet photos",
     "help": "Turn a folder of photos into draft datasheets.",
     "fields": [field("photos", "folder", ("Photo folder", "Paste the folder path from Finder.")),
                FACTION]},
    {"id": "scan-card", "title": "Scan a card",
     "help": "Turn a card photo into a draft.",
     "fields": [
         field("photo", "file", ("Card photo", "Paste the path from Finder.")),
         field("name", "text", ("Draft name", "Enter the draft's path in the library.")),
         field("source", "text", ("Source", "Say where the card came from.")),
     ]},
    {"id": "ask", "title": "Ask a question",
     "help": "Search the library for an answer to a rules question.",
     "fields": [
         field("question", "text", ("Question", "Type the rules question you want to ask.")),
         {**FACTION, "required": False, "help": "Choose a faction to limit the search."},
         field("legends", "flag", ("Include Legends", "Also search Legends datasheets.")),
     ]},
]


# The screen runs on this Mac: the bridge, or the dev server that proxies to it.
ALLOWED_HOSTS = {"127.0.0.1:8765", "localhost:8765", "127.0.0.1:5180", "localhost:5180"}
ALLOWED_ORIGINS = {"http://127.0.0.1:5180", "http://localhost:5180"}


def validate(values, fields):
    cleaned = {}
    for entry in fields:
        name, label, kind = entry["name"], entry["label"], entry["kind"]
        if name not in values or values[name] == "":
            if entry["required"]:
                return {}, f"Enter a value for {label}."
            continue
        value = values[name]
        if kind == "flag":
            if not isinstance(value, bool):
                return {}, f"Use true or false for {label}."
        elif not isinstance(value, str):
            return {}, f"Use text for {label}."
        if kind == "choice" and value not in entry["choices"]:
            return {}, f"Choose one of the listed options for {label}."
        if name == "name" and not inside_drafts(value):
            return {}, "Use a name inside the drafts folder, such as core-rules/my-card.md."
        if kind in ("file", "folder"):
            path = existing_path(value, kind)
            if path is None:
                return {}, f"Enter an existing {kind} for {label}."
            value = path
        cleaned[name] = value
    return cleaned, None


def inside_drafts(value):
    path = PurePosixPath(value)
    return not path.is_absolute() and ".." not in path.parts and path.name != ""


def existing_path(value, kind):
    if not value or "\0" in value:
        return None
    try:
        path = Path(value).expanduser()
        exists = path.is_file() if kind == "file" else path.is_dir()
    except (OSError, RuntimeError):
        return None
    if exists:
        return str(path.absolute() if str(path).startswith("-") else path)
    return None


def text_option(option, value):
    if value.startswith("-"):
        return [f"{option}={value}"]
    return [option, value]


def script_arguments(action, values):
    if action == "convert-pdf":
        return ["pdf_to_text.py", values["pdf"], values["folder"]]
    if action == "datasheet-photos":
        return ["extract_datasheet.py", values["photos"], "--faction", values["faction"]]
    if action == "scan-card":
        return ["scan.py", values["photo"], *text_option("--name", values["name"]),
                *text_option("--source", values["source"])]

    question = values["question"]
    options = []
    if "faction" in values:
        options.extend(["--faction", values["faction"]])
    if values.get("legends"):
        options.append("--legends")
    if question.startswith("-"):
        return ["ask.py", *options, "--", question]
    return ["ask.py", question, *options]


def run_script(arguments):
    script, *args = arguments
    try:
        result = subprocess.run([sys.executable, str(EXTRACTOR / script), *args],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace",
                                shell=False, timeout=1800)
    except subprocess.TimeoutExpired:
        return {"ok": False, "exitCode": None, "output": "Stopped after 30 minutes."}
    return {"ok": result.returncode == 0, "exitCode": result.returncode, "output": result.stdout}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def from_the_screen(self):
        origin = self.headers.get("Origin")
        json_type = self.headers.get("Content-Type", "").split(";")[0].strip() == "application/json"
        return (self.headers.get("Host") in ALLOWED_HOSTS
                and (origin is None or origin in ALLOWED_ORIGINS)
                and json_type)

    def do_GET(self):
        if self.path == "/api/actions":
            self.send_json(200, ACTIONS)
        else:
            self.send_json(404, {"error": "This endpoint does not exist."})

    def do_POST(self):
        if self.path != "/api/run":
            self.send_json(404, {"error": "This endpoint does not exist."})
            return
        if not self.from_the_screen():
            self.send_json(403, {"error": "Only the screen on this Mac may send requests."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            request = json.loads(self.rfile.read(max(0, length)))
        except (ValueError, OverflowError):
            self.send_json(400, {"error": "Send a valid JSON request."})
            return
        if not isinstance(request, dict) or not isinstance(request.get("values"), dict):
            self.send_json(400, {"error": "Send the action and its field values."})
            return
        action = next((item for item in ACTIONS if item["id"] == request.get("action")), None)
        if action is None:
            self.send_json(400, {"error": "Choose one of the listed actions."})
            return
        values, error = validate(request["values"], action["fields"])
        if error:
            self.send_json(400, {"error": error})
            return
        self.send_json(200, run_script(script_arguments(action["id"], values)))


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        server.serve_forever()
