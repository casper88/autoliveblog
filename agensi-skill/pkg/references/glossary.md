# Glossary: fixing homophones before they reach the summary

Machine speech recognition fails hardest on exactly the words a summary is
read for: people's names, company names, tickers, drug names, place names,
jargon. The failures are quiet — a plausible, wrongly-spelled word, with full
confidence, in a sentence that otherwise reads fine.

A reader who does not know the subject cannot catch these. A reader who does
loses trust in the whole summary over one of them.

## When to build one

- The captions came back as machine speech recognition (the provenance tool
  tells you), **or**
- the transcript came from speech-to-text, **and**
- the subject has proper nouns that carry meaning: finance, medicine, law,
  sport, tech, anything with named entities.

Creator-written captions normally need none of this.

## How to build one

1. **Ask the user first.** "This is a market commentary channel — are there
   company or ticker names that usually come out wrong?" People who follow a
   source know its vocabulary, and one line from them beats any amount of
   guessing.
2. **Read the recording's own metadata.** The title, the channel name and the
   description carry the correct spelling of most of what is discussed.
3. **Scan the transcript for near-misses.** Names that appear in two or three
   different spellings in one transcript are almost always one name, and the
   most frequent spelling is usually, but not always, the right one.
4. **Keep it under about 40 terms.** A longer list stops helping and starts
   pulling unrelated words toward it.

## How to use it

Write the terms out before you start summarizing, as the spellings to prefer:

> Known proper nouns — whenever the transcript has something that sounds close
> to one of these, use this spelling: Nvidia (NVDA), Jensen Huang, TSMC (2330),
> Hsinchu, CoWoS

Then, while writing:

- Use the glossary spelling in the summary, every time.
- Carry the ticker or identifier the first time a company appears, if you have
  it.
- **Do not change a number to fit a term.** A glossary fixes spellings, not
  figures. If a figure sounds wrong, it goes in "Worth a closer look" as stated,
  flagged as possibly misheard.
- If a term in the recording is close to a glossary entry but clearly a
  different thing, keep what the transcript says. The glossary is a preference,
  not a find-and-replace.

## Reuse

If the user summarizes the same source repeatedly, offer to keep the term list
in a file next to their summaries and read it back on the next run. One list per
channel or show, matched loosely on the source's name, is enough — a show's
vocabulary is stable and the list pays for itself from the second episode on.
