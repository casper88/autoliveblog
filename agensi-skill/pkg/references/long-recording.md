# Long recordings: stretch by stretch

Use this whenever the normalized transcript is over about 60,000 characters, or
the recording is over about 90 minutes. It is a map-reduce: summarize each
stretch on its own, then merge the parts into one summary.

Summarizing a long transcript in one pass is what produces front-loaded
summaries. Splitting it is what fixes them, because every stretch gets its own
turn at your full attention.

## 1. Split

```
python chunk_transcript.py --max-chars 30000 < transcript.txt
```

The script cuts only on `[H:MM:SS]` marker boundaries, so no sentence is torn in
half, and it labels each stretch with the span it covers:

```
=== STRETCH 3 of 7 — 01:00:00 ~ 01:30:00 ===
```

Thirty minutes of speech per stretch works well. Smaller stretches cost more
passes without improving coverage.

## 2. Map — one pass per stretch

For each stretch, write 4 to 8 bullets of **concrete** key points: names,
figures, conclusions. Not "discusses the market" — what they said about it.

Each bullet opens with a zero-padded `[HH:MM:SS]` timestamp **of the whole
recording**, not an offset inside the stretch. The stretch labels carry the
absolute times, so take them from there.

Keep the bullets for every stretch. You will merge them, not re-read the
transcript.

## 3. Reduce — merge into one summary

Write the final summary from the collected bullets, following
`summary-contract.md`, under these additional rules:

- The outline needs **at least two entries per stretch**, in chronological
  order, covering every stretch.
- The last entry has to reach the end of the final stretch.
- Draw key points evenly from every stretch. Resist writing up the first
  stretch in detail and compressing the rest.
- **Write only from the bullets.** At this point the transcript is out of
  scope; if the bullets do not mention it, it does not go in the summary.

## 4. Gaps — the rule that matters most

If a stretch failed to transcribe or failed to summarize, then:

- It is **absent from the outline**. No placeholder, no "[01:30:00] (content
  unavailable)", nothing.
- You **never guess** what was said in it, not even from the stretches on either
  side of it.
- At the very end of the summary, after the four sections, add one short note
  naming the stretches that could not be processed, by their time spans.

The reason is specific and it has happened: leaving a placeholder inside the
material you merge from, while also instructing yourself to "cover every
stretch", reliably produces invented content carried on correct-looking
timestamps. A reader has no way to tell those entries from the real ones. An
honest gap at the end costs the user nothing; a fabricated outline entry costs
them their trust in the whole summary.

## A worked shape

For a 3-hour podcast, captions available:

| Step | Cost | Output |
| --- | --- | --- |
| Fetch captions | ~$0.0022 | raw VTT |
| Normalize | free | ~95,000-char transcript |
| Split | free | 4 stretches of ~30 min |
| Map | free (your own passes) | ~24 bullets |
| Reduce | free | the four-section summary |

Total paid: about a fifth of a cent. The same recording with no captions, via
speech-to-text, runs about $0.86. That is the whole reason Step 2a tries
captions first.
