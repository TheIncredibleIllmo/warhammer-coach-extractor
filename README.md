# 🛡️ Warhammer Coach

A local, privacy-focused assistant for Warhammer 40,000 (11th Edition) rules and datasheets.

This tool allows you to:
- **Ask questions** about rules using a local LLM (Ollama).
- **Convert PDFs** to structured text files.
- **Extract data** from photos of printed datasheets.

> [!IMPORTANT]
> **Privacy First:** This is an unofficial fan tool. It contains no game data; you provide the files from your own books and downloads. The files live in the owner's own private storage, read with the owner's own sign-in; nobody else can open them.

## 🚀 Getting Started

### Prerequisites
- **OS:** macOS
- **Tools:** Xcode Command Line Tools (`xcode-select --install`)
- **Python:** 3.9+
- **Model:** [Ollama](https://ollama.com) running with `gemma4:12b`
  ```bash
  ollama pull gemma4:12b
  ```

## 📂 Data Management

The finished rules texts live in the owner's own private Azure Blob container, read with the owner's own sign-in (`az login`); nobody else can open them.

The scripts find the library using:
1. `WH_DATA`, if set to a local folder (for tests)
2. `COACH_LIBRARY`, if set to the storage account name
3. `~/.config/warhammer-coach/library.json` (with an `"account"` key)

`pdf_to_text.py` and `extract_datasheet.py` write drafts to a temporary folder and print the `tools/rules.py put` command to upload them after review.

## 🛠️ Usage

### 📄 PDF to Text
Convert a downloaded faction pack into searchable text:
```bash
python3 pdf_to_text.py ~/Downloads/faction-pack.pdf custodes
```

### 📸 Extract from Photos
Turn photos of printed datasheets into structured text:
```bash
python3 extract_datasheet.py ~/Downloads/datasheet-photos
```
* **Tip:** Take flat, well-lit photos of one side per image.
* **Merging:** Front and back are merged automatically if they show the same unit name.
* **Verification:** The tool marks values for review (`CHECK`) and lists `UNSORTED TEXT`.

### 🃏 Scan Cards or Rules
Turn photos of cards or rule pages into checked text in two steps:
```bash
python3 scan.py card.png --name core-rules/6-cards.md --source "the owner's printed card"
python3 scan.py --check <the draft it printed>
```
* **Two readings:** Text recognition sometimes skips a lone number. A second reading finds the gap, and a `CHECK` line names it.
* **You decide:** The second step shows each line with a number. Press Enter to keep it, type it again, or type `-` to drop it. The program never fills in a number.

### 💬 Ask a Question
Query your rules using the local model:
```bash
python3 ask.py "What are the steps of the Shooting phase?"
python3 ask.py --faction custodes
```
* Use the specific wording found in the rules for better results.
* Add `--legends` to include `4d-sm-legends-datasheets.txt`.

## ⚙️ Configuration

| Variable | Default | Description |
| :--- | :--- | :--- |
| `COACH_LIBRARY` | read from `~/.config/warhammer-coach/library.json` | Azure Storage account name |
| `WH_DATA` | not set | Local folder of rules texts (for tests) |
| `WH_MODEL` | `gemma4:12b` | The Ollama model to use |

## Tests
```bash
python3 -m unittest discover tests
```
Reading photos and PDFs needs macOS and Ollama, so those parts are only tested by hand.
