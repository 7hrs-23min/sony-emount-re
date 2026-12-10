#!/usr/bin/env python3
"""Map Sony parameter names to their numeric ids (and back).

Usage:
    param_ids.py appFw.so --name drive_mode
    param_ids.py appFw.so --name order_for_drive_mode_limit
    param_ids.py appFw.so --id 0x40f
    param_ids.py appFw.so --table 0x9c3080 --dump out.txt

`appFw.so` keeps a parameter table in `.rodata` starting at `0x9c3080`:

    +0x00  char *name
    +0x08  u32 *slot        (pointer to the name-pointer cell, linked)
    +0x10  u32  type        (0x403 etc.)
    +0x14  u32  flags

Entries are 24 bytes and **the entry index is the parameter id**. That is the missing
link for every "search for the id" question: ids like `0x170e` are not schema constants,
they are row numbers into this table, which is why the compiler emits them as bare
`mov w1, #imm` with no name nearby.

Verified by the drive-mode cluster: `setting_drive_mode_limit_cont_shooting_hi_plus` is
index `0x40f`, and the code that sets the whole family walks `0x404..0x41e` in id order.
"""

import argparse
import struct
import sys

from elf import ELF

DEFAULT_TABLE = 0x9C3080


def read_name(elf, ptr):
    if not (0x3000000 < ptr < 0x5000000):
        return ""
    raw = elf.read(ptr, 320)
    end = raw.find(b"\x00")
    if end <= 3:
        return ""
    text = raw[:end].decode("ascii", "replace")
    return text if all(32 <= ord(c) < 127 for c in text) else ""


def load_table(elf, base, limit=20000):
    rows = []
    for i in range(limit):
        addr = base + i * 24
        blob = elf.read(addr, 24)
        if len(blob) < 24:
            break
        name_ptr, slot, ptype, flags = struct.unpack("<QQII", blob)
        name = read_name(elf, name_ptr)
        if not name:
            break
        rows.append((i, name, slot, ptype, flags))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--table", type=lambda v: int(v, 0), default=DEFAULT_TABLE)
    ap.add_argument("--name", help="substring to search for")
    ap.add_argument("--id", type=lambda v: int(v, 0))
    ap.add_argument("--dump", help="write id<TAB>name for every entry")
    ap.add_argument("--limit", type=int, default=20000)
    args = ap.parse_args()

    elf = ELF(args.file)
    rows = load_table(elf, args.table, args.limit)
    print(f"{len(rows)} parameters (ids 0x0..0x{rows[-1][0]:x})", file=sys.stderr)

    if args.dump:
        with open(args.dump, "w") as fh:
            for i, name, _slot, _t, _f in rows:
                fh.write(f"0x{i:04x}\t{name}\n")
        print(f"wrote {args.dump}", file=sys.stderr)

    if args.id is not None:
        if 0 <= args.id < len(rows):
            i, name, slot, ptype, flags = rows[args.id]
            print(f"0x{i:04x} ({i})  {name}")
            print(f"  name_ptr slot 0x{slot:x}   type 0x{ptype:x}   flags 0x{flags:x}")
        else:
            print(f"id 0x{args.id:x} out of range", file=sys.stderr)
            return 1

    if args.name:
        needle = args.name.lower()
        hits = [r for r in rows if needle in r[1].lower()]
        print(f"{len(hits)} matches for {args.name!r}")
        for i, name, _slot, ptype, _flags in hits:
            print(f"  0x{i:04x}  {name[:100]}")

    if not args.name and args.id is None and not args.dump:
        for i, name, _slot, _t, _f in rows[:20]:
            print(f"  0x{i:04x}  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
