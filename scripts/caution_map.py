#!/usr/bin/env python3
"""Annotate caution/restriction raises in an ARM64 function.

Usage:
    caution_map.py FILE --start 0x1dafb24 --end 0x1db02c0
    caution_map.py FILE --around 0x1db0290 --context 40
    caution_map.py FILE --list                 # just the id -> name table

`appFw.so` raises cautions through one helper,

    mov x0, <state>      ; context object
    mov w2, #0           ; flag
    mov w1, #<caution id>; id from the sequential table in .data.rel.ro
    bl  0x1dacff4        ; raise/clear

so a `mov w1,#imm` immediately followed by that call names the caution being
touched. The names live in a 16-byte-record table (`char *name; u32 id; u32
type`) whose ids are sequential, which is why searching for numeric constants
never finds them: the code has the number, the meaning is in the table.

This script prints every raise in a range with its resolved name and the last
few memory operations before it, which is enough to read the guard conditions.

Requires: capstone
"""

import argparse
import struct
import sys

from elf import ELF

RAISE_HELPER = 0x1dacff4


def find_tables(elf):
    """Locate sequential caution tables: {id: name}."""
    tables = {}
    sect = elf.sections.get(".data.rel.ro") or elf.sections.get(".data")
    if not sect:
        return tables
    blob = elf.data[sect.offset:sect.offset + sect.size]

    def name_at(p):
        if not (0x3000000 < p < 0x5000000):
            return ""
        raw = elf.read(p, 320)
        i = raw.find(b"\x00")
        return raw[:i].decode("ascii", "replace") if i > 3 else ""

    off = 0
    while off + 16 <= len(blob) - 16:
        p, cid, _ty = struct.unpack_from("<QII", blob, off)
        nm = name_at(p)
        if not (nm.startswith("CAUTION_ID_") or nm.startswith("EVENT_") or
                nm.startswith("PRM_") or nm.startswith("VAL_")):
            off += 8
            continue
        # walk a run of records with sequential ids
        run = {}
        j = off
        expect = None
        while j + 16 <= len(blob):
            q, qid, _ = struct.unpack_from("<QII", blob, j)
            qn = name_at(q)
            if not qn.startswith(("CAUTION_ID_", "EVENT_", "PRM_", "VAL_")):
                break
            if expect is not None and qid != expect:
                break
            run[qid] = qn
            expect = qid + 1
            j += 16
        if len(run) > 20:
            tables[sect.addr + off] = run
            off = j
        else:
            off += 8
    return tables


def annotate(elf, start, end, names, helper):
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    blob = elf.read(start, end - start)
    recent, pend = [], None
    for insn in md.disasm(blob, start):
        asm = f"{insn.mnemonic:<8} {insn.op_str}"
        note = ""
        if insn.mnemonic in ("ldr", "ldrb", "ldrh", "ldrsw") and "[" in insn.op_str:
            recent = (recent + [asm])[-4:]
        elif insn.mnemonic in ("cmp", "cbnz", "cbz", "tst") or insn.mnemonic.startswith("b."):
            recent = (recent + [asm])[-4:]
        elif insn.mnemonic == "mov" and insn.op_str.startswith("w1, #0x"):
            try:
                pend = int(insn.op_str.split("#")[1], 16)
            except ValueError:
                pend = None
        elif insn.mnemonic == "bl":
            tgt = insn.op_str.lstrip("#")
            if tgt.startswith("0x") and int(tgt, 16) == helper and pend is not None:
                note = "   ; " + names.get(pend, f"<0x{pend:x} not in table>")
            pend = None
        elif insn.mnemonic in ("ret",):
            pend = None
        print(f"{insn.address:08x}:  {asm}{note}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--start", type=lambda v: int(v, 0))
    ap.add_argument("--end", type=lambda v: int(v, 0))
    ap.add_argument("--around", type=lambda v: int(v, 0))
    ap.add_argument("--context", type=int, default=40)
    ap.add_argument("--helper", type=lambda v: int(v, 0), default=RAISE_HELPER)
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()

    elf = ELF(args.file)
    tables = find_tables(elf)
    if not tables:
        print("no caution tables found", file=sys.stderr)
        return 1
    names = {}
    for base, run in sorted(tables.items()):
        print(f"table @0x{base:x}: {len(run)} entries, ids "
              f"0x{min(run):x}..0x{max(run):x}", file=sys.stderr)
        names.update({k: v for k, v in run.items() if v.startswith("CAUTION_ID_")})

    if args.list:
        for cid in sorted(names):
            print(f"0x{cid:03x}  {names[cid]}")
        return 0

    if args.around is not None:
        start = args.around - args.context * 4
        end = args.around + args.context * 4
    else:
        if args.start is None or args.end is None:
            ap.error("need --start and --end, or --around")
        start, end = args.start, args.end
    return annotate(elf, start, end, names, args.helper)


if __name__ == "__main__":
    sys.exit(main())
