# 🛡️ Warhammer Coach

A local, privacy-focused assistant for Warhammer 40,000 (11th Edition) rules and datasheets.

This tool allows you to:
- **Ask questions** about rules using a local LLM (Ollama).
- **Convert PDFs** to structured text files.
- **Extract data** from photos of printed datasheets.

> [!IMPORTANT]
> **Privacy First:** This is an unofficial fan tool. It contains no game data; you provide the files from your own books and downloads. Your data remains local and is never uploaded.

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

The script looks for your rules in the following order:
1. The directory defined in `WH_DATA`, if it is set
2. `~/Downloads/40k-core-rules-text`, if it exists
3. `data/` in this repository

The expected folder structure is:
```text
.
├── core-rules/
├── space-marines/       (datasheets/ inside)
├── custodes/            (datasheets/ inside)
└── imperial-knights/    (datasheets/ inside)
```
*Note: `.gitignore` ensures that any files added to these folders are never tracked by Git.*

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
| `WH_DATA` | not set: `~/Downloads/40k-core-rules-text`, or `data/` if that does not exist | Always wins when set |
| `WH_MODEL` | `gemma4:12b` | The Ollama model to use |

## Tests
```bash
python3 -m unittest discover tests
```
Reading photos and PDFs needs macOS and Ollama, so those parts are only tested by hand.
