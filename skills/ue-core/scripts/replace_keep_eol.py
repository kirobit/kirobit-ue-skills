#!/usr/bin/env python3
"""Replace text in a file without changing its line endings or any byte outside the replacement.

The Edit tool, Git Bash `sed -i` and Python text-mode writes can flatten a CRLF file to LF, so every
line shows as changed in `p4 diff`. This tool works on raw bytes instead:

- OLD and NEW are written with plain newlines (any CRLF in them is folded to LF first).
- Each newline in OLD matches either CRLF or LF in the file, so the match works in CRLF, LF and
  mixed files alike.
- Each newline in NEW is written as the line ending the matched text used (its majority; the
  file's majority when the match has no newline, or on a tie). Bytes outside the match are
  untouched, so a UTF-8 BOM and the line endings of every other line stay as they were.
- Like the Edit tool, OLD must match exactly once; pass --all to replace every match.

The file must be UTF-8 (with or without BOM). Exit codes: 0 replaced, 1 not found / not unique /
not UTF-8, 2 bad arguments.

Usage:
    python <skills-dir>/ue-core/scripts/replace_keep_eol.py FILE OLD NEW
    python <skills-dir>/ue-core/scripts/replace_keep_eol.py FILE --old-file old.txt --new-file new.txt
    python <skills-dir>/ue-core/scripts/replace_keep_eol.py FILE OLD --new-file new.txt --all
Options:
    --old-file / --new-file   read OLD / NEW from a file (exact bytes, for multi-line text)
    --trim-final-newline      drop one trailing newline from text read with --old-file/--new-file
    --all                     replace every match instead of requiring exactly one
    --dry-run                 report what would change, write nothing
"""
import argparse
import re
import sys
from pathlib import Path


def fail(message: str, code: int = 1):
    print(f"replace_keep_eol: {message}", file=sys.stderr)
    sys.exit(code)


def read_text_arg(path: str, trim_final_newline: bool) -> str:
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        fail(f"cannot read {path}: {error}", 2)
    if trim_final_newline:
        if text.endswith("\r\n"):
            text = text[:-2]
        elif text.endswith("\n"):
            text = text[:-1]
    return text


def majority_eol(raw: bytes, fallback: bytes) -> bytes:
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n") - crlf
    if crlf > lf:
        return b"\r\n"
    if lf > crlf:
        return b"\n"
    return fallback


def line_of(raw: bytes, offset: int) -> int:
    return raw.count(b"\n", 0, offset) + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("file")
    parser.add_argument("texts", nargs="*", metavar="OLD NEW", help="OLD and NEW, minus any given by file")
    parser.add_argument("--old-file")
    parser.add_argument("--new-file")
    parser.add_argument("--trim-final-newline", action="store_true")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    positional = list(args.texts)
    expected = 2 - (args.old_file is not None) - (args.new_file is not None)
    if len(positional) != expected:
        fail(f"expected {expected} positional text argument(s) after FILE, got {len(positional)}", 2)
    old = read_text_arg(args.old_file, args.trim_final_newline) if args.old_file else positional.pop(0)
    new = read_text_arg(args.new_file, args.trim_final_newline) if args.new_file else positional.pop(0)

    old = old.replace("\r\n", "\n")
    new = new.replace("\r\n", "\n")
    if not old:
        fail("OLD is empty", 2)
    if old == new:
        fail("OLD and NEW are identical", 2)

    path = Path(args.file)
    try:
        raw = path.read_bytes()
    except OSError as error:
        fail(f"cannot read {path}: {error}", 2)
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError as error:
        fail(f"{path} is not UTF-8 ({error}); refusing to edit")

    # Each newline in OLD matches CRLF or LF; everything else is literal.
    pattern = re.compile(b"\r?\n".join(re.escape(part.encode("utf-8")) for part in old.split("\n")))
    matches = list(pattern.finditer(raw))
    if not matches:
        fail(f"OLD not found in {path}")
    if len(matches) > 1 and not args.all:
        lines = ", ".join(str(line_of(raw, m.start())) for m in matches)
        fail(f"OLD matches {len(matches)} times in {path} (lines {lines}); add context to make it unique, or pass --all")

    file_eol = majority_eol(raw, b"\r\n" if b"\r\n" in raw else b"\n")
    pieces = []
    cursor = 0
    for match in matches:
        eol = majority_eol(match.group(0), file_eol)
        pieces.append(raw[cursor:match.start()])
        pieces.append(new.encode("utf-8").replace(b"\n", eol))
        cursor = match.end()
    pieces.append(raw[cursor:])
    result = b"".join(pieces)

    eol_name = {b"\r\n": "CRLF", b"\n": "LF"}[file_eol]
    verb = "would replace" if args.dry_run else "replaced"
    print(f"{verb} {len(matches)} occurrence(s) in {path} (file EOL: {eol_name})")
    if not args.dry_run:
        path.write_bytes(result)


if __name__ == "__main__":
    main()
