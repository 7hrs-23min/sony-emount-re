#!/usr/bin/env python3
"""Parse a Sony UFU container (the outer layer of every lens/body .dat file).

Usage:
    parse_lfu_container.py <payload.dat>

Layout, derived from SEL200600GV4D and BODYDATA.DAT v4.00:

    [ magic "\x89UFU\r\n\x1a\n" (8) ][ version (4, BE) ]
    [ "DATV" data_version (4, BE) payload_type (4, BE) ]
    [ "PROV" provider (4, BE) content_size (4, BE) ]
    [ "UDID" count (4, BE) { pid u16, vid u16, mode u32 } * count ]
    [ size (4, BE) "FDAT" payload (size bytes) ]      <- AES-128-ECB
    [ size (4, BE) "DEND" checksum (4, BE) ]

`size` in the FDAT block counts the ciphertext bytes that follow the magic,
so the block spans 8 + size bytes.
"""

import struct
import sys
import zlib
from pathlib import Path

MAGIC = b"\x89UFU\r\n\x1a\n"


def parse(data, verbose=True):
    if data[:8] != MAGIC:
        raise ValueError("not a UFU container")
    out = {"version": struct.unpack_from(">I", data, 8)[0], "blocks": []}
    if verbose:
        print(f"magic    {MAGIC.hex()}")
        print(f"version  {out['version']:#010x}")
        print()

    off = 0x0C
    while off + 8 <= len(data):
        tag = data[off:off + 4]
        nxt = data[off + 4:off + 8]

        # FDAT and DEND are preceded by a big-endian size field.
        if nxt == b"FDAT":
            size = struct.unpack_from(">I", data, off)[0]
            payload = data[off + 8:off + 8 + size]
            out["blocks"].append({"type": "FDAT", "offset": off,
                                  "size": size, "payload": payload})
            if verbose:
                print(f"@0x{off:06x}  FDAT   size={size:#x} ({size:,})  "
                      f"ciphertext starts 0x{off + 8:06x}")
            off += 8 + size
            continue

        if nxt == b"DEND":
            checksum = struct.unpack_from(">I", data, off + 8)[0]
            calc = zlib.crc32(data[:off]) & 0xFFFFFFFF
            out["blocks"].append({"type": "DEND", "offset": off,
                                  "checksum": checksum})
            if verbose:
                print(f"@0x{off:06x}  DEND   stored={checksum:#010x}  "
                      f"crc32(before DEND)={calc:#010x}  "
                      f"{'OK' if calc == checksum else 'MISMATCH'}")
            off += 12
            continue

        try:
            name = tag.decode("ascii")
        except UnicodeDecodeError:
            out["trailing"] = off
            if verbose:
                print(f"@0x{off:06x}  stop: non-ASCII {tag.hex()}")
            break

        if name in ("DATV", "PROV"):
            f1, f2 = struct.unpack_from(">II", data, off + 4)
            out["blocks"].append({"type": name, "offset": off, "f1": f1, "f2": f2})
            if verbose:
                labels = ("data_version", "payload_type") if name == "DATV" \
                    else ("provider", "content_size")
                print(f"@0x{off:06x}  {name}   {labels[0]}={f1:#010x} "
                      f"{labels[1]}={f2:#010x}")
            off += 12

        elif name == "UDID":
            count = struct.unpack_from(">I", data, off + 4)[0]
            ids = []
            for i in range(count):
                eoff = off + 8 + i * 8
                pid, vid = struct.unpack_from(">HH", data, eoff)
                mode = struct.unpack_from("<I", data, eoff + 4)[0]
                ids.append((vid, pid, mode))
            out["blocks"].append({"type": "UDID", "offset": off, "ids": ids})
            if verbose:
                print(f"@0x{off:06x}  UDID   {count} entries")
                for vid, pid, mode in ids:
                    print(f"           VID={vid:#06x} PID={pid:#06x} mode={mode}")
            off += 8 + count * 8

        else:
            if verbose:
                print(f"@0x{off:06x}  stop: unknown block {tag!r}")
            break

    out["end"] = off
    if verbose:
        print()
        print(f"parsed 0x{off:x} of 0x{len(data):x} bytes"
              + ("" if off == len(data) else f"  ({len(data) - off} trailing)"))
    return out


def main():
    if len(sys.argv) != 2:
        print(f"Usage: {sys.argv[0]} <payload.dat>", file=sys.stderr)
        return 1
    data = Path(sys.argv[1]).read_bytes()
    parse(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
