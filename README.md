# warhammer-coach

Ask a local [Ollama](https://ollama.com) model about your own Warhammer 40,000 rules,
and turn photos of datasheets into text files. Everything runs on your Mac.

This is an unofficial fan tool, not endorsed by Games Workshop. It contains no rules
or game data: you bring files from books and downloads you own. Keep them private.

## Requirements

- macOS with the Xcode Command Line Tools (`xcode-select --install`)
- Python 3.9 or later (no extra packages)
- Ollama running, with `ollama pull gemma4:12b`

## Your files

The scripts read `~/Downloads/40k-core-rules-text` if it exists, otherwise `data/` in
this repo, or the folder in `WH_DATA`. Either way the layout is:

    core-rules/
    space-marines/       (datasheets/ inside)
    custodes/            (datasheets/ inside)
    imperial-knights/    (datasheets/ inside)

Git ignores everything you add there, so rules and datasheets are never uploaded.

To turn a downloaded PDF into text:

    python3 pdf_to_text.py ~/Downloads/faction-pack.pdf custodes

## Add datasheets from photos

    python3 extract_datasheet.py ~/Downloads/datasheet-photos

Pass photos or a folder. Photograph one datasheet side per image, flat and well lit.
Front and back are merged when both show the unit name and are passed in the same run.
Running a unit again replaces its file.
The faction folder is chosen from the printed faction keywords; use `--faction` if
that fails. A faction not listed above gets a new folder named after its keyword.

**Check every value against your book.** Values that look wrong are marked `CHECK`,
and text that fits no section is listed under `UNSORTED TEXT`. A wrong value can still
look plausible. Tested so far on photos of two printed Space Marine datasheets; other
layouts, such as vehicles or a second page, are untested.

## Ask a question

    python3 ask.py "What are the steps of the Shooting phase?"
    python3 ask.py          # keep asking
    python3 ask.py --faction custodes

The script searches your `.txt` files by keyword and sends only the best matching
pages to the model, so use the wording found in the rules. Add `--legends` to include
a `4d-sm-legends-datasheets.txt` file.

## Settings

| Variable | Default |
|---|---|
| `WH_DATA` | `~/Downloads/40k-core-rules-text` |
| `WH_MODEL` | `gemma4:12b` |
