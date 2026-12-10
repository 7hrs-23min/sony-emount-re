#!/usr/bin/env python3
"""Profile the entropy of a binary in fixed-size windows.

Usage:
    profile_entropy.py <file> [--window 0x10000]

High entropy means compressed or encrypted data; a window of 0xFF indicates
padding. Used to distinguish cramfs from payloads in the FDAT image.
"""

import argparse
import collections
import math
import sys
from pathlib import Path


def entropy(chunk):
    if not chunk:
        return 0.0
    counts = collections.Counter(chunk)
    n = len(chunk)
    return -sum((v / n) * math.log2(v / n) for v in counts.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--window", type=lambda v: int(v, 0), default=0x10000)
    args = ap.parse_args()

    data = Path(args.file).read_bytes()
    print(f"size: {len(data):,} bytes ({len(data):#x})")
    print(f"{'offset':>10} {'ent':>5} {'00%':>5} {'FF%':>5}  note")
    for off in range(0, len(data), args.window):
        chunk = data[off:off + args.window]
        if len(chunk) < args.window:
            break
        p00 = chunk.count(0) / len(chunk) * 100
        pff = chunk.count(0xFF) / len(chunk) * 100
        note = "PAD" if pff > 95 else ("ZERO" if p00 > 95 else "")
        print(f"0x{off:08x} {entropy(chunk):5.2f} {p00:5.1f} {pff:5.1f}  {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
