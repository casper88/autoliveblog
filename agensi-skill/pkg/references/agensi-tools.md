# Agensi tools this skill uses

Prices are per use and are quoted to the user before anything runs. Failed runs
are free. Confirm the current price from the tool's own quote rather than this
table if they disagree — this table is a planning aid, and prices move.

## Captions (try these first)

| Tool | Cost | Use it for |
| --- | --- | --- |
| **Captions of a YouTube video** | ~$0.0022 / call | The default first call for any YouTube URL. Returns the full transcript, timed lines, and which caption languages exist. |
| **YouTube Video Transcript** | ~$0.0026 / call | Equivalent fallback if the first one returns nothing usable. Takes a URL or a bare video ID. |
| **YouTube Video Transcript (Provenance)** | ~$0.0041 / call | When names and figures have to be right. Also reports whether the words are creator-written captions or machine speech recognition. |

Creator-written captions need no glossary pass. Machine captions do — see
`glossary.md`.

## Speech-to-text (only when there are no captions)

| Tool | Cost | Notes |
| --- | --- | --- |
| **ElevenLabs Speech to Text** (Scribe) | ~$0.0048 / minute | The main fallback. Pass an HTTPS `audio_url` — it fetches the media itself, and video and YouTube URLs work, so there is nothing to download or convert. Returns word-level timestamps and speaker labels. Pass `expected_duration_minutes` when you know the length. |
| **Fish Audio Transcribe Audio** | ~$0.0078 / minute | Alternative with speaker markers and emotion cues. Caps at 60 minutes, so it is not an option for long recordings. |

Quote before running: minutes × rate. Round up and say it plainly —
"this is about 103 minutes, so transcription will cost roughly $0.50".

## Optional

| Tool | Cost | Use it for |
| --- | --- | --- |
| **Search podcast episodes and transcripts** (Exa) | ~$0.0091 / call | Finding an episode by something that was said in it, when the user cannot give you a link. |

## What costs nothing

The summarizing itself. The four bundled scripts, the normalization, the
splitting, the per-stretch passes and the merge all run in the session — there
is no API key to supply and no model to pay for beyond the agent the user is
already talking to.

**Also free, and worth running before you spend anything:** none of the tools
above will tell you whether a YouTube URL is a live stream still in progress,
how long the recording is, or whether its captions are creator-written or
machine-generated. An empty captions result looks identical for "still
streaming" and "captions disabled", and the two call for opposite next steps.
`scripts/youtube_status.py` answers all three from one unauthenticated request
to the watch page, so the paid provenance variant is only worth its $0.0041
when you need it for something other than YouTube.

So the entire paid surface of this skill is one captions call, or one
speech-to-text run when there are no captions.

## Budget guidance

- Always take the captions path when captions exist. It is two to three orders
  of magnitude cheaper.
- Before a speech-to-text run over roughly $1, say the figure and wait for a yes.
- Never transcribe the same recording twice in one session. Keep the normalized
  transcript and answer follow-up questions from it.
