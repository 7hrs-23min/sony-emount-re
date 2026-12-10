#!/usr/bin/env python3
"""Minimal ELF64 reader used by the analysis scripts in this directory.

Deliberately dependency-free (stdlib only). Handles little-endian ELF64
shared objects and executables, which is what Sony ships in BODYDATA.DAT.

Sections are exposed by name; when a binary is fully stripped and only the
dynamic symbol table survives, `symbols()` still returns the exported names.
"""

import struct
from dataclasses import dataclass


SHT_SYMTAB = 2
SHT_DYNSYM = 11
SHF_EXECINSTR = 0x4


@dataclass
class Section:
    name: str
    addr: int
    offset: int
    size: int
    flags: int

    @property
    def end(self):
        return self.addr + self.size

    def contains(self, addr):
        return self.addr <= addr < self.end


class ELF:
    def __init__(self, path):
        self.path = str(path)
        with open(path, "rb") as fh:
            self.data = fh.read()
        d = self.data
        if d[:4] != b"\x7fELF":
            raise ValueError(f"{path}: not an ELF file")
        if d[4] != 2:
            raise ValueError(f"{path}: only ELF64 is supported")
        if d[5] != 1:
            raise ValueError(f"{path}: only little-endian is supported")

        (self.e_type, self.e_machine, _ver, self.e_entry, self.e_phoff,
         self.e_shoff, _flags, _ehsize, self.e_phentsize, self.e_phnum,
         self.e_shentsize, self.e_shnum, self.e_shstrndx) = struct.unpack_from(
            "<HHIQQQIHHHHHH", d, 16)

        self.sections = {}
        shstr = self._section_header(self.e_shstrndx)
        strtab_off = shstr[4]
        for i in range(self.e_shnum):
            name_off, typ, flags, addr, offset, size, link, _info, _align, entsize = \
                self._section_header(i)
            name = self._cstr(strtab_off + name_off)
            sect = Section(name, addr, offset, size, flags)
            sect.type = typ
            sect.link = link
            sect.entsize = entsize
            self.sections[name] = sect

    # ---- low level -------------------------------------------------
    def _cstr(self, off):
        end = self.data.find(b"\x00", off)
        return self.data[off:end].decode("utf-8", "replace")

    def _section_header(self, idx):
        off = self.e_shoff + idx * self.e_shentsize
        return struct.unpack_from("<IIQQQQIIQQ", self.data, off)

    # ---- public ----------------------------------------------------
    @property
    def text(self):
        for name in (".text",):
            if name in self.sections:
                return self.sections[name]
        best = None
        for sect in self.sections.values():
            if sect.flags & SHF_EXECINSTR and (best is None or sect.size > best.size):
                best = sect
        return best

    def section_for(self, addr):
        for sect in self.sections.values():
            if sect.contains(addr):
                return sect
        return None

    def read(self, addr, size):
        sect = self.section_for(addr)
        if sect is None:
            return b""
        start = sect.offset + (addr - sect.addr)
        return self.data[start:start + size]

    def vaddr_to_offset(self, addr):
        sect = self.section_for(addr)
        if sect is None:
            return None
        return sect.offset + (addr - sect.addr)

    def symbols(self):
        """Exported (dynsym) and, if present, static symbols as {addr: name}."""
        out = {}
        for i in range(self.e_shnum):
            _n, typ, _fl, _addr, offset, size, link, _info, _al, entsize = \
                self._section_header(i)
            if typ not in (SHT_SYMTAB, SHT_DYNSYM) or not entsize:
                continue
            strings = self._section_header(link)[4]
            for j in range(1, size // entsize):
                st_name, _info, _other, _shndx, st_value, _sz = struct.unpack_from(
                    "<IBBHQQ", self.data, offset + j * entsize)
                if st_value and st_name:
                    out.setdefault(st_value, self._cstr(strings + st_name))
        return out

    def imports(self):
        """Undefined dynsym entries (PLT targets), as a set of names."""
        out = set()
        for i in range(self.e_shnum):
            _n, typ, _fl, _addr, offset, size, link, _info, _al, entsize = \
                self._section_header(i)
            if typ != SHT_DYNSYM or not entsize:
                continue
            strings = self._section_header(link)[4]
            for j in range(1, size // entsize):
                st_name, _info, _other, shndx, _value, _sz = struct.unpack_from(
                    "<IBBHQQ", self.data, offset + j * entsize)
                if shndx == 0 and st_name:
                    out.add(self._cstr(strings + st_name))
        return out


def plt_symbols(elf):
    """Map AArch64 PLT stub addresses to imported symbol names.

    Each .plt stub is a 16-byte sequence: adrp/ldr/add/br that loads a GOT
    slot. .rela.plt tells us which symbol occupies that slot.
    """
    rela = elf.sections.get(".rela.plt")
    plt = elf.sections.get(".plt")
    if not rela or not plt:
        return {}
    import struct

    dynsym = None
    strings = None
    for i in range(elf.e_shnum):
        _n, typ, _f, _a, off, size, link, _i, _al, ent = elf._section_header(i)
        if typ == SHT_DYNSYM:
            dynsym = (off, size, ent)
            strings = elf._section_header(link)[4]
            break
    if not dynsym:
        return {}

    got_to_name = {}
    count = rela.size // 24
    for i in range(count):
        r_offset, r_info, _addend = struct.unpack_from("<QQq", elf.data, rela.offset + i * 24)
        sym_idx = r_info >> 32
        if not sym_idx:
            continue
        off, _size, ent = dynsym
        st_name = struct.unpack_from("<I", elf.data, off + sym_idx * ent)[0]
        got_to_name[r_offset] = elf._cstr(strings + st_name)

    try:
        from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    except ImportError:
        return {}
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    out = {}
    blob = elf.data[plt.offset:plt.offset + plt.size]
    for base in range(0, len(blob), 16):
        chunk = blob[base:base + 16]
        page = None
        slot = None
        for insn in md.disasm(chunk, plt.addr + base):
            if insn.mnemonic == "adrp" and page is None:
                op = insn.op_str.replace(",", " ").split()
                try:
                    page = int(op[-1].lstrip("#"), 16)
                except (ValueError, IndexError):
                    page = None
            elif insn.mnemonic == "ldr" and page is not None and slot is None:
                # ldr xN, [xM, #imm]
                try:
                    imm = insn.op_str.split("#")[1].rstrip("]")
                    slot = page + int(imm, 0)
                except (IndexError, ValueError):
                    pass
        if slot is not None and slot in got_to_name:
            out[plt.addr + base] = got_to_name[slot]
    return out
