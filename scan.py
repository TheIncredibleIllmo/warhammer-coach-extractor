#!/usr/bin/env python3
"""Turn photos of cards or rule pages into checked plain text files."""
import argparse
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from common import DRAFTS, MODEL, frontmatter, upload_command
from extract_datasheet import IMAGE_TYPES, build_tool, paragraphs, read_crop, recognise


def numbers(text):
    """Return every number with its dice, sign or plus, without any inch mark."""
    return re.findall(r"[+-]?(?:\d*D\d+(?:\+\d+)?|\d+\+?)", text)


def missing(first, second):
    """Return numbers that appear more often in second than in first, in second's order."""
    seen = Counter(numbers(first))
    out = []
    for item in numbers(second):
        if seen[item] > 0:
            seen[item] -= 1
        else:
            out.append(item)
    return out


def read_page(image, model):
    """Read one photo twice and return (stem, paragraphs, lost numbers)."""
    lines = recognise(image)
    if not lines:
        raise ValueError("no text found")
    body = paragraphs(lines)
    try:
        again = read_crop(
            image, (0, 0, 1, 1),
            # one line: on a page with white space the model repeats line breaks until it is cut off
            "Copy all the text in this image exactly, as one single line without line breaks. "
            "Put a space between the parts. Do not guess.",
            ["text"], model, limit=3000,
        )["text"]
        lost = missing(" ".join(body), again)
    except ValueError:
        lost = None
    return image.stem, body, lost


def draft(pages, source):
    """Format read pages as an unverified markdown draft."""
    photos = [stem for stem, _, _ in pages]
    blocks = []
    for stem, body, lost in pages:
        blocks.extend(body)
        if lost is None:
            blocks.append(f"<-- CHECK: the second reading failed. Compare every number with {stem}.")
        elif lost:
            blocks.append(f"<-- CHECK: a second reading also saw {', '.join(lost)}. Find them in {stem}.")
    return frontmatter(photos, source) + "\n" + ("\n\n".join(blocks) + "\n" if blocks else "")


def _split_frontmatter(text):
    lines = text.splitlines()
    if lines and lines[0] == "---":
        end = lines.index("---", 1)
        return lines[:end + 1], lines[end + 1:]
    return [], lines


def check(text, ask):
    """Ask about every line with a number or CHECK mark and update the header when clear."""
    header, body = _split_frontmatter(text)
    updated = []
    for line in body:
        if line.startswith("<-- CHECK") or numbers(line):
            reply = ask(line).strip()
            if reply == "-":
                continue
            updated.append(reply or line)
        else:
            updated.append(line)

    if header and not any("CHECK" in line for line in updated):
        today = date.today().isoformat()
        header = [
            "status: complete" if line.startswith("status:") else line
            for line in header
            if not line.startswith("checked:")
        ]
        header.insert(-1, f"checked: every number by a person, on {today}")
    return "\n".join(header + updated) + "\n"


def _run_check(path):
    before = path.read_text(encoding="utf-8")
    print("Press Enter to keep a line, type a replacement, or '-' to drop it.")

    def ask(line):
        print(f"\n{line}")
        return input("> ")

    try:
        after = check(before, ask)
    except (EOFError, KeyboardInterrupt):
        print("\nNothing was changed.")
        return

    path.write_text(after, encoding="utf-8")
    if "status: complete\n" in after:
        try:
            name = path.relative_to(DRAFTS).as_posix()
        except ValueError:
            name = path.name
        print("Upload:", upload_command(path, name))
    else:
        print(f"Still unverified. Run: python3 scan.py --check {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("photos", nargs="*", type=Path, help="photos, or folders of photos")
    parser.add_argument("--name", help="library path for the draft, e.g. core-rules/6-cards.md")
    parser.add_argument("--source", help="where the card or rule page comes from")
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--check", type=Path, metavar="DRAFT", help="check numbers in a saved draft")
    args = parser.parse_args()

    if args.check:
        _run_check(args.check)
        return
    if not args.photos or not args.name or not args.source:
        parser.error("photos, --name, and --source are required unless --check is given")

    images = []
    for p in args.photos:
        images += sorted(f for f in p.iterdir() if f.suffix.lower() in IMAGE_TYPES) if p.is_dir() else [p]

    build_tool()
    pages, failed = [], []
    for image in images:
        print(f"Reading {image.name}...")
        try:
            pages.append(read_page(image, args.model))
        except (ValueError, subprocess.CalledProcessError) as error:
            failed.append(f"{image.name}: {error}")

    if pages:
        path = DRAFTS / args.name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(draft(pages, args.source), encoding="utf-8")
        print(f"Saved {path}")
        print(f"Next: python3 scan.py --check {path}")
    for message in failed:
        print(f"FAILED {message}", file=sys.stderr)
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
