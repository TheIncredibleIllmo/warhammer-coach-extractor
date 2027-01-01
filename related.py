#!/usr/bin/env python3
"""Find core rules sections related to the app's explanations."""
import argparse
import json
import math
import os
import re
from pathlib import Path

from common import DRAFTS, library, ollama, upload_command

HEADING = re.compile(r"\b(\d{2}\.\d{2})(?:\s+\d+CP)?$")
PDF_PAGE = re.compile(r"\[PDF page \d+\]")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
EMBED_URL = "http://127.0.0.1:11434/api/embed"
BATCH_SIZE = 32


def _read_sections(text):
    number = None
    lines = []
    for raw_line in text.splitlines():
        # The rulebook text ends many headings in an invisible control character.
        line = CONTROL.sub("", raw_line).strip()
        if line.startswith(("▪", "►")) or line.isdecimal() or PDF_PAGE.fullmatch(line):
            continue
        heading = HEADING.search(line)
        if heading and not any(char.islower() for char in line):
            if number is not None:
                yield number, "\n".join(lines).strip()
            number = heading[1]
            lines = [line]
        elif number is not None:
            lines.append(raw_line)
    if number is not None:
        yield number, "\n".join(lines).strip()


def sections(folder):
    found = {}
    for path in sorted((Path(folder) / "core-rules").rglob("*")):
        if not path.is_file() or path.suffix not in (".txt", ".md"):
            continue
        text = path.read_text(encoding="utf-8")
        for number, body in _read_sections(text):
            if len(body) > len(found.get(number, "")):
                found[number] = body
    return found


def explanations(folder, notes="army-notes.json"):
    found = {}
    for path in sorted(Path(folder).rglob("*")):
        if path.name != notes or not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        found.update(data.get("abilities", {}))
        for stratagem in data.get("stratagems", []):
            found[stratagem["name"]] = f"{stratagem['does']}\n{stratagem['moment']}"
    return found


def embed(texts):
    model = os.environ.get("WH_EMBED_MODEL", "embeddinggemma")
    vectors = []
    for start in range(0, len(texts), BATCH_SIZE):
        reply = ollama({"model": model, "input": texts[start:start + BATCH_SIZE]}, EMBED_URL)
        vectors.extend(reply["embeddings"])
    return vectors


class Matcher:
    def __init__(self, embed, minimum):
        self.embed = embed
        self.minimum = minimum

    def vectors(self, texts):
        for vector in self.embed(list(texts)):
            length = math.sqrt(sum(value * value for value in vector))
            yield [value / length for value in vector] if length else vector


def relate(explanations, sections, matcher):
    if not explanations or not sections:
        return {}
    section_vectors = list(zip(sections, matcher.vectors(sections.values())))
    related = {}
    for name, vector in zip(explanations, matcher.vectors(explanations.values())):
        scores = []
        for number, section_vector in section_vectors:
            score = sum(a * b for a, b in zip(vector, section_vector))
            if score >= matcher.minimum:
                scores.append((number, score))
        scores.sort(key=lambda pair: pair[1], reverse=True)
        if scores:
            related[name] = [number for number, _ in scores[:3]]
    return related


def hits(related, pairs):
    return sum(section in related.get(name, ()) for name, section in pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minimum", type=float, default=0.45)
    parser.add_argument("--check", type=Path, metavar="PAIRS_JSON")
    parser.add_argument("--notes", default="army-notes.json")
    args = parser.parse_args()

    with library(patterns=("*.md", "*.txt", "*.json")) as folder:
        found = relate(explanations(folder, args.notes), sections(folder), Matcher(embed, args.minimum))
    DRAFTS.mkdir(parents=True, exist_ok=True)
    draft = DRAFTS / "related.json"
    draft.write_text(json.dumps({"edition": 11, "related": found}, indent=2) + "\n", encoding="utf-8")
    print(upload_command(draft, "space-marines/related.json"))
    if args.check is not None:
        pairs = json.loads(args.check.read_text(encoding="utf-8"))
        print(f"{hits(found, pairs)} of {len(pairs)}")


if __name__ == "__main__":
    main()
