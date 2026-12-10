#!/usr/bin/env python3
"""Find adjacent pairs of `mov #a` / `mov #b` constants in an ARM64 binary.

Usage:
    find_mov_pair.py <binary> 15 30 200

Prints every (a, b) pair whose virtual addresses are within `range` bytes of
each other. Used to locate code that handles two neighbouring numeric
values, e.g. the 15fps/30fps dispatch that turned out to be video-only.
"""

import argparse
import bisect
import sys
from pathlib import Path

from elf import ELF

MOVZ_W = 0x52800000


def find_movz(data, imm):
    imm &= 0xFFFF
    hits = []
    for rd in range(32):
        pat = (MOVZ_W | (imm << 5) | rd).to_bytes(4, "little")
        start = 0
        while True:
            j = data.find(pat, start)
            if j < 0:
                break
            hits.append(j)
            start = j + 4
    return sorted(hits)


def labeller(symbols):
    addrs = sorted(symbols)

    def label(addr):
        i = bisect.bisect_right(addrs, addr) - 1
        if i < 0:
            return ""
        delta = addr - addrs[i]
        return symbols[addrs[i]] + (f"+0x{delta:x}" if delta else "")
    return label


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("a", type=lambda v: int(v, 0))
    ap.add_argument("b", type=lambda v: int(v, 0))
    ap.add_argument("range", nargs="?", type=int, default=200)
    args = ap.parse_args()

    path = Path(args.file)
    try:
        elf = ELF(path)
        sect = elf.text
        data = elf.data[sect.offset:sect.offset + sect.size]
        base, symbols = sect.addr, elf.symbols()
    except ValueError:
        data, base, symbols = path.read_bytes(), 0, {}
    label = labeller(symbols) if symbols else (lambda _a: "")

    a_hits = find_movz(data, args.a)
    b_hits = find_movz(data, args.b)
    print(f"mov #{args.a}: {len(a_hits)} hits")
    print(f"mov #{args.b}: {len(b_hits)} hits")

    pairs = [(x, y) for x in a_hits for y in b_hits
             if 0 < abs(x - y) <= args.range]
    print(f"pairs within {args.range} bytes: {len(pairs)}")
    for x, y in pairs:
        ax, ay = base + x, base + y
        print(f"  {args.a} @ 0x{ax:x} <-> {args.b} @ 0x{ay:x} "
              f"(delta {y - x:+d})\n      {label(ax)} | {label(ay)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
