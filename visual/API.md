# Visual extractor: contract

A screen for the owner's extractor scripts. It runs only on this Mac, on the loopback address. English only: it is the owner's tool, not the player's.

## Parts
- `visual/server.py`: Python standard library only. Serves the API on `127.0.0.1:8765`, and no other address.
- `visual/web/`: React 19, TypeScript, Vite, MUI 5 (`@mui/material@^5`, `@mui/icons-material@^5`, `@emotion/react`, `@emotion/styled`). Dev server on port 5180; `/api` is proxied to `127.0.0.1:8765`.
- `visual/README.md`: how to start both.

## Actions
Each action runs one script with a fixed argument list. Nothing else can run. Never a shell.

| id | Runs | Fields |
| :--- | :--- | :--- |
| `convert-pdf` | `pdf_to_text.py <pdf> <folder>` | `pdf` (file, required), `folder` (choice: `core-rules` or a faction, required) |
| `datasheet-photos` | `extract_datasheet.py <photos> --faction <faction>` | `photos` (folder, required), `faction` (choice, required) |
| `scan-card` | `scan.py <photo> --name <name> --source <source>` | `photo` (file, required), `name` (text, required: a path inside the drafts folder, such as `core-rules/my-card.md`, never absolute and never with `..`), `source` (text, required) |
| `ask` | `ask.py <question> [--faction <faction>] [--legends]` | `question` (text, required), `faction` (choice, optional), `legends` (flag) |

Field kinds: `file` is an existing file, `folder` an existing folder, `choice` one of `choices`, `text` any text, `flag` true or false. Faction choices are the keys of `FACTIONS` in `extractor/common.py`. Scripts get the same choices as their own `argparse`.

Checking a draft is not on the screen: `scan.py --check` asks questions in the Terminal. Run `python3 scan.py --check <draft>` there.

## GET /api/actions
200, a JSON list. Each item:
```json
{"id": "convert-pdf", "title": "Turn a PDF into text", "help": "One sentence.",
 "fields": [{"name": "pdf", "label": "PDF file", "kind": "file", "required": true, "help": "Paste the path from Finder.", "choices": null}]}
```
`choices` is a list of strings for `choice` fields, otherwise `null`.

## POST /api/run
Request: `{"action": "convert-pdf", "values": {"pdf": "/Users/me/Downloads/x.pdf", "folder": "custodes"}}`. Values are strings, or booleans for flags. A leading `~` is expanded.

200 in every case the request is valid, even if the script failed:
```json
{"ok": true, "exitCode": 0, "output": "stdout and stderr, as text"}
```
400 with `{"error": "one plain sentence"}` for an unknown action, a missing required field, a path that does not exist, a choice not in `choices`, or a value of the wrong type.

A run stops after 30 minutes: `{"ok": false, "exitCode": null, "output": "Stopped after 30 minutes."}`.

The server writes nothing itself: no log, no copy of the output. The scripts keep their own behaviour.

## Screen
- A calm dark MUI theme. One page, four actions as a list of large buttons on the left. Selecting one shows its fields on the right, and a Run button.
- Each field says what it is in plain words, and a short help line. Paths are typed or pasted, because a browser cannot give a real path.
- While it runs: a progress bar and the words "This can take a few minutes."
- Result: an Alert with the words "Done" or "Failed" and the icon, then the output in a monospace box that scrolls. Status is never shown by colour alone, and never red against green.
- Errors from the server appear in the same Alert.
