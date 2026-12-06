#!/usr/bin/env python3
"""List the latest episodes of a podcast RSS or Atom feed as JSON.

    python fetch_podcast_feed.py https://example.com/feed.xml --limit 5

Prints one JSON object per run: the feed title and a list of episodes, each with
its title, publication date, duration when the feed states one, and the audio
URL to hand to a speech-to-text tool.

Standard library only. Fetches exactly the one URL it is given, over http or
https, with a size cap and a timeout.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

MAX_BYTES = 16 * 1024 * 1024
TIMEOUT = 30
UA = "podcast-feed-reader/1.0"

NS = {
    "itunes": "http://www.itunes.com/dtds/podcast-1.0.dtd",
    "atom": "http://www.w3.org/2005/Atom",
    "media": "http://search.yahoo.com/mrss/",
}
AUDIO_HINTS = ("audio", "mpeg", "mp3", "m4a", "mp4", "aac", "ogg", "opus",
               "wav", "flac")

# Titles and transcripts are routinely non-ASCII, and a Windows console
# defaults to a codepage that cannot encode them: without this, the script
# dies on a Japanese episode title instead of printing it.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

def fetch(url):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        sys.exit("only http and https URLs are supported: %s" % url[:120])
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept": "application/rss+xml,"
                                               "application/xml,text/xml,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            declared = int(r.headers.get("Content-Length") or 0)
            if declared > MAX_BYTES:
                sys.exit("feed is larger than %d MB" % (MAX_BYTES // 1048576))
            # Content-Length is often absent; read one byte past the cap so an
            # endless response is caught rather than filling memory.
            data = r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        sys.exit("feed returned HTTP %s" % e.code)
    except (urllib.error.URLError, OSError) as e:
        sys.exit("could not fetch feed: %s" % e)
    if len(data) > MAX_BYTES:
        sys.exit("feed is larger than %d MB" % (MAX_BYTES // 1048576))
    return data


def text_of(node, *paths):
    for path in paths:
        found = node.find(path, NS)
        if found is not None and (found.text or "").strip():
            return found.text.strip()
    return None


def audio_from_rss(item):
    for enc in item.findall("enclosure"):
        url = enc.get("url")
        if not url:
            continue
        kind = (enc.get("type") or "").lower()
        if not kind or any(h in kind for h in AUDIO_HINTS):
            return url, enc.get("type"), enc.get("length")
    for content in item.findall("media:content", NS):
        url = content.get("url")
        if url and any(h in (content.get("type") or url).lower()
                       for h in AUDIO_HINTS):
            return url, content.get("type"), content.get("fileSize")
    return None, None, None


def audio_from_atom(entry):
    for link in entry.findall("atom:link", NS) + entry.findall("link"):
        if link.get("rel") == "enclosure" and link.get("href"):
            return link.get("href"), link.get("type"), link.get("length")
    return None, None, None


def parse(data):
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        sys.exit("feed is not valid XML: %s" % e)

    channel = root.find("channel")
    if channel is not None:                       # RSS 2.0
        feed_title = text_of(channel, "title") or ""
        items = channel.findall("item")
        get_audio, date_paths = audio_from_rss, ("pubDate",)
    else:                                         # Atom
        feed_title = text_of(root, "atom:title", "title") or ""
        items = root.findall("atom:entry", NS) or root.findall("entry")
        get_audio = audio_from_atom
        date_paths = ("atom:published", "atom:updated", "published", "updated")

    episodes = []
    for item in items:
        url, mime, length = get_audio(item)
        episodes.append({
            "title": text_of(item, "title", "atom:title") or "(untitled)",
            "published": text_of(item, *date_paths),
            "duration": text_of(item, "itunes:duration"),
            "audio_url": url,
            "mime": mime,
            "bytes": int(length) if (length or "").isdigit() else None,
            "page": text_of(item, "link", "guid"),
        })
    return feed_title, episodes


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url", help="RSS or Atom feed URL")
    ap.add_argument("--limit", type=int, default=5,
                    help="how many of the newest episodes to list (default 5)")
    args = ap.parse_args()

    feed_title, episodes = parse(fetch(args.url))
    playable = [e for e in episodes if e["audio_url"]]
    result = {
        "feed": feed_title,
        "episodes_in_feed": len(episodes),
        "episodes": playable[:max(1, args.limit)],
    }
    if not playable:
        result["note"] = ("no episode in this feed carries an audio enclosure; "
                          "it may be a text-only feed")
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
