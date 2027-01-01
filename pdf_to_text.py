#!/usr/bin/env python3
"""Turn a PDF into a text file, with page markers, inside one of your folders."""
import argparse
import subprocess
from pathlib import Path

from common import DRAFTS, FACTIONS, upload_command

# Uses the PDF reader built into macOS.
EXTRACT = """
ObjC.import('PDFKit');
function run(a) {
  const d = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(a[0]));
  const out = [];
  for (let i = 0; i < d.pageCount; i++) {
    const s = d.pageAtIndex(i).string;
    out.push("\\n\\n[PDF page " + (i + 1) + "]\\n" + (s.isNil() ? "" : ObjC.unwrap(s)));
  }
  $(out.join("")).writeToFileAtomicallyEncodingError(a[1], true, 4, null);
  return d.pageCount + " pages";
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("folder", choices=["core-rules", *FACTIONS])
    args = parser.parse_args()
    if not args.pdf.is_file():
        raise SystemExit(f"No such file: {args.pdf}")
    target = DRAFTS / args.folder / f"{args.pdf.stem}.txt"
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["osascript", "-l", "JavaScript", "-e", EXTRACT,
                    str(args.pdf.resolve()), str(target.resolve())], check=True)
    print(f"Saved {target}")
    print("Upload:", upload_command(target, f"{args.folder}/{target.name}"))


if __name__ == "__main__":
    main()
