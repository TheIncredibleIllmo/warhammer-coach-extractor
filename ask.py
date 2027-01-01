#!/usr/bin/env python3
"""Ask a rules question. Only the passages that match it are sent to the model."""
import argparse
import math
import re
from collections import Counter

from pathlib import Path

from common import FACTIONS, MODEL, library, ollama

# These repeat text that is already in other files.
DUPLICATES = {"1-basic-rules.txt", "2-battle-round-phases.txt",
              "3-terrain-objectives-stratagems.txt", "4-space-marines-faction-pack.txt"}
LEGENDS = "4d-sm-legends-datasheets.txt"
STOP = set("a an and are as at be by can do does for from how i if in is it its me my of on or "
           "the this to unit what when which who with you your".split())


def words(text):
    found = re.findall(r"[a-z0-9]+(?:\+)?", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in found if w not in STOP]


def _strip_header(text):
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\r\n") != "---":
        return text
    for index, line in enumerate(lines[1:], 1):
        if line.rstrip("\r\n") == "---":
            return "".join(lines[index + 1:])
    return text


def _split_markdown(source, text):
    if len(text) <= 6000:
        return [(str(source), text)]
    chunks = []
    for part in re.split(r"(?m)^(?=## )", text):
        if not part.strip():
            continue
        if part.startswith("## "):
            heading = part.splitlines()[0][3:].split("   ", 1)[0].strip()
            chunks.append((f"{source}, {heading}", part))
        else:
            chunks.append((str(source), part))
    return chunks


def load_chunks(folder, legends=False, faction=None):
    """One chunk per PDF page, markdown section, or file. A faction skips the other factions."""
    folder = Path(folder)
    chunks = []
    paths = sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix in (".txt", ".md"))
    for path in paths:
        if path.name in DUPLICATES or path.name == "register.md" or (path.name == LEGENDS and not legends):
            continue
        source = path.relative_to(folder)
        if any(part in ("archive", "army-lists") for part in source.parts[:-1]):
            continue
        if faction and len(source.parts) > 1 and source.parts[0] not in (faction, "core-rules"):
            continue
        text = _strip_header(path.read_text(encoding="utf-8", errors="replace"))
        if path.suffix == ".md":
            chunks += _split_markdown(source, text)
            continue
        pages = re.split(r"\n\[PDF page (\d+)\]\n", text)
        if len(pages) == 1:
            chunks.append((str(source), text))
        else:
            chunks += [(f"{source}, page {n}", body)
                       for n, body in zip(pages[1::2], pages[2::2]) if len(body.strip()) > 80]
    return chunks


def search(question, chunks, limit):
    """Rank chunks with BM25, a standard keyword scoring method."""
    docs = [Counter(words(body)) for _, body in chunks]
    average = sum(sum(d.values()) for d in docs) / len(docs)
    scores = [0.0] * len(docs)
    for term in set(words(question)):
        with_term = sum(term in d for d in docs)
        if not with_term:
            continue
        weight = math.log(1 + (len(docs) - with_term + 0.5) / (with_term + 0.5))
        for i, d in enumerate(docs):
            size = sum(d.values())
            scores[i] += weight * d[term] * 2.2 / (d[term] + 1.2 * (0.25 + 0.75 * size / average))
    best = sorted(range(len(docs)), key=lambda i: -scores[i])[:limit]
    return [chunks[i] for i in best if scores[i] > 0]


def answer(question, chunks, args):
    found = search(question, chunks, args.top)
    if not found:
        print("Nothing in your files matches. Try the wording used in the rules.")
        return
    passages = "\n\n".join(f"=== {source} ===\n{body}" for source, body in found)
    reply = ollama({
        "model": args.model, "think": False,
        "system": "You are a Warhammer 40,000 rules helper. Answer only from the passages "
                  "provided. Name the file and page you "
                  "used. If the passages do not contain the answer, say so. Never guess.",
        "prompt": f"{passages}\n\nQuestion: {question}",
        "options": {"num_ctx": 16384, "temperature": 0.2},
    })
    print("\n" + reply["response"].strip())
    print("\nSearched: " + "; ".join(source for source, _ in found))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="*", help="leave empty to chat")
    parser.add_argument("--top", type=int, default=6, help="passages to send (default 6)")
    parser.add_argument("--faction", choices=FACTIONS,
                        help="search only the core rules and this faction")
    parser.add_argument("--legends", action="store_true", help="also search Legends datasheets")
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()

    with library() as folder:
        chunks = load_chunks(folder, args.legends, args.faction)
    if not chunks:
        raise SystemExit("No rules files found in the library.")
    if args.question:
        answer(" ".join(args.question), chunks, args)
        return
    print(f"{len(chunks)} passages loaded. Each question stands alone. Empty line to quit.")
    while True:
        try:
            question = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not question:
            break
        answer(question, chunks, args)


if __name__ == "__main__":
    main()
