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
from datetime import date
from pathlib import Path

from common import DRAFTS, FACTIONS, MODEL, ollama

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


def read_crop(image, box, prompt, fields, model, limit=200):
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
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": limit},
        })
    return json.loads(answer["response"])


def find(lines, pattern):
    return next((l for l in sorted(lines, key=lambda l: l["y"])
                 if re.search(pattern, l["t"], re.I)), None)


def centre(line):
    return line["y"] + line["h"] / 2


def tidy(text):
    """An inch mark after a number is often read as i or a degree sign."""
    return re.sub(r'(?<=\d)[i°](?=\s|R\b|[.,;)]|$)', '"', text).replace('"R.', '" R.')


BULLET = r"^[•■▪◦]\s*"
# "Name:" or "Name (detail): " at the start of a line begins a new ability
ABILITY_TITLE = r"^[A-Z][A-Za-z'’\- ]+(\([^)]*\))?:"


def paragraphs(lines):
    """Join recognised lines into paragraphs, keeping one level of sub-bullets."""
    bullets = [l["x"] for l in lines if re.match(BULLET, l["t"])]
    result, last = [], None
    for l in sorted(lines, key=centre):
        text = tidy(l["t"].strip())
        bullet = re.match(BULLET, text)
        if (last is None or bullet or re.match(ABILITY_TITLE, text)
                or l["y"] - (last["y"] + last["h"]) > l["h"] * 0.6):
            if bullet:
                mark = "  - " if l["x"] > min(bullets) + 0.015 else "• "
                text = mark + text[bullet.end():]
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
    value = re.sub(r'^(\d+)(\^v|[vi°])$', r'\1"', value)
    value = re.sub(r"^[0O](?=[36](\+|$))", "D", value)
    value = re.sub(r"^([2-6])\^$", r"\1+", value)
    return re.sub(r"^D[EGBb](?=$|\+)", "D6", value)


def suspicious(key, value):
    patterns = {
        "range": r'(\d+"|Melee)', "a": r"(\d*D\d(\+\d+)?|\d+)", "skill": r"([2-6]\+|N/A)",
        "s": r"\d+", "ap": r"(0|-\d)", "d": r"(\d*D\d(\+\d+)?|\d+)",
        "M": r'(\d+\+?"|-)', "T": r"\d+", "SV": r"[2-7]\+", "W": r"\d+", "LD": r"\d+\+", "OC": r"\d+",
    }
    return not re.fullmatch(patterns[key], value)


def weapon_names(lines):
    """Group the lines of the name column into one block per weapon profile."""
    blocks, banner = [], []
    for l in sorted(lines, key=centre):
        text = l["t"].strip()
        if re.match(r"(HUNTER|ANTI)\b.*:", text):
            banner.append(text)  # printed above the name it belongs to
        elif text.startswith("[") and blocks:
            blocks[-1]["t"] += " " + text  # abilities wrapped onto a second line
        else:
            blocks.append({"t": text, "y": centre(l), "banner": banner})
            banner = []
    return blocks


def weapon_table(image, lines, header, end_y, skill_name, model):
    """Read one weapon table. Rows are located by the text in the number columns."""
    level = [l for l in lines if abs(l["y"] - header["y"]) < 0.035]
    ranges = find(level, r"^RANGE$")
    if not ranges:
        return ["- TABLE NOT READ   <-- CHECK"]
    damage = find(level, r"^D$")
    left = max(header["x"] - 0.01, 0)
    right = (damage["x"] + 0.035) if damage else ranges["x"] + 0.27
    top = header["y"] + header["h"]
    inside = [l for l in lines if top < centre(l) < end_y and left <= l["x"] < right]

    rows = []  # lines of numbers that sit at the same height
    numbers = [l for l in inside if l["x"] >= ranges["x"] - 0.04 and re.search(r"\d|Melee", l["t"])]
    for l in sorted(numbers, key=centre):
        if rows and centre(l) - centre(rows[-1][-1]) < 0.015:
            rows[-1].append(l)
        else:
            rows.append([l])
    names = weapon_names([l for l in inside if l["x"] < ranges["x"] - 0.04
                          and re.search(r"[A-Za-z]{2}", l["t"])])
    # photos are often tilted: compare names with the cell nearest to them (the range)
    level_of = [centre(min(r, key=lambda l: l["x"])) for r in rows]
    owned = [[] for _ in rows]
    unmatched = []
    for name in names:
        near = min(range(len(rows)), default=None,
                   key=lambda i: abs(level_of[i] - name["y"]))
        if near is None or abs(level_of[near] - name["y"]) > 0.03:
            unmatched.append(name)
        else:
            owned[near].append(name)

    out = []
    for i, cells in enumerate(rows):
        h = sorted(l["h"] for l in cells)[len(cells) // 2]
        y = min(l["y"] for l in cells) - h * 0.5
        limit = min(l["y"] for l in rows[i + 1]) if i + 1 < len(rows) else end_y
        start = ranges["x"] - 0.015
        # numbers: a crop of just the six cells is read far more reliably than the whole row
        row = read_crop(
            image, (start, y, right - start, min(limit - y, h * 2.0)),
            "This is one row of a table with six cells, left to right: range, attacks, "
            "skill, strength, AP, damage. Copy each cell exactly.",
            ["range", "a", "skill", "s", "ap", "d"], model)
        row = {k: clean(v) for k, v in row.items()}
        label = " ".join(fix_label(" ".join(n["banner"] + [n["t"]])) for n in owned[i])
        check = [k for k in ("range", "a", "skill", "s", "ap", "d")
                 if suspicious(k, row[k]) and not (k == "skill" and "TORRENT" in label)]
        if len(owned[i]) != 1:
            check.insert(0, "name")
        out.append(f"- {label or 'UNREAD NAME'}: Range {row['range']} | A {row['a']} | "
                   f"{skill_name} {row['skill']} | S {row['s']} | AP {row['ap']} | D {row['d']}"
                   + (f"   <-- CHECK {', '.join(check)}" if check else ""))
    out += [f"- {n['t']}: NUMBERS NOT READ   <-- CHECK" for n in unmatched]
    return out


HEADERS = {
    "ABILITIES": r"^\W*ABILITIES$", "WARGEAR OPTIONS": r"^\W*WARGEAR OPTIONS",
    "UNIT COMPOSITION": r"^\W*UNIT COMPOSITION", "PSYCHIC ABILITIES": r"^\W*PSYCHIC ABILITIES$",
    "WARGEAR ABILITIES": r"^WARGEAR ABILITIES", "TRANSPORT": r"^TRANSPORT$",
    "LEADER": r"^LEADER$", "DAMAGED": r"^DAMAGED\b",
}


def second_reading(image, body, model):
    """Read a block of text again with the vision model. Return it if the two disagree."""
    x = max(min(l["x"] for l in body) - 0.01, 0)
    y = max(min(l["y"] for l in body) - 0.008, 0)
    right = min(max(l["x"] + l["w"] for l in body) + 0.01, 1)
    bottom = min(max(l["y"] + l["h"] for l in body) + 0.008, 1)
    try:
        again = read_crop(image, (x, y, right - x, bottom - y),
                          "Transcribe the text in this image exactly. Write [?] for any word you "
                          "cannot read. Do not guess.", ["text"], model, limit=1500)["text"]
    except ValueError:  # the answer was cut off before it was complete
        return ["<-- CHECK: a second reading failed. Compare this section with the book."]
    words = lambda t: re.findall(r"[a-z0-9]+", t.lower())
    first = " ".join(l["t"] for l in sorted(body, key=centre))
    agreement = difflib.SequenceMatcher(None, words(first), words(again), autojunk=False).ratio()
    if agreement >= 0.9 and "[?]" not in again:
        return []
    return ["<-- CHECK: hard to read in this photo. Compare with the book. Second reading:",
            *[f"> {line.strip()}" for line in again.splitlines() if line.strip()]]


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
    sections, used = {}, [title]

    ranged = find(lines, r"^\W*RANGED WEAPONS")
    melee = find(lines, r"MELEE\s*WEAPONS")
    first_table = ranged or melee
    core = find(lines, r"^CORE ABILITIES")
    army = find(lines, r"^ARMY RULES?")
    faction = find(lines, r"^FACTION KEYWORDS")
    keywords = find([l for l in lines if l["y"] > 0.7 and l["x"] < 0.3], r"KEYW|WOR\w*\W|;")
    footer = min([l["y"] for l in (keywords, faction) if l] or [1.0]) - 0.005
    headers = {key: h for key, pattern in HEADERS.items() if (h := find(lines, pattern))}
    note = find(lines, r"(before|befare) selecting targets")
    # where the right-hand column starts
    right_starts = [h["x"] for h in [core, army, *headers.values()] if h and h["x"] > 0.4]
    split = min(right_starts or [1.02]) - 0.02
    edge = split + 0.28 if right_starts else 1.0
    lines = [l for l in lines if l["x"] < edge and l["x"] + l["w"] > title["x"] - 0.02]

    if first_table:
        top = title["y"] + title["h"]
        stats = read_crop(
            image, (0, top, 0.40, max(first_table["y"] - top - 0.03, 0.08)),
            "Copy the unit characteristics shown in the boxes: M, T, SV, W, LD, OC.", STATS, model)
        stats = {k: clean(v) for k, v in stats.items()}
        check = [k for k in STATS if suspicious(k, stats[k])]
        sections["STATS"] = [" | ".join(f"{k} {stats[k]}" for k in STATS)
                             + (f"   <-- CHECK {', '.join(check)}" if check else "")]
        # the stat labels and boxes above the tables
        used += [l for l in lines if l["x"] < 0.45 and title["y"] < l["y"] < first_table["y"] - 0.01]

    insv = find(lines, r"^INSV|INVULNERABLE")
    if insv:
        value = clean(read_crop(
            image, (insv["x"], max(insv["y"] - 0.03, 0), 0.20, 0.075),
            "Copy the invulnerable save value printed in the shield, such as 4+.",
            ["value"], model)["value"])
        sections["INVULNERABLE SAVE"] = [
            value + ("" if re.fullmatch(r"[2-6]\+\*?", value) else "   <-- CHECK")]
        used.append(insv)

    labels = {key: l for key, l in (("CORE ABILITIES", core), ("ARMY RULES", army)) if l}
    values = {key: [] for key in labels}
    for l in lines:
        near = min(labels, key=lambda k: abs(centre(labels[k]) - centre(l)), default=None)
        if (near and l["x"] > labels[near]["x"] + labels[near]["w"]
                and abs(centre(l) - centre(labels[near])) < 0.03):
            values[near].append(l)
    for key, label in labels.items():
        found = sorted(values[key], key=lambda l: l["x"])
        sections[key] = [", ".join(l["t"].strip() for l in found) or "NOT READ   <-- CHECK"]
        if found:
            sections[key] += second_reading(image, found, model)
        used += [label, *found]

    def next_header(start, right_side):
        below = [h["y"] for h in [*headers.values(), ranged, melee, note]
                 if h and h["y"] > start["y"] + 0.005 and (h["x"] >= split) == right_side]
        return min(below + [footer])

    for key, table, skill in (("RANGED WEAPONS", ranged, "BS"), ("MELEE WEAPONS", melee, "WS")):
        if table:
            end = next_header(table, False) - 0.005
            sections[key] = weapon_table(image, lines, table, end, skill, model)
            used += [l for l in lines if table["y"] - 0.025 <= l["y"] and centre(l) < end
                     and l["x"] < split]
    if note:
        end = next_header(note, False)
        body = [l for l in lines if l["x"] < split and note["y"] - 0.005 <= l["y"] < end - 0.005]
        sections["WEAPON NOTES"] = paragraphs(body)
        used += body

    for key, header in sorted(headers.items(), key=lambda item: item[1]["y"]):
        right_side = header["x"] >= split
        end = next_header(header, right_side)
        body = [l for l in lines if (l["x"] >= split) == right_side
                and header["y"] + header["h"] * 0.7 < centre(l) < end]
        sections[key] = paragraphs(body)
        if body:
            sections[key] += second_reading(image, body, model)
        used += [header, *body]

    if keywords:
        x, y, w, h = (keywords[k] for k in "xywh")
        label = r"^([^;:]*:|\S*(KEY|WOR)\S*)\s*"  # the word KEYWORDS, often half read
        seen = re.sub(label, "", keywords["t"], flags=re.I).upper()
        again = read_crop(image, (max(x, 0), max(y - h * 0.3, 0), w + 0.01, h * 1.6),
                          "Copy this line of text exactly.", ["text"], model)["text"]
        again = re.sub(label, "", again.strip(), flags=re.I).upper()
        # two independent readings: flag any disagreement
        differ = re.sub(r"\W", "", seen) != re.sub(r"\W", "", again)
        sections["KEYWORDS"] = [f"{again}   <-- CHECK (also read as: {seen})" if differ else again]
        used.append(keywords)
    if faction:
        body = [l for l in lines if l["x"] >= faction["x"] - 0.02
                and l["y"] > faction["y"] + faction["h"] * 0.5]
        sections["FACTION KEYWORDS"] = [l.upper() for l in paragraphs(body)]
        used += [faction, *body]

    # nothing recognised below the header art may disappear without a trace
    start = (first_table or title)["y"] - 0.01
    left_over = [l for l in lines if l not in used and l["y"] > start
                 and len(re.findall(r"[A-Za-z0-9]", l["t"])) > 2]
    if left_over:
        sections["UNSORTED TEXT"] = ["<-- CHECK: not placed in any section", *paragraphs(left_over)]
    return name, sections


def faction_of(sections):
    """Folder for the printed faction keyword. A new faction gets a folder named after it."""
    printed = sections.get("FACTION KEYWORDS", [])
    text = " ".join(printed).upper()
    for folder, keyword in FACTIONS.items():
        if keyword in text:
            return folder
    if not printed:
        return None
    first = re.split(r"[;,]", printed[0].upper())[0].strip()
    # a small recognition mistake must not create a second folder for a known faction
    close = difflib.get_close_matches(first, FACTIONS.values(), n=1, cutoff=0.85)
    if close:
        return next(folder for folder, keyword in FACTIONS.items() if keyword == close[0])
    return re.sub(r"[^a-z0-9]+", "-", first.lower()).strip("-") or None


def frontmatter(photos):
    lines = [
        "---",
        "edition: 11",
        "source: photos of the owner's printed datasheet",
        f"read: {date.today().isoformat()}",
        "status: unverified",
        f"photos: {', '.join(photos)}",
        "---",
        "",
    ]
    return "\n".join(lines)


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

    units, sources, failed = {}, {}, []
    for image in images:
        print(f"Reading {image.name}...")
        try:
            name, sections = parse_page(image, args.model)
        except (ValueError, subprocess.CalledProcessError) as error:
            failed.append(f"{image.name}: {error}")
            continue
        # front and back of the same unit end up in one file
        sources.setdefault(name, []).append(image.stem)
        merged = units.setdefault(name, {})
        for title, body in sections.items():
            if body and title == "UNSORTED TEXT":
                merged[title] = merged.get(title, []) + body
            elif body and title not in merged:
                merged[title] = body

    for name, sections in units.items():
        faction = args.faction or faction_of(sections)
        folder = args.out or (DRAFTS / faction / "datasheets" if faction else DRAFTS / "unsorted")
        if folder.name == "unsorted":
            print(f"{name}: faction not recognised, use --faction", file=sys.stderr)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".md")
        path.write_text(frontmatter(sources[name]) + render(name, sections))
        print(f"Saved {path}")
        blob = f"{faction}/datasheets/{path.name}" if faction else f"unsorted/{path.name}"
        print(f'Upload: tools/rules.py put "{path}" "{blob}"')
    for message in failed:
        print(f"FAILED {message}", file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
