#!/usr/bin/env python3
"""Disassemble ranges of an ARM64 (AArch64) binary with capstone.

Usage:
    disas_arm64.py FILE                            # whole .text (huge)
    disas_arm64.py FILE --start 0x7af60 --end 0x7b100
    disas_arm64.py FILE --around 0xee420 --context 24
    disas_arm64.py FILE --around 0xee420 --context 24 --resolve-strings

--around prints N instructions either side of the address and marks the
target line with '>>'. bl/b targets are annotated with the nearest
preceding symbol when the binary exports one (stripped Sony libraries still
carry a dynsym table).

Requires: capstone
"""

import argparse
import sys
from pathlib import Path

try:
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
except ImportError:
    print("Error: capstone not installed. Run: pip install capstone", file=sys.stderr)
    sys.exit(1)

from elf import ELF, plt_symbols


def nearest_symbol(symbols, sorted_addrs, addr):
    """Exact match, else the closest symbol at or below addr."""
    if addr in symbols:
        return symbols[addr], 0
    lo, hi = 0, len(sorted_addrs) - 1
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        if sorted_addrs[mid] <= addr:
            best = sorted_addrs[mid]
            lo = mid + 1
        else:
            hi = mid - 1
    if best is None:
        return None, None
    return symbols[best], addr - best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--start", help="start virtual address (hex)")
    ap.add_argument("--end", help="end virtual address (hex, exclusive)")
    ap.add_argument("--around", help="centre address (hex)")
    ap.add_argument("--context", type=int, default=16, help="instructions either side")
    ap.add_argument("--raw", action="store_true",
                    help="treat FILE as a raw blob mapped at --start")
    ap.add_argument("--resolve-strings", action="store_true",
                    help="decode adrp/add pairs that point into .rodata")
    args = ap.parse_args()

    if args.raw:
        data = Path(args.file).read_bytes()
        base = int(args.start or "0", 16)
        text = None
        symbols, sorted_syms = {}, []
    else:
        elf = ELF(args.file)
        text = elf.text
        if text is None:
            sys.exit("no executable section found")
        data = elf.data[text.offset:text.offset + text.size]
        base = text.addr
        symbols = elf.symbols()
        symbols.update(plt_symbols(elf))
        sorted_syms = sorted(symbols)

    start = end = None
    if args.around:
        centre = int(args.around, 16)
        lo = max(base, centre - args.context * 4)
        start = lo
        end = centre + (args.context + 1) * 4
    else:
        start = int(args.start, 16) if args.start else base
        end = int(args.end, 16) if args.end else base + len(data)

    start = max(start, base)
    end = min(end, base + len(data))
    slice_ = data[start - base:end - base]

    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = False

    # Resolve adrp/add string references: track last adrp per register.
    adrp_reg = {}
    str_cache = {}

    def note_string(asm, insn):
        mnem = asm.split()[0]
        if mnem == "adrp":
            parts = asm.replace(",", " ").split()
            adrp_reg[parts[1]] = int(parts[-1], 16) if parts[-1].startswith("0x") else 0
        elif mnem == "add" and len(adrp_reg) and not args.raw:
            parts = asm.replace(",", " ").split()
            dst, src = parts[1], parts[2]
            if src in adrp_reg and len(parts) > 3:
                try:
                    off = int(parts[3], 16) if parts[3].startswith("0x") else None
                except ValueError:
                    off = None
                if off is not None:
                    addr = adrp_reg[src] + off
                    if addr not in str_cache:
                        raw = elf.read(addr, 64)
                        s = raw.split(b"\x00")[0]
                        printable = s and all(32 <= b < 127 or b in (9, 10, 13) for b in s)
                        str_cache[addr] = s.decode("ascii", "replace") if printable and len(s) >= 3 else None
                    if str_cache[addr]:
                        return f'  ; "{str_cache[addr][:48]}"'
        return ""

    print(f"; base=0x{base:x}  range=0x{start:x}..0x{end:x}")
    for insn in md.disasm(slice_, start):
        mark = ">>" if args.around and insn.address == int(args.around, 16) else "  "
        extra = ""
        mnem = insn.mnemonic
        if mnem.startswith("b") and (insn.op_str.startswith("#0x") or insn.op_str.startswith("0x")):
            try:
                target = int(insn.op_str.lstrip("#"), 16)
            except ValueError:
                target = None
            if target is not None and sorted_syms:
                name, delta = nearest_symbol(symbols, sorted_syms, target)
                if name:
                    extra = f"  <{name}" + (f"+0x{delta:x}" if delta else "") + ">"
            else:
                extra = ""
        if args.resolve_strings:
            extra += note_string(insn.mnemonic + " " + insn.op_str, insn)
        print(f"{mark} {insn.address:08x}:  {insn.mnemonic:<8} {insn.op_str}{extra}")


if __name__ == "__main__":
    main()
