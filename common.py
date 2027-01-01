"""Settings, library access, and the Ollama call shared by the scripts."""
import concurrent.futures
import contextlib
import json
import os
import shlex
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

MODEL = os.environ.get("WH_MODEL", "gemma4:12b")
DRAFTS = Path(tempfile.gettempdir()) / "warhammer-coach-drafts"


def upload_command(draft, name):
    """For the owner to copy into a shell, whatever the names contain."""
    return shlex.join(["tools/rules.py", "put", str(draft), name])


def frontmatter(photos, source="photos of the owner's printed datasheet", read_date=None):
    lines = [
        "---",
        "edition: 11",
        f"source: {source}",
        f"read: {read_date or date.today().isoformat()}",
        "status: unverified",
        f"photos: {', '.join(photos)}",
        "---",
        "",
    ]
    return "\n".join(lines)

# folder name -> the faction keyword printed on its datasheets
FACTIONS = {"space-marines": "ADEPTUS ASTARTES", "custodes": "ADEPTUS CUSTODES",
            "imperial-knights": "IMPERIAL KNIGHTS"}
URL = "http://127.0.0.1:11434/api/generate"


def _library_account():
    account = os.environ.get("COACH_LIBRARY", "").strip()
    if account:
        return account
    settings = Path.home() / ".config" / "warhammer-coach" / "library.json"
    if not settings.exists():
        raise SystemExit(f"Set COACH_LIBRARY or put your storage account name in {settings}.")
    try:
        data = json.loads(settings.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise SystemExit(f"Fix the JSON in {settings} or set COACH_LIBRARY.")
    account = str(data.get("account") or "").strip() if isinstance(data, dict) else ""
    if not account:
        raise SystemExit(f"Add an 'account' key to {settings} or set COACH_LIBRARY.")
    return account


def _run_az(command):
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode == 0:
        return
    detail = (result.stderr or result.stdout or "").strip()
    if "az login" in detail:
        raise SystemExit("Run 'az login' and try again.")
    raise SystemExit(f"Could not download the library: {detail}" if detail
                     else "Could not download the library.")


@contextlib.contextmanager
def library():
    """Yield a folder with the rules texts, using WH_DATA or a temporary Azure download."""
    wh_data = os.environ.get("WH_DATA", "").strip()
    if wh_data:
        yield Path(wh_data).expanduser()
        return
    account = _library_account()
    az = shutil.which("az")
    if not az:
        raise SystemExit("Install the Azure CLI and sign in with 'az login'.")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        commands = [
            [az, "storage", "blob", "download-batch", "--source", "library",
             "--destination", str(folder), "--pattern", pattern,
             "--account-name", account, "--auth-mode", "login", "--only-show-errors"]
            for pattern in ("*.md", "*.txt")
        ]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            for future in [pool.submit(_run_az, cmd) for cmd in commands]:
                future.result()
        yield folder


def ollama(body):
    body = {**body, "stream": False}
    request = urllib.request.Request(URL, json.dumps(body).encode())
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"Ollama error: {error.read().decode()}")
    except urllib.error.URLError:
        raise SystemExit("Cannot reach Ollama. Open the Ollama app and try again.")
