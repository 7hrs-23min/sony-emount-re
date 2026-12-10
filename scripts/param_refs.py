#!/usr/bin/env python3
"""Index which functions touch which parameters.

Usage:
    param_refs.py FILE --ids 0x40a-0x41e
    param_refs.py FILE --ids 0x40f,0x412 --verbose
    param_refs.py FILE --name drive_mode_limit

Sony's generated settings layer reaches a parameter through one of three shapes:

    mov  w1, #<id>            ; direct argument to a call
    ldr  x4, [x0]             ; vtable fetch
    blr  x4                   ; generic get/set by id
or
    mov  w1, #<id>
    bl   <param accessor>     ; PLT or local

Rather than guess which, this records the id from every `mov w1, #imm` (and `w0`/`w2`
forms) and reports the **containing function** by attributing the site to the nearest
preceding `bl` target — good enough to cluster code by parameter family.

Use it to answer "which functions deal with the drive-mode limit family" without walking
the disassembly by hand.
"""

import argparse
import array
import bisect
import sys

from elf import ELF
from param_ids import load_table

# how far after the id to look for the access
ACCESS_WINDOW = 8


def movz(ins):
    if (ins & 0xFFE00000) == 0x52800000:
        return (ins & 0x1F), ((ins >> 5) & 0xFFFF)
    return None


def bl_target(ins, pc):
    if (ins & 0xFC000000) == 0x94000000:
        imm = ins & 0x3FFFFFF
        if imm & 0x2000000:
            imm -= 0x4000000
        return pc + imm * 4
    return None


def build_function_map(words, base):
    """Sorted list of addresses that are branch targets — a stand-in for function starts."""
    targets = set()
    for i, ins in enumerate(words):
        t = bl_target(ins, i * 4 + base)
        if t is not None:
            targets.add(t)
    return sorted(targets)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--ids", help="0x40a-0x41e or comma list")
    ap.add_argument("--name", help="resolve ids from a parameter-name substring")
    ap.add_argument("--table", type=lambda v: int(v, 0), default=0x9C3080)
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--min", type=int, default=1, help="only show ids with >= N refs")
    args = ap.parse_args()

    elf = ELF(args.file)
    rows = load_table(elf, args.table)
    name_of = {i: n for i, n, _s, _t, _f in rows}

    want = set()
    if args.ids:
        for chunk in args.ids.split(","):
            if "-" in chunk:
                a, b = chunk.split("-")
                want.update(range(int(a, 0), int(b, 0) + 1))
            else:
                want.add(int(chunk, 0))
    if args.name:
        needle = args.name.lower()
        want.update(i for i, n in name_of.items() if needle in n.lower())
    if not want:
        ap.error("need --ids or --name")

    sect = elf.text
    words = array.array("I")
    words.frombytes(elf.data[sect.offset:sect.offset + sect.size])
    base = sect.addr
    funcs = build_function_map(words, base)

    # id -> set of containing function starts
    refs = {}
    for i, ins in enumerate(words):
        m = movz(ins)
        if not m or m[1] not in want:
            continue
        pc = i * 4 + base
        # require an access soon after: a bl, or ldr x4,[x0]/blr pattern
        ok = False
        for j in range(i + 1, min(i + ACCESS_WINDOW, len(words))):
            wj = words[j]
            if bl_target(wj, j * 4 + base) is not None or (wj & 0xFFFFFC1F) == 0xD63F0000:
                ok = True
                break
        if not ok:
            continue
        k = bisect.bisect_right(funcs, pc) - 1
        func = funcs[k] if k >= 0 else None
        refs.setdefault(m[1], set()).add(func)

    for pid in sorted(refs):
        if len(refs[pid]) < args.min:
            continue
        print(f"0x{pid:04x}  {len(refs[pid]):2d} funcs  {name_of.get(pid, '?')[:70]}")
        if args.verbose:
            for f in sorted(refs[pid]):
                print(f"      func 0x{f:x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
