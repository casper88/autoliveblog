#!/usr/bin/env python3
"""Check a YouTube URL before spending anything on it.

Reports three things, for free, from one plain HTTPS GET of the watch page:

  1. Has the recording finished? A live stream has no end, so the flow in
     SKILL.md cannot summarize it, and a paid speech-to-text call on one bills
     for a recording that never stops.
  2. How long is it? Needed to price speech-to-text and to check the finished
     summary covers the whole thing.
  3. Which caption languages exist, and are they machine-generated? Knowing
     there are none saves a captions call; knowing they are machine-generated
     is what the glossary in references/glossary.md is for.

Python standard library only. No API key.

Exit codes:
  0  finished recording, go ahead
  3  still live, or scheduled and not started -- stop, do not pay for it
  1  could not tell (page layout changed, network failure, video unavailable)

Usage:
  python youtube_status.py https://www.youtube.com/watch?v=VIDEOID
  python youtube_status.py VIDEOID --json
"""

import argparse
import json
import re
import sys
import urllib.error
import urllib.request

# Titles and channel names are routinely non-ASCII, and a Windows console
# defaults to a codepage that cannot encode them: without this, the script
# dies on a Japanese title instead of printing it.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

TIMEOUT = 30
MAX_BYTES = 4 * 1024 * 1024  # the watch page is ~1.5 MB; cap a runaway response
UA = "Mozilla/5.0 (compatible; transcript-reader/1.0)"
ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def video_id(arg):
    """Accept a watch/live/shorts/youtu.be URL, or a bare 11-character id."""
    arg = arg.strip()
    if ID.match(arg):
        return arg
    for pat in (r"[?&]v=([A-Za-z0-9_-]{11})",
                r"youtu\.be/([A-Za-z0-9_-]{11})",
                r"/live/([A-Za-z0-9_-]{11})",
                r"/shorts/([A-Za-z0-9_-]{11})",
                r"/embed/([A-Za-z0-9_-]{11})"):
        m = re.search(pat, arg)
        if m:
            return m.group(1)
    return None


def hms(seconds):
    """Zero-padded HH:MM:SS, matching the timestamps the summary uses."""
    s = max(0, int(seconds))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return "%02d:%02d:%02d" % (h, m, sec)


def fetch(vid):
    req = urllib.request.Request(
        "https://www.youtube.com/watch?v=" + vid,
        headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read(MAX_BYTES).decode("utf-8", "replace")


def _flag(html, key):
    m = re.search(r'"%s":(true|false)' % key, html)
    return None if m is None else (m.group(1) == "true")


def _jstr(html, key):
    """First JSON string value for `key`, unescaped."""
    m = re.search(r'"%s":"((?:[^"\\]|\\.)*)"' % key, html)
    if not m:
        return None
    try:
        return json.loads('"' + m.group(1) + '"')
    except ValueError:
        return m.group(1)


def caption_tracks(html):
    """Caption languages, and whether each is machine speech recognition."""
    i = html.find('"captionTracks":[')
    if i < 0:
        return []
    j = html.find("]", i)
    if j < 0:
        return []
    blob = html[i:j + 1]
    tracks = []
    for chunk in blob.split('"baseUrl"')[1:]:
        lang = re.search(r'"languageCode":"([\w-]+)"', chunk)
        if not lang:
            continue
        tracks.append({
            "language": lang.group(1),
            # "asr" is YouTube's own marker for machine speech recognition.
            "machine_generated": '"kind":"asr"' in chunk,
        })
    seen, out = set(), []
    for t in tracks:
        if t["language"] not in seen:
            seen.add(t["language"])
            out.append(t)
    return out


def inspect(vid):
    html = fetch(vid)

    length = None
    m = re.search(r'"lengthSeconds":"(\d+)"', html)
    if m:
        length = int(m.group(1))

    is_live = _flag(html, "isLive")
    upcoming = _flag(html, "isUpcoming")

    # A finished livestream replay is perfectly good input, and YouTube leaves
    # "isLiveContent":true on it forever -- so that field must NOT be the gate.
    # Only "isLive", and a zero length, mean it is running right now.
    live_now = bool(is_live) or length == 0

    return {
        "video_id": vid,
        "title": _jstr(html, "title"),
        "channel": _jstr(html, "ownerChannelName") or _jstr(html, "author"),
        "live_now": live_now,
        "scheduled_not_started": bool(upcoming),
        "was_live": bool(_flag(html, "isLiveContent")),
        "duration_seconds": None if not length else length,
        "duration_hms": None if not length else hms(length),
        "caption_tracks": caption_tracks(html),
        "page_bytes": len(html),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("url", help="YouTube URL or 11-character video id")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    vid = video_id(args.url)
    if not vid:
        sys.stderr.write("Not a YouTube URL or video id: %s\n" % args.url)
        return 1

    try:
        info = inspect(vid)
    except urllib.error.HTTPError as e:
        sys.stderr.write("HTTP %s fetching the watch page.\n" % e.code)
        return 1
    except Exception as e:
        sys.stderr.write("Could not read the watch page: %s\n" % type(e).__name__)
        return 1

    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        print("video     %s" % info["video_id"])
        print("title     %s" % (info["title"] or "(unknown)"))
        print("channel   %s" % (info["channel"] or "(unknown)"))
        print("duration  %s" % (info["duration_hms"] or "unknown"))
        tracks = info["caption_tracks"]
        if tracks:
            print("captions  %s" % ", ".join(
                "%s%s" % (t["language"], " (machine)" if t["machine_generated"] else "")
                for t in tracks))
        else:
            print("captions  none published")

    if info["scheduled_not_started"]:
        sys.stderr.write(
            "\nThis stream is scheduled and has not started. There is nothing to "
            "summarize yet. Do not call a paid tool on it.\n")
        return 3
    if info["live_now"]:
        sys.stderr.write(
            "\nThis stream is still running, so it has no end and no duration. "
            "Summarizing it is out of scope for this skill, and a paid "
            "speech-to-text call would bill for a recording that does not stop. "
            "Tell the user to come back once the stream has ended, when the "
            "replay works normally.\n")
        return 3
    if not info["duration_seconds"]:
        sys.stderr.write(
            "\nNo duration found, so this may be unavailable, private or "
            "region-blocked. Do not price speech-to-text without a duration.\n")
        return 1
    if not tracks:
        sys.stderr.write(
            "\nNo captions published, so the cheap path is not available here. "
            "Speech-to-text on %s costs about $%.2f at $0.0048/minute -- quote "
            "that to the user before you spend it.\n"
            % (info["duration_hms"], info["duration_seconds"] / 60.0 * 0.0048))
    return 0


if __name__ == "__main__":
    sys.exit(main())
