#!/usr/bin/env python3
"""Find code that references a virtual address (string, table, function).

Usage:
    xref.py FILE --target 0x4db7840
    xref.py FILE --target-string DRIVE_MODE_LIMIT_CONTINUOUS_SHOOTING_HI_PLUS
    xref.py FILE --target-string PRM_lens_iris_drive --substring
    xref.py FILE --target 0x9c3080 --window 4 --max 20

How it works: ARM64 reaches any address with an `adrp` page load followed by
an `add`/`ldr` offset, so the pair encodes the target. Decoding only those two
encodings over the whole `.text` is far cheaper than disassembling 87 MB, and
only the windows around hits are disassembled with capstone.

On appFw.so (21.9 M instructions) a full scan takes about ten seconds; that is
the price of not needing numpy. Results are cached per file in
`/tmp/sony-xref-<size>-<mtime>.pkl`, so repeated queries are instant.

Requires: capstone (only for the context windows)
"""

import argparse
import array
import bisect
import os
import pickle
import sys
import time
from pathlib import Path

from elf import ELF

ADRP_MASK, ADRP_VAL = 0x9F000000, 0x90000000
ADD_MASK, ADD_VAL = 0xFF800000, 0x91000000
LDR_MASK, LDR_VAL = 0xFFC00000, 0xF9400000


def sext(value, bits):
    sign = 1 << (bits - 1)
    return (value & (sign - 1)) - (value & sign)


def decode_index(elf):
    """Return (adrp, use) lists: adrp = (pc,page,rd), use = (pc,rd,rn,imm,sh,kind)."""
    sect = elf.text
    raw = elf.data[sect.offset:sect.offset + sect.size]
    words = array.array("I")
    words.frombytes(raw)
    base = sect.addr

    adrp, use = [], []
    for i, w in enumerate(words):
        if (w & ADRP_MASK) == ADRP_VAL:
            rd = w & 0x1F
            imm = sext(((w >> 5) & 0x7FFFF) << 2 | ((w >> 29) & 0x3), 21)
            pc = i * 4 + base
            adrp.append((pc, (pc & ~0xFFF) + (imm << 12), rd))
        elif (w & ADD_MASK) == ADD_VAL:
            use.append((i * 4 + base, w & 0x1F, (w >> 5) & 0x1F,
                        (w >> 10) & 0xFFF, (w >> 22) & 0x1, "add"))
        elif (w & LDR_MASK) == LDR_VAL:
            use.append((i * 4 + base, w & 0x1F, (w >> 5) & 0x1F,
                        (w >> 10) & 0xFFF, (w >> 22) & 0x1, "ldr"))
    return adrp, use


def load_index(elf):
    st = os.stat(elf.path)
    key = f"/tmp/sony-xref-{os.path.basename(elf.path)}-{st.st_size}-{int(st.st_mtime)}.pkl"
    if os.path.exists(key):
        with open(key, "rb") as fh:
            return pickle.load(fh)
    t0 = time.time()
    idx = decode_index(elf)
    print(f"[indexed {len(idx[0]):,} adrp / {len(idx[1]):,} add-ldr in "
          f"{time.time() - t0:.1f}s]", file=sys.stderr)
    try:
        with open(key, "wb") as fh:
            pickle.dump(idx, fh, protocol=4)
    except OSError:
        pass
    return idx


def refs(adrp, use, target, gap, limit=4000):
    """Return [(use_pc, kind, adrp_pc)] for pairs resolving to `target`.

    Iterates the (much shorter) adrp list and bisects the use list, which is
    what makes this fast on an 87 MB .text: 358 K pages against 1.37 M uses.
    """
    use_pcs = [u[0] for u in use]
    out = []
    for apc, page, rd in adrp:
        lo = bisect.bisect_right(use_pcs, apc)
        hi = bisect.bisect_right(use_pcs, apc + gap * 4)
        for k in range(lo, hi):
            pc, _urd, urn, imm, sh, kind = use[k]
            if urn != rd:          # base register must be the adrp register
                continue
            if page + (imm << (12 * sh)) == target:
                out.append((pc, kind, apc))
                if len(out) >= limit:
                    break
        if len(out) >= limit:
            break
    return sorted(out)


def reloc_slots(elf, target):
    """Return slot addresses in .data.rel.ro whose relocation points at target.

    Sony's parameter tables are arrays of pointers filled by R_AARCH64_RELATIVE
    relocations, so a name string is referenced indirectly: the code loads a
    slot, and the dynamic linker filled that slot with the string address.
    Following the relocation is the only way to find the code.
    """
    rela = elf.sections.get(".rela.dyn")
    if not rela:
        return []
    import struct
    out = []
    for i in range(rela.size // 24):
        r_offset, r_info, r_addend = struct.unpack_from(
            "<QQq", elf.data, rela.offset + i * 24)
        if r_addend == target:
            out.append(r_offset)
    return out


def find_string(elf, needle):
    hits = []
    for name in (".rodata", ".data.rel.ro", ".data"):
        sect = elf.sections.get(name)
        if not sect:
            continue
        blob = elf.data[sect.offset:sect.offset + sect.size]
        start = 0
        while True:
            idx = blob.find(needle, start)
            if idx < 0:
                break
            begin = blob.rfind(b"\x00", 0, idx) + 1
            end = blob.find(b"\x00", idx)
            hits.append((sect.addr + begin,
                         blob[begin:end].decode("ascii", "replace")))
            start = idx + 1
            if len(hits) > 500:
                return hits
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--target", type=lambda v: int(v, 0))
    ap.add_argument("--target-string")
    ap.add_argument("--substring", action="store_true")
    ap.add_argument("--gap", type=int, default=8)
    ap.add_argument("--window", type=int, default=5)
    ap.add_argument("--max", type=int, default=30)
    ap.add_argument("--no-context", action="store_true")
    ap.add_argument("--slots", action="store_true",
                    help="resolve .rela.dyn slots pointing at the target, then "
                         "xref each slot")
    ap.add_argument("--page", action="store_true",
                    help="match adrp page loads of the address, no add needed")
    args = ap.parse_args()

    elf = ELF(args.file)
    if args.target is None:
        if not args.target_string:
            ap.error("need --target or --target-string")
        hits = find_string(elf, args.target_string.encode())
        if not args.substring:
            hits = [(a, s) for a, s in hits if s == args.target_string]
        if not hits:
            print(f"string not found: {args.target_string!r}")
            return 1
        for addr, text in hits[:6]:
            print(f"string 0x{addr:x}  {text!r}")
        args.target = hits[0][0]
        print(f"using first match 0x{args.target:x}\n")

    adrp, use = load_index(elf)
    if args.slots:
        slots = reloc_slots(elf, args.target)
        print(f"{len(slots)} relocation slot(s) point at 0x{args.target:x}")
        for sl in slots[:8]:
            print(f"  slot 0x{sl:x}")
        if not slots:
            return 0
        args.target = slots[0]
        print(f"now xrefing slot 0x{args.target:x}\n")
        hits = refs(adrp, use, args.target, args.gap)
        print(f"{len(hits)} xrefs to 0x{args.target:x}\n")
    elif args.page:
        hits = [(pc, "adrp", pc) for apc, page, rd in adrp
                if page == (args.target & ~0xFFF) for pc in [apc]]
    else:
        hits = refs(adrp, use, args.target, args.gap)
    print(f"{len(hits)} xrefs to 0x{args.target:x}\n")

    if args.no_context:
        for pc, kind, apc in hits[:args.max]:
            print(f"  0x{pc:x}  {kind} (adrp at 0x{apc:x})")
        return 0

    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    symbols = elf.symbols()
    sym_addrs = sorted(symbols)

    def label(addr):
        i = bisect.bisect_right(sym_addrs, addr) - 1
        if i < 0:
            return ""
        delta = addr - sym_addrs[i]
        return symbols[sym_addrs[i]] + (f"+0x{delta:x}" if delta else "")

    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    last_win = None
    for pc, kind, apc in hits[:args.max]:
        print(f"0x{pc:x}  {kind} -> 0x{args.target:x}   {label(pc)[:90]}")
        if last_win is not None and 0 <= pc - last_win < 6 * args.window * 4:
            print("   (same window)\n")
            continue
        last_win = pc
        start = pc - args.window * 4
        blob = elf.read(start, (2 * args.window + 2) * 4)
        for insn in md.disasm(blob, start):
            mark = ">>" if insn.address == pc else "  "
            print(f"   {mark}{insn.address:08x}  {insn.mnemonic:<8} {insn.op_str}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
