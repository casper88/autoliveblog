---
name: video-podcast-deep-summary
description: Summarizes a YouTube video, a livestream replay or a podcast episode from its URL and returns a timestamped outline that covers the whole recording. Captions first, speech-to-text only when there are none. Use when asked to summarize, take notes on, outline, or catch up on a video, a talk, an earnings call, an interview or a podcast episode.
summary: End-to-end summaries of long video and audio, with timestamps that cover the entire recording instead of just the opening.
version: 1.0.0
tags:
  - summarization
  - youtube
  - podcast
  - transcription
  - research
keywords:
  - summarize youtube video
  - podcast episode summary
  - video transcript summary
  - timestamped outline
  - catch up on a long video
  - earnings call notes
  - interview notes
  - rss episode summary
use_cases:
  - Summarize a 3-hour livestream replay with timestamps you can jump to
  - Turn the latest episode of a podcast RSS feed into notes
  - Pull the figures and names out of an earnings call or an interview
  - Decide whether a long talk is worth watching before watching it
---

# Video & Podcast Deep Summary

Turn one video or audio recording into a four-section Markdown summary whose
timestamps run from the first minute to the last.

The hard part of this job is not writing prose. It is that long recordings break
summarizers in four specific ways. Every rule below exists to stop one of them,
and they were found by running this pipeline over several hundred hours of
livestreams, podcasts and market commentary:

1. **Front-loading.** Given a 3-hour transcript, a model writes six detailed
   bullets about the first fifteen minutes and one vague bullet about
   "the remainder". Fixed by always stating the total length, demanding the
   outline reach the end, and requiring even coverage of every stretch.
2. **Timestamp drift.** `[35:00]` gets read back as thirty-five *seconds*, and
   mixed `[M:SS]` / `[H:MM:SS]` forms in one summary are unusable for jumping
   around. Fixed by zero-padded `[HH:MM:SS]`, always, with no exceptions.
3. **Invented content.** This is the dangerous one. When part of a recording
   fails to transcribe, a model will fill the hole with plausible content
   carried on *correct-looking* timestamps, and nothing in the output marks it
   as a guess. Fixed by never putting a placeholder in the material you
   summarize from, and by declaring gaps at the end instead.
4. **Homophones in machine captions.** Auto-captions mangle exactly the words
   that matter most — people's names, companies, tickers, drug names. Fixed with
   a per-source glossary that is fed in before the summary is written.

## When to use this

The user gives you a YouTube link, a podcast link, an RSS feed or a direct audio
URL and wants to know what is in it: a summary, notes, an outline, key points,
"what did they say about X", "catch me up on this".

Do **not** use this for a live stream that is still running. This skill reads a
finished recording from end to end, and Step 1 catches that before anything
costs money.

## Step 1 — Check the source before you spend anything

For a YouTube link, run this first. It is free, needs no key, and settles the
three questions that decide everything after it:

```
python scripts/youtube_status.py <url>
```

It prints the duration and the caption languages, and exits **3** when the
stream is still running or has not started yet. On exit 3, stop and tell the
user to come back once it has ended. Never call a paid tool on a running
stream: it has no end, so speech-to-text bills for a recording that does not
stop, and no summary of a moving target would be right anyway.

Two things in that output change what you do next.

**A caption language shown without `(machine)` is creator-written.** Prefer it
over a machine track in *any* language — including over a machine track in the
language the user asked you to answer in. Read the creator-written track and
summarize in the user's language, as `references/summary-contract.md` already
says. Machine tracks mangle exactly what a summary is read for: proper nouns
come out spelled three different ways, and decimal points go missing, so an
index that closed at 10,002 is transcribed as 102.

A creator-written track has one blind spot. It usually captions only what the
host themselves says, so audio played from a clip inside the recording can be
left out altogether — transcribing that clip is the one thing a machine track
does better. Where the markers jump, a minute or more with no text between
them, say in the summary that the stretch is uncaptioned, and leave it at
that. Do not describe what the clip contained.

**`captions none published` means the cheap path does not exist here.** The
script quotes what speech-to-text will cost for that duration. Quote it to the
user and let them decide before you spend it — a three-hour recording with no
captions is about $0.90, which is several hundred times the captions path.

Then pick the route:

| What the user gave you | Go to |
| --- | --- |
| A YouTube `watch`, `live`, `shorts` or `youtu.be` link | Step 2a |
| A podcast or blog RSS / Atom feed URL | Step 2b |
| A direct link to an `.mp3` / `.m4a` / `.wav` file | Step 2c |
| Any other video page | Step 2c, using the page's own media URL if you can find one |

If the user named a show rather than a link ("summarize the latest Lex Fridman"),
ask for the feed URL or the episode link. Do not guess at a URL.

## Step 2 — Get the words out

Read `references/agensi-tools.md` before your first tool call in this skill. It
holds the exact tool names, their inputs and their prices.

**Always quote the price to the user before you run a transcription tool**, and
say which path you are taking and why. Captions cost a fraction of a cent;
speech-to-text on a three-hour recording costs around a dollar. The user should
know which one they are about to pay for.

### 2a. YouTube — captions first

1. Call the captions tool. One call, about $0.0022, and it is the right answer
   for the large majority of videos.
2. If it returns a transcript, go to Step 3. **Do not transcribe audio you
   already have the captions for** — that is the single biggest waste of the
   user's balance this skill can commit.
3. If it returns nothing (captions disabled, or a brand-new upload), fall back
   to speech-to-text on the same URL, as in Step 2c — but only once Step 1 has
   given you a real duration. Without one you cannot price the call, and the
   usual reason a duration is missing is that the recording has not finished.

When the summary will turn on exact names or figures — an earnings call, a
medical talk, anything with tickers — it is worth spending $0.0041 on the
provenance variant of the captions tool, which tells you whether the words are
creator-written or machine speech recognition. Creator-written captions are
reliable. Machine captions need the glossary from
`references/glossary.md`, and for a short recording where accuracy matters more
than cost, re-transcribing with speech-to-text is a defensible choice. Say so
and let the user decide.

### 2b. Podcast feed

Run `scripts/fetch_podcast_feed.py` with the feed URL. It costs nothing, uses
only the Python standard library, and prints the latest episodes as JSON with
each one's title, publication date, duration and audio URL:

```
python fetch_podcast_feed.py https://example.com/feed.xml --limit 5
```

Confirm which episode the user means if it is not obviously the newest one, then
transcribe its audio URL as in Step 2c.

### 2c. Speech-to-text

Send the media URL straight to the speech-to-text tool — it fetches the media
itself, so there is nothing to download, convert or install locally. Pass the
expected duration when you know it, so the tool prices the job correctly.

Price it before you run it: duration in minutes × the per-minute rate in
`references/agensi-tools.md`. A failed run is free.

**Never send a URL whose length you do not know.** An unknown duration is not
a detail to work around: it is the signal that the recording is still running,
private or region-blocked. Settle it in Step 1 instead.

## Step 3 — Normalize

Pipe whatever you received through `scripts/normalize_transcript.py`. It accepts
WebVTT, SRT, the word-level JSON that speech-to-text returns, or plain text, and
emits one timestamped transcript in a single consistent shape:

```
python normalize_transcript.py --marker-interval 30 < raw.txt > transcript.txt
```

This matters for one non-obvious reason: YouTube's rolling auto-captions repeat
the previous line inside every cue, so a raw caption dump is roughly twice as
long as the actual speech, and the duplication pushes a model toward
front-loading. The script does a line-wise de-duplication that plain text
de-duplication does not catch.

The output carries a `[H:MM:SS]` marker roughly every 30 seconds. Those markers
are the only source of the timestamps in your summary. **Never invent a
timestamp that is not in the transcript**, and never interpolate one.

## Step 4 — Choose one pass or several

Count the characters in the normalized transcript.

- **Under ~60,000 characters** (roughly 90 minutes of speech): summarize in one
  pass. Go to Step 5.
- **Over that**: use the stretch-by-stretch procedure in
  `references/long-recording.md`. Do not skip it and do not simply summarize the
  first part of a long transcript — that is failure mode 1, and it is the
  failure users notice immediately.

`scripts/chunk_transcript.py` splits the transcript into labelled stretches on
marker boundaries for you.

## Step 5 — Write the summary

Follow `references/summary-contract.md` exactly. In short: four sections, each
under its own `##` heading, in the user's language, every outline entry opening
with a zero-padded `[HH:MM:SS]`.

Two rules worth repeating here because they are the ones most often broken:

- **Phrase the headings yourself, in the user's language.** The contract
  describes what belongs in each of the four sections; it deliberately gives no
  heading text to copy. A ready-made heading gets copied verbatim, which is how
  an English summary ends up with headings in another language.
- **Write only from the transcript.** If something is unclear in the recording,
  the summary says it is unclear. It never resolves the ambiguity by guessing.

## Step 6 — Hand it over

Print the summary in the chat. Offer to save it as a Markdown file named
`YYYYMMDD_<title>.md`, and write it only if the user wants it.

If the user asks follow-up questions about the recording, answer them from the
normalized transcript you already have. Do not pay to transcribe it again.

## When something fails

- **No captions and speech-to-text fails too** — report that plainly. Do not
  summarize from the title, the description or anything you already knew about
  the subject. A summary of a recording nobody could read is worse than no
  summary.
- **Part of a long recording failed** — follow the gap rules in
  `references/long-recording.md`: the missing stretches are named at the end of
  the summary and are absent from the outline.
- **The stream is still running** — say so and stop. There is no finished
  recording to read, the duration needed to price anything is unknown, and a
  summary of a stream that is still going would be wrong within the hour.
  Offer to do it once the stream has ended and the replay is up.
- **The recording is in a language the user did not ask for** — transcribe in
  the source language, summarize in the user's language, and keep proper nouns
  in their original script alongside a translation on first use.

## What this needs

- Python 3 for the four bundled scripts. Standard library only; nothing to
  install. `scripts/youtube_status.py` and `scripts/fetch_podcast_feed.py` make
  plain HTTPS requests; the other two only read what you pipe into them.
- The Agensi tools listed in `references/agensi-tools.md`, paid per use from the
  user's balance at the prices quoted there.
