#!/usr/bin/env python3
"""Find `movz wN, #imm` instructions in an ARM64 binary.

Usage:
    find_movz.py <binary> 0x170e
    find_movz.py <binary> 0x7fff --disas 6

`movz wN, #imm` is the encoding the compiler emits for small non-negative
constants; the burst-FPS parameter id 0x170e and the "no upper bound"
sentinel 0x7fff are both found this way.
"""

import argparse
import bisect
import sys
from pathlib import Path

from elf import ELF

MOVZ_W = 0x52800000


def scan(data, imm):
    imm &= 0xFFFF
    hits = []
    for rd in range(32):
        pat = (MOVZ_W | (imm << 5) | rd).to_bytes(4, "little")
        start = 0
        while True:
            j = data.find(pat, start)
            if j < 0:
                break
            hits.append((j, rd))
            start = j + 4
    return sorted(hits)


def make_labeller(symbols):
    addrs = sorted(symbols)

    def label(addr):
        i = bisect.bisect_right(addrs, addr) - 1
        if i < 0:
            return ""
        a = addrs[i]
        delta = addr - a
        return f"  <- {symbols[a]}" + (f"+0x{delta:x}" if delta else "")
    return label


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("imm", type=lambda v: int(v, 0))
    ap.add_argument("--disas", type=int, default=0)
    ap.add_argument("--base", type=lambda v: int(v, 0), default=0)
    args = ap.parse_args()

    path = Path(args.file)
    try:
        elf = ELF(path)
        sect = elf.text
        data = elf.data[sect.offset:sect.offset + sect.size]
        base, symbols = sect.addr, elf.symbols()
    except ValueError:
        data, base, symbols = path.read_bytes(), args.base, {}
    label = make_labeller(symbols) if symbols else (lambda _a: "")

    hits = scan(data, args.imm)
    print(f"movz w?, #{args.imm:#x}: {len(hits)} hits")
    for off, rd in hits:
        addr = base + off
        print(f"  0x{addr:x} (w{rd}){label(addr)}")

    if args.disas and hits:
        from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        for off, _rd in hits:
            lo = max(0, off - args.disas * 4)
            hi = min(len(data), off + (args.disas + 1) * 4)
            print(f"\n--- 0x{base + off:x} ---")
            for insn in md.disasm(data[lo:hi], base + lo):
                mark = ">>" if insn.address == base + off else "  "
                print(f"{mark} {insn.address:08x}:  {insn.mnemonic:<8} {insn.op_str}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
