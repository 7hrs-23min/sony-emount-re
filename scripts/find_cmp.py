#!/usr/bin/env python3
"""Find `cmp wN, #imm` instructions, optionally with disassembly context.

Usage:
    find_cmp.py <binary> 15
    find_cmp.py <binary> 15 --disas 12

For an ELF file only the executable section is scanned and addresses are
reported as virtual addresses (matching objdump). For a raw blob, offsets
are file offsets. `cmp wN, #imm` is `subs wzr, wN, #imm`.

Requires capstone only when --disas is used.
"""

import argparse
import bisect
import sys
from pathlib import Path

from elf import ELF

CMP_W_BASE = 0x71000000  # SUBS (immediate), 32-bit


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


def scan(data, imm):
    imm &= 0xFFF
    hits = []
    for rn in range(32):
        pat = (CMP_W_BASE | (imm << 10) | (rn << 5) | 0x1F).to_bytes(4, "little")
        start = 0
        while True:
            j = data.find(pat, start)
            if j < 0:
                break
            hits.append((j, rn))
            start = j + 4
    return sorted(hits)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("imm", type=lambda v: int(v, 0), help="immediate (15, 0xf)")
    ap.add_argument("--disas", type=int, default=0, metavar="N",
                    help="show N instructions either side of each hit")
    ap.add_argument("--base", type=lambda v: int(v, 0), default=0,
                    help="load address for raw blobs")
    args = ap.parse_args()

    path = Path(args.file)
    try:
        elf = ELF(path)
        sect = elf.text
        data = elf.data[sect.offset:sect.offset + sect.size]
        base = sect.addr
        symbols = elf.symbols()
        label = make_labeller(symbols)
    except ValueError:
        data = path.read_bytes()
        base = args.base
        symbols = {}
        label = lambda _a: ""  # noqa: E731

    hits = scan(data, args.imm)
    print(f"cmp w?, #{args.imm:#x} ({args.imm}): {len(hits)} hits")
    for off, rn in hits:
        addr = base + off
        where = ""
        if symbols:
            where = label(addr)
        print(f"  0x{addr:x} (w{rn}){where}")

    if args.disas:
        from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
        md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        for off, rn in hits:
            lo = max(0, off - args.disas * 4)
            hi = min(len(data), off + (args.disas + 1) * 4)
            print(f"\n--- 0x{base + off:x} ---")
            for insn in md.disasm(data[lo:hi], base + lo):
                mark = ">>" if insn.address == base + off else "  "
                print(f"{mark} {insn.address:08x}:  {insn.mnemonic:<8} {insn.op_str}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
