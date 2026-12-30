#!/usr/bin/env python3
"""Turn photos of datasheets into plain text files.

Words and layout come from macOS text recognition. The numbers in the tables are
read by a local Ollama vision model from enlarged crops, because text
recognition often skips a lone digit. Always check the result against the book.
"""
import argparse
import base64
import difflib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from common import DATA_DIR, FACTIONS, MODEL, ollama

HERE = Path(__file__).resolve().parent
TOOL = HERE / ".build" / "imgtool"
STATS = ["M", "T", "SV", "W", "LD", "OC"]
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".heic", ".tif", ".tiff", ".webp"}


def build_tool():
    source = HERE / "imgtool.swift"
    if TOOL.exists() and TOOL.stat().st_mtime > source.stat().st_mtime:
        return
    TOOL.parent.mkdir(exist_ok=True)
    print("Compiling the image helper (first run only)...")
    subprocess.run(["swiftc", "-O", str(source), "-o", str(TOOL)], check=True)


def recognise(image):
    out = subprocess.run([str(TOOL), "ocr", str(image)], check=True, capture_output=True, text=True)
    return json.loads(out.stdout)


def read_crop(image, box, prompt, fields, model):
    """Ask the vision model to copy the fields found in one region."""
    x, y, w, h = box
    with tempfile.TemporaryDirectory() as tmp:
        crop = Path(tmp) / "crop.png"
        subprocess.run([str(TOOL), "crop", str(image), str(crop), str(x), str(y),
                        str(min(w, 1 - x)), str(min(h, 1 - y))], check=True)
        answer = ollama({
            "model": model, "prompt": prompt, "think": False,
            "images": [base64.b64encode(crop.read_bytes()).decode()],
            "format": {"type": "object", "required": fields,
                       "properties": {f: {"type": "string"} for f in fields}},
            "options": {"temperature": 0, "num_ctx": 4096},
        })
    return json.loads(answer["response"])


def find(lines, pattern):
    return next((l for l in sorted(lines, key=lambda l: l["y"])
                 if re.search(pattern, l["t"], re.I)), None)


def paragraphs(lines):
    """Join recognised lines into paragraphs, using the vertical gaps."""
    result, last = [], None
    for l in sorted(lines, key=lambda l: (round(l["y"], 2), l["x"])):
        text = l["t"].strip()
        new = last is None or l["y"] - (last["y"] + last["h"]) > l["h"] * 0.6 or text[:1] in "•■▪"
        if new:
            result.append(text)
        else:
            result[-1] += " " + text
        last = l
    return result


TAGS = ["ASSAULT", "BLAST", "CONVERSION", "DEVASTATING WOUNDS", "EXTRA ATTACKS", "HAZARDOUS",
        "HEAVY", "IGNORES COVER", "INDIRECT FIRE", "LANCE", "LETHAL HITS", "MELTA", "ONE SHOT",
        "PISTOL", "PRECISION", "PSYCHIC", "RAPID FIRE", "SUSTAINED HITS", "TORRENT", "TWIN-LINKED"]


def fix_tag(tag):
    """Correct small recognition mistakes in a weapon ability, keeping its number."""
    tag = tag.strip().upper()
    if tag.startswith("ANTI-"):
        return tag
    word, number = re.fullmatch(r"(.*?)(?:\s*(D\d\+?|\d+\+?))?", tag).groups()
    squash = lambda t: t.replace(" ", "")
    known = {squash(t): t for t in TAGS}
    best = difflib.get_close_matches(squash(word), known, n=1, cutoff=0.75)
    return f"{known[best[0]] if best else word} {number or ''}".strip()


def fix_label(label):
    """Rewrite 'Name (tag, tag]' as 'Name [TAG, TAG]'."""
    match = re.fullmatch(r"(.*?)\s*[\[({](.*?)[\])}]?", label)
    if not match:
        return label
    return f"{match[1]} [{', '.join(fix_tag(t) for t in match[2].split(',') if t.strip())}]"


def clean(value):
    value = value.strip().replace("”", '"').replace("’’", '"').replace("*", '"').replace("°", '"')
    # a 6 in "D6" is sometimes read as a letter
    return re.sub(r"^D[EGBb](?=$|\+)", "D6", value)


def suspicious(key, value):
    patterns = {
        "range": r'(\d+"|Melee)', "a": r"(\d*D\d(\+\d+)?|\d+)", "skill": r"([2-6]\+|N/A)",
        "s": r"\d+", "ap": r"(0|-\d)", "d": r"(\d*D\d(\+\d+)?|\d+)",
        "M": r'(\d+\+?"|-)', "T": r"\d+", "SV": r"[2-7]\+", "W": r"\d+", "LD": r"\d+\+", "OC": r"\d+",
    }
    return not re.fullmatch(patterns[key], value)


def weapon_table(image, lines, header, end_y, skill_name, model):
    """Read one weapon table. Rows are located by the text in the range column."""
    ranges = find([l for l in lines if abs(l["y"] - header["y"]) < 0.02], r"^RANGE$")
    if not ranges:
        return []
    top = header["y"] + header["h"]
    anchors = sorted((l for l in lines
                      if top < l["y"] < end_y and abs(l["x"] - ranges["x"]) < 0.04
                      and re.search(r"\d|Melee", l["t"])), key=lambda l: l["y"])
    damage = find([l for l in lines if abs(l["y"] - header["y"]) < 0.02], r"^D$")
    left = max(header["x"] - 0.01, 0)
    right = (damage["x"] + 0.035) if damage else ranges["x"] + 0.27
    rows = []
    for i, a in enumerate(anchors):
        y = a["y"] - a["h"] * 0.5
        limit = anchors[i + 1]["y"] - a["h"] * 0.5 if i + 1 < len(anchors) else end_y
        height = min(limit - y, a["h"] * 2.6)
        # numbers: a crop of just the six cells is read far more reliably than the whole row
        start = ranges["x"] - 0.015
        row = read_crop(
            image, (start, y, right - start, min(height, a["h"] * 2.0)),
            "This is one row of a table with six cells, left to right: range, attacks, "
            "skill, strength, AP, damage. Copy each cell exactly.",
            ["range", "a", "skill", "s", "ap", "d"], model)
        row = {k: clean(v) for k, v in row.items()}
        # name and [ABILITY] tags come from text recognition of the left column
        words = sorted((l for l in lines
                        if y - 0.005 < l["y"] < y + min(limit - y, a["h"] * 3.5) - a["h"] * 0.3
                        and left <= l["x"] < ranges["x"] - 0.04),
                       key=lambda l: (round(l["y"], 2), l["x"]))
        row["label"] = fix_label(" ".join(l["t"].strip() for l in words)) or "UNREAD NAME"
        rows.append(row)
    out = []
    for r in rows:
        check = [k for k in ("range", "a", "skill", "s", "ap", "d") if suspicious(k, r[k])]
        out.append(f"- {r['label']}: Range {r['range']} | A {r['a']} | "
                   f"{skill_name} {r['skill']} | S {r['s']} | AP {r['ap']} | D {r['d']}"
                   + (f"   <-- CHECK {', '.join(check)}" if check else ""))
    return out


def parse_page(image, model):
    """Return (unit name, {section title: [lines]}) for one photo."""
    lines = recognise(image)
    if not lines:
        raise ValueError("no text found")
    title = min((l for l in lines if l["y"] < 0.15 and len(l["t"]) > 3),
                key=lambda l: (-round(l["h"], 2), l["y"]), default=None)
    if not title:
        raise ValueError("no unit name found at the top of the photo")
    name = title["t"].strip().upper()
    sections = {}

    ranged = find(lines, r"^\W*RANGED WEAPONS")
    melee = find(lines, r"MELEE\s*WEAPONS")
    abilities = find(lines, r"^ABILITIES$")
    wargear = find(lines, r"^WARGEAR OPTIONS")
    composition = find(lines, r"^UNIT COMPOSITION")
    keywords = find(lines, r"^KEYWORDS")
    faction = find(lines, r"^FACTION KEYWORDS")
    footer = min([l["y"] for l in (keywords, faction) if l] or [1.0]) - 0.005
    note = find(lines, r"before selecting targets|befare selecting")

    first_table = ranged or melee
    if first_table:
        top = title["y"] + title["h"]
        stats = read_crop(
            image, (0, top, 0.40, max(first_table["y"] - top - 0.03, 0.08)),
            "Copy the unit characteristics shown in the boxes: M, T, SV, W, LD, OC.", STATS, model)
        stats = {k: clean(v) for k, v in stats.items()}
        check = [k for k in STATS if suspicious(k, stats[k])]
        sections["STATS"] = [" | ".join(f"{k} {stats[k]}" for k in STATS)
                             + (f"   <-- CHECK {', '.join(check)}" if check else "")]

    end = note["y"] - 0.005 if note else footer
    if ranged:
        sections["RANGED WEAPONS"] = weapon_table(
            image, lines, ranged, melee["y"] - 0.01 if melee else end, "BS", model)
    if melee:
        sections["MELEE WEAPONS"] = weapon_table(image, lines, melee, end, "WS", model)

    def column(header, right_edge):
        return paragraphs([l for l in lines
                           if header["x"] - 0.02 <= l["x"] < right_edge
                           and header["y"] + header["h"] < l["y"] < footer])

    if abilities:
        sections["ABILITIES"] = column(abilities, 1.0)
    if wargear:
        sections["WARGEAR OPTIONS"] = column(wargear, composition["x"] - 0.02 if composition else 1.0)
    if composition:
        sections["UNIT COMPOSITION"] = column(composition, 1.0)
    if keywords:
        sections["KEYWORDS"] = [re.sub(r"^KEYWORDS:?\s*", "", keywords["t"], flags=re.I).upper()]
    if faction:
        sections["FACTION KEYWORDS"] = [l.upper() for l in paragraphs(
            [l for l in lines if l["x"] >= faction["x"] - 0.02 and l["y"] > faction["y"] + faction["h"] * 0.5])]
    return name, sections


def faction_of(sections):
    printed = " ".join(sections.get("FACTION KEYWORDS", [])).upper()
    return next((folder for folder, keyword in FACTIONS.items() if keyword in printed), None)


def render(name, sections):
    parts = [f"DATASHEET: {name}"]
    for title, body in sections.items():
        if body:
            parts.append(f"\n## {title}\n" + "\n".join(body))
    return "\n".join(parts) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("photos", nargs="+", type=Path, help="photos, or folders of photos")
    parser.add_argument("--faction", choices=FACTIONS,
                        help="only needed if the faction keywords cannot be read from the photo")
    parser.add_argument("--out", type=Path, help="save here instead of the faction folder")
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()

    images = []
    for p in args.photos:
        images += sorted(f for f in p.iterdir() if f.suffix.lower() in IMAGE_TYPES) if p.is_dir() else [p]
    build_tool()

    units, failed = {}, []
    for image in images:
        print(f"Reading {image.name}...")
        try:
            name, sections = parse_page(image, args.model)
        except (ValueError, subprocess.CalledProcessError) as error:
            failed.append(f"{image.name}: {error}")
            continue
        # front and back of the same unit end up in one file
        merged = units.setdefault(name, {})
        for title, body in sections.items():
            if body and title not in merged:
                merged[title] = body

    for name, sections in units.items():
        faction = args.faction or faction_of(sections)
        folder = args.out or (DATA_DIR / faction / "datasheets" if faction else DATA_DIR / "unsorted")
        if folder.name == "unsorted":
            print(f"{name}: faction not recognised, use --faction", file=sys.stderr)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".txt")
        path.write_text(render(name, sections))
        print(f"Saved {path}")
    for message in failed:
        print(f"FAILED {message}", file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
