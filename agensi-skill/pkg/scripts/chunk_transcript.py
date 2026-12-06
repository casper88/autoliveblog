#!/usr/bin/env python3
"""Split a timestamped transcript into labelled stretches for a map-reduce pass.

Reads the output of normalize_transcript.py on stdin and cuts it only on
[HH:MM:SS] marker boundaries, so no sentence is torn in half. Each stretch is
labelled with the absolute span it covers, which is where the per-stretch
summaries take their timestamps from.

    python chunk_transcript.py --max-chars 30000 < transcript.txt
    python chunk_transcript.py --max-seconds 1800 --list < transcript.txt

Standard library only. No network access.
"""
import argparse
import re
import sys

MARKER = re.compile(r"\[(\d{1,2}):(\d{2}):(\d{2})\]")

# Titles and transcripts are routinely non-ASCII, and a Windows console
# defaults to a codepage that cannot encode them: without this, the script
# dies on a Japanese episode title instead of printing it.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

def hms(seconds):
    s = max(0, int(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return "%02d:%02d:%02d" % (h, m, sec)


def marker_positions(text):
    """[(char_offset, seconds)] for every [HH:MM:SS] marker, in order."""
    out = []
    for m in MARKER.finditer(text):
        h, mnt, s = (int(g) for g in m.groups())
        out.append((m.start(), h * 3600 + mnt * 60 + s))
    return out


def split(text, max_chars, max_seconds):
    """-> [(start_seconds, end_seconds_or_None, body)]"""
    marks = marker_positions(text)
    if not marks:
        return [(None, None, text.strip())]

    # Anything before the first marker belongs with the first stretch.
    bounds = []
    cut_start, cut_time = marks[0][0], marks[0][1]
    for offset, seconds in marks[1:]:
        too_long = (offset - cut_start) >= max_chars
        too_late = max_seconds and (seconds - cut_time) >= max_seconds
        if too_long or too_late:
            bounds.append((cut_start, offset, cut_time, seconds))
            cut_start, cut_time = offset, seconds
    bounds.append((cut_start, len(text), cut_time, None))

    chunks = []
    for i, (a, b, t0, t1) in enumerate(bounds):
        body = text[:b].strip() if i == 0 else text[a:b].strip()
        if body:
            chunks.append((t0, t1, body))
    return chunks


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="?", help="input file; omit to read stdin")
    ap.add_argument("--max-chars", type=int, default=30000,
                    help="soft character limit per stretch (default 30000)")
    ap.add_argument("--max-seconds", type=int, default=0,
                    help="also cut after this many seconds (0 = off)")
    ap.add_argument("--list", action="store_true",
                    help="print only the stretch table, not the text")
    args = ap.parse_args()

    if args.path:
        with open(args.path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    else:
        text = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    if not text.strip():
        sys.exit("empty input")

    chunks = split(text, max_chars=max(2000, args.max_chars),
                   max_seconds=args.max_seconds)
    n = len(chunks)

    if args.list:
        for i, (t0, t1, body) in enumerate(chunks, 1):
            span = ("%s ~ %s" % (hms(t0), hms(t1)) if t0 is not None and t1
                    else ("from %s to the end" % hms(t0) if t0 is not None
                          else "no timestamps"))
            print("%d/%d  %-28s %7d chars" % (i, n, span, len(body)))
        return

    for i, (t0, t1, body) in enumerate(chunks, 1):
        if t0 is None:
            label = "no timestamps in source"
        elif t1 is None:
            label = "%s ~ end" % hms(t0)
        else:
            label = "%s ~ %s" % (hms(t0), hms(t1))
        print("=== STRETCH %d of %d - %s ===" % (i, n, label))
        print(body)
        print()

    print("# %d stretches. Summarize each on its own, then merge: every bullet "
          "opens with a zero-padded [HH:MM:SS] of the WHOLE recording, taken "
          "from the stretch labels above." % n, file=sys.stderr)


if __name__ == "__main__":
    main()
