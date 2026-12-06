#!/usr/bin/env python3
"""Generate a synthetic 2-hour timestamped transcript to exercise the chunker.

    python make_long_transcript.py > long_transcript.txt
    python ../pkg/scripts/chunk_transcript.py --list < long_transcript.txt
"""
import random
import sys

random.seed(7)
WORDS = ("market guidance revenue margin shipment inventory backlog demand "
         "capacity node yield").split()

out = []
for i in range(240):                      # a marker every 30 s, 2 hours total
    s = i * 30
    out.append("[%02d:%02d:%02d]" % (s // 3600, s % 3600 // 60, s % 60))
    out.append(" ".join(random.choice(WORDS) for _ in range(70)))
sys.stdout.write("\n".join(out) + "\n")
