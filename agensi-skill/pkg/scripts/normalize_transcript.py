#!/usr/bin/env python3
"""Normalize any transcript source into one timestamped transcript.

Accepts WebVTT, SRT, the word- or segment-level JSON that speech-to-text tools
return, or plain text, on stdin or as a file argument. Emits a single plain-text
transcript with a zero-padded [HH:MM:SS] marker roughly every N seconds.

    python normalize_transcript.py < raw.vtt > transcript.txt
    python normalize_transcript.py raw.json --marker-interval 20

Why this exists: YouTube's rolling auto-captions repeat the previous line inside
every cue, so a raw caption dump is about twice as long as the actual speech.
The duplication has to be removed line-wise, not cue-wise, or it survives.

Standard library only. No network access.
"""
import argparse
import html
import json
import re
import sys

TS_RANGE = re.compile(
    r"(\d{1,2}):(\d{2}):(\d{2})[.,](\d{1,3})\s*-->"
    r"\s*(?:\d{1,2}):(?:\d{2}):(?:\d{2})[.,](?:\d{1,3})"
)
TS_RANGE_SHORT = re.compile(
    r"(\d{1,2}):(\d{2})[.,](\d{1,3})\s*-->\s*(?:\d{1,2}):(?:\d{2})[.,](?:\d{1,3})"
)
TAG = re.compile(r"<[^>]+>")

# Titles and transcripts are routinely non-ASCII, and a Windows console
# defaults to a codepage that cannot encode them: without this, the script
# dies on a Japanese episode title instead of printing it.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

def hms(seconds):
    """Zero-padded HH:MM:SS. Never abbreviated: [35:00] reads as 35 seconds."""
    s = max(0, int(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return "%02d:%02d:%02d" % (h, m, sec)


def parse_cue_text(line):
    # Strip the real markup first and unescape second. The other order
    # would turn a spoken "&lt;c&gt;" into a tag and delete it. Real
    # captions carry &amp; and &gt;, which otherwise reach the summary
    # as a literal "S&amp;P 500".
    return html.unescape(TAG.sub("", line)).strip()


def parse_vtt_srt(text):
    """WebVTT / SRT -> [(start_seconds, [lines])], cue structure preserved."""
    cues = []
    start = None
    buf = []

    def flush():
        nonlocal start, buf
        if start is not None:
            lines = [l for l in buf if l.strip()]
            if lines:
                cues.append((start, lines))
        start, buf = None, []

    for raw in text.splitlines():
        line = raw.strip()
        m = TS_RANGE.match(line)
        if m:
            flush()
            h, mnt, s, ms = m.group(1), m.group(2), m.group(3), m.group(4)
            start = (int(h) * 3600 + int(mnt) * 60 + int(s)
                     + int(ms.ljust(3, "0")) / 1000)
            continue
        m = TS_RANGE_SHORT.match(line)
        if m:
            flush()
            mnt, s, ms = m.group(1), m.group(2), m.group(3)
            start = int(mnt) * 60 + int(s) + int(ms.ljust(3, "0")) / 1000
            continue
        if not line:
            continue
        # Metadata and cue numbers are skipped only OUTSIDE a cue. Inside one,
        # a spoken line that happens to begin with "NOTE" is still speech.
        if start is None:
            # Cue numbers and WEBVTT/NOTE/STYLE/Kind: headers all sit outside a
            # cue, so skipping everything before the first timestamp drops them.
            # The check must stay out here: inside a cue, a spoken line that
            # happens to start with "NOTE" is still speech.
            continue
        text_line = parse_cue_text(line)
        if text_line:
            buf.append(text_line)
    flush()
    return cues


def dedupe(cues):
    """Drop the rolling repetition in auto-captions, comparing line by line."""
    out = []
    prev = set()
    for ts, lines in cues:
        fresh = [l for l in lines if l not in prev]
        prev = set(lines)
        if not fresh:
            continue
        joined = " ".join(fresh).strip()
        if out and out[-1][1] == joined:
            continue
        if joined:
            out.append((ts, joined))
    return out


MS_KEYS = ("start_ms", "startMs", "startMillis", "offset_ms", "offsetMs")
START_KEYS = ("start", "start_time", "startTime", "offset", "from", "begin")


def _num(value):
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _first(d, *keys):
    for k in keys:
        if isinstance(d, dict) and d.get(k) is not None:
            return d[k]
    return None


def _divisor(raws, saw_ms_key, units):
    """How to turn the raw start values into seconds.

    Speech-to-text tools disagree on the unit and rarely say which they use, so
    the decision has to be made from the whole transcript at once: judging each
    value on its own size misreads a word starting at 1500 ms as minute 25.
    """
    if units == "s":
        return 1.0, "seconds (forced)"
    if units == "ms":
        return 1000.0, "milliseconds (forced)"
    if saw_ms_key:
        return 1000.0, "milliseconds (from the field name)"
    values = [v for v in raws if v is not None]
    if not values:
        return 1.0, "seconds"
    # Timings in seconds come out of speech recognition with decimals. Whole
    # numbers throughout, spanning more than ten minutes' worth, mean ms.
    integral = all(abs(v - round(v)) < 1e-9 for v in values)
    if integral and max(values) >= 600:
        return 1000.0, "milliseconds (whole numbers only)"
    return 1.0, "seconds"


def parse_json(text, group_seconds=8.0, units="auto"):
    """Word- or segment-level JSON -> [(start_seconds, line)]."""
    data = json.loads(text)
    if isinstance(data, dict):
        for key in ("words", "segments", "chunks", "cues", "transcript",
                    "results", "utterances"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            plain = _first(data, "text", "transcript", "transcription")
            if isinstance(plain, str):
                return [(None, plain.strip())]
            raise ValueError("unrecognized JSON transcript shape")
    if not isinstance(data, list):
        raise ValueError("unrecognized JSON transcript shape")

    items = []
    saw_ms_key = False
    for entry in data:
        if isinstance(entry, str):
            items.append((None, entry))
            continue
        if not isinstance(entry, dict):
            continue
        word = _first(entry, "text", "word", "value", "transcript")
        if not isinstance(word, str) or not word.strip():
            continue
        raw = _first(entry, *START_KEYS)
        if raw is None:
            raw = _first(entry, *MS_KEYS)
            if raw is not None:
                saw_ms_key = True
        items.append((_num(raw), word.strip()))
    if not items:
        raise ValueError("no usable entries in JSON transcript")

    div, how = _divisor([s for s, _ in items], saw_ms_key, units)
    items = [(s / div if s is not None else None, w) for s, w in items]
    spans = [s for s, _ in items if s is not None]
    if spans:
        print("note: reading the timings as %s, so the recording spans %s to "
              "%s. If that does not match its real length, re-run with "
              "--units s or --units ms." % (how, hms(min(spans)), hms(max(spans))),
              file=sys.stderr)

    # Word-level input: glue words into readable lines, one line per
    # group_seconds, so the result reads like a transcript and not a word list.
    is_word_level = sum(1 for _, w in items if " " not in w) > len(items) * 0.6
    if not is_word_level:
        return items

    lines = []
    cur, cur_start, last = [], None, None
    for start, word in items:
        if cur_start is None:
            cur_start = start
        cur.append(word)
        last = start if start is not None else last
        if (cur_start is not None and last is not None
                and last - cur_start >= group_seconds):
            lines.append((cur_start, " ".join(cur)))
            cur, cur_start, last = [], None, None
    if cur:
        lines.append((cur_start, " ".join(cur)))
    return lines


def to_transcript(entries, marker_interval=30):
    """Join entries, inserting a [HH:MM:SS] marker every marker_interval sec."""
    out = []
    next_marker = 0.0
    for ts, text in entries:
        if ts is None:
            out.append(text)
            continue
        if ts >= next_marker:
            out.append("\n[%s]" % hms(ts))
            next_marker = ts + marker_interval
        out.append(text)
    joined = " ".join(out).replace("\n ", "\n")
    joined = re.sub(r"[ \t]+(\n|$)", r"\1", joined)
    # YouTube writes word timings as "Today<00:00:12><c> ,</c>", so pulling
    # the tags leaves a space before the punctuation. Never after "]", so
    # the markers the chunker splits on stay exactly as written.
    return re.sub(r"(?<!\])[ \t]+([,.;:!?])", r"\1", joined).strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="?", help="input file; omit to read stdin")
    ap.add_argument("--marker-interval", type=int, default=30,
                    help="seconds between [HH:MM:SS] markers (default 30)")
    ap.add_argument("--group-seconds", type=float, default=8.0,
                    help="seconds of words per line for word-level JSON")
    ap.add_argument("--units", choices=("auto", "s", "ms"), default="auto",
                    help="unit of the start values in JSON input (default auto)")
    ap.add_argument("--stats", action="store_true",
                    help="print character count and span to stderr")
    args = ap.parse_args()

    if args.path:
        with open(args.path, encoding="utf-8", errors="replace") as f:
            raw = f.read()
    else:
        raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    if not raw.strip():
        sys.exit("empty input")

    head = raw.lstrip()[:1]
    try:
        if head in "[{":
            entries = parse_json(raw, args.group_seconds, args.units)
        elif "-->" in raw:
            entries = dedupe(parse_vtt_srt(raw))
        else:
            entries = [(None, " ".join(raw.split()))]
            print("note: input carries no timestamps, so the transcript has "
                  "none either. Do not invent timestamps for the summary.",
                  file=sys.stderr)
    except (ValueError, json.JSONDecodeError) as e:
        sys.exit("could not parse input: %s" % e)

    if not entries:
        sys.exit("no transcript content found in input")

    text = to_transcript(entries, args.marker_interval)
    sys.stdout.write(text + "\n")

    if args.stats:
        spans = [ts for ts, _ in entries if ts is not None]
        print("chars=%d entries=%d span=%s" % (
            len(text), len(entries),
            "%s-%s" % (hms(min(spans)), hms(max(spans))) if spans else "unknown"),
            file=sys.stderr)


if __name__ == "__main__":
    main()
