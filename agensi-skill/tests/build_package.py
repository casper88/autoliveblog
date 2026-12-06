#!/usr/bin/env python3
"""Build the submission ZIP from pkg/ and check it against Agensi's limits.

Run from the agensi-skill directory:

    python tests/build_package.py

Writes video-podcast-deep-summary.zip and refuses to leave a broken one behind:
if any check fails it deletes the archive and exits non-zero, so a failed build
cannot be mistaken for a shippable one.
"""

import io
import os
import sys
import zipfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "pkg")
OUT = os.path.join(ROOT, "video-podcast-deep-summary.zip")

# Agensi's published packaging limits.
MAX_FILES = 1000
MAX_TEXT_FILES = 200          # non-SKILL.md text files
MAX_CHARS = 6_000_000
MAX_ZIP = 50 * 1024 * 1024
SCRIPT_SOFT_LIMIT = 20 * 1024  # guidance, not a hard cap

BINARY_EXT = {".exe", ".dll", ".so", ".dylib", ".bin", ".whl", ".pyc", ".zip"}
SKIP_DIRS = {"__pycache__", ".git"}


def collect():
    found = []
    for base, dirs, files in os.walk(PKG):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in sorted(files):
            full = os.path.join(base, f)
            found.append((full, os.path.relpath(full, PKG).replace(os.sep, "/")))
    return sorted(found, key=lambda x: x[1])


def main():
    files = collect()
    if not files:
        print("no files under pkg/")
        return 1

    problems = []
    chars = 0
    skills = [a for _, a in files if os.path.basename(a) == "SKILL.md"]
    text_files = 0
    biggest_script = 0

    for full, arc in files:
        ext = os.path.splitext(arc)[1].lower()
        if ext in BINARY_EXT:
            problems.append("binary or archive file: %s" % arc)
            continue
        raw = io.open(full, "rb").read()
        if b"\x00" in raw:
            problems.append("not a text file: %s" % arc)
            continue
        try:
            chars += len(raw.decode("utf-8"))
        except UnicodeDecodeError:
            problems.append("not valid UTF-8: %s" % arc)
            continue
        if os.path.basename(arc) != "SKILL.md":
            text_files += 1
        if ext == ".py":
            biggest_script = max(biggest_script, len(raw))

    if len(skills) != 1:
        problems.append("expected exactly 1 SKILL.md, found %d" % len(skills))
    if len(files) > MAX_FILES:
        problems.append("too many files: %d" % len(files))
    if text_files > MAX_TEXT_FILES:
        problems.append("too many non-SKILL text files: %d" % text_files)
    if chars > MAX_CHARS:
        problems.append("too many characters: %d" % chars)

    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for full, arc in files:
            z.write(full, arc)
    size = os.path.getsize(OUT)
    if size > MAX_ZIP:
        problems.append("zip too large: %d bytes" % size)

    print("files ................. %d / %d" % (len(files), MAX_FILES))
    print("SKILL.md count ........ %d -> listing type: %s"
          % (len(skills), "skill" if len(skills) == 1 else "INVALID"))
    print("non-SKILL text files .. %d / %d" % (text_files, MAX_TEXT_FILES))
    print("total characters ...... %d / %d" % (chars, MAX_CHARS))
    print("largest script ........ %.1f KB / %d KB guidance"
          % (biggest_script / 1024.0, SCRIPT_SOFT_LIMIT // 1024))
    print("zip size .............. %.1f KB / %d MB"
          % (size / 1024.0, MAX_ZIP // (1024 * 1024)))
    for _, arc in files:
        print("   %s" % arc)

    if biggest_script > SCRIPT_SOFT_LIMIT:
        print("note: a script is over the %d KB guidance" % (SCRIPT_SOFT_LIMIT // 1024))
    if problems:
        print("checks ................ FAILED")
        for p in problems:
            print("   - %s" % p)
        os.remove(OUT)
        print("removed %s so a failed build cannot be submitted" % os.path.basename(OUT))
        return 1
    print("checks ................ ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
