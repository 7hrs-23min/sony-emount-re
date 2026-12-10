#!/usr/bin/env python3
"""Parse the FDAT header of a decrypted Sony firmware image.

Usage:
    parse_fdat_header.py <firmware.fdat>          # header + integrity check
    parse_fdat_header.py <firmware.fdat> --tar    # also dump the tar listing
    parse_fdat_header.py <firmware.fdat> --extract DIR

The decrypted payload starts with "UDTRFIRM" followed by a 0x200-byte
header. All integers are little-endian.
"""

import argparse
import struct
import sys
import zlib
from pathlib import Path

HEADER_LEN = 0x200

FIELDS = [
    (0x20, "<I", "table size"),
    (0x24, "<I", "model code"),
    (0x30, "<I", "tar offset"),
    (0x34, "<I", "tar size"),
    (0x38, "<I", "entry count"),
    (0x44, "<I", "image offset"),
    (0x48, "<I", "image size"),
]


def read_header(path):
    with open(path, "rb") as fh:
        head = fh.read(HEADER_LEN)
    if head[:8] != b"UDTRFIRM":
        raise ValueError(f"{path}: not a decrypted FDAT (no UDTRFIRM magic)")
    return head


def parse(path, verbose=True):
    head = read_header(path)
    info = {
        "magic": head[:8].decode(),
        "version": head[0x0C:0x10].decode("ascii", "replace"),
        "stored_checksum": struct.unpack_from("<I", head, 0x08)[0],
        "computed_checksum": zlib.crc32(head[0x0C:HEADER_LEN]) & 0xFFFFFFFF,
    }
    for off, fmt, name in FIELDS:
        info[name] = struct.unpack_from(fmt, head, off)[0]

    if verbose:
        print(f"magic           {info['magic']}")
        print(f"version         {info['version']}  (container 1.0.0)")
        print(f"header checksum stored={info['stored_checksum']:#010x} "
              f"computed={info['computed_checksum']:#010x}  "
              f"{'OK' if info['stored_checksum'] == info['computed_checksum'] else 'MISMATCH'}")
        print(f"table size      0x{info['table size']:x}")
        mc = info["model code"]
        print(f"model code      0x{mc:08x}  (low 16 bits 0x{mc & 0xffff:04x})")
        print(f"image           offset 0x{info['image offset']:x} "
              f"size 0x{info['image size']:x} ({info['image size']:,})")
        print(f"tar             offset 0x{info['tar offset']:x} "
              f"size 0x{info['tar size']:x} ({info['tar size']:,})")
        print(f"entries         {info['entry count']}")
        print(f"total image     {info['tar offset'] + info['tar size']:,} bytes")
    return info


def iter_tar(path, offset, size):
    """Yield (name, offset, size) for a POSIX ustar archive inside the file."""
    with open(path, "rb") as fh:
        pos = offset
        end = offset + size
        while pos + 512 <= end:
            fh.seek(pos)
            block = fh.read(512)
            if len(block) < 512 or block.strip(b"\x00") == b"":
                break
            raw_name = block[0:100].split(b"\x00")[0].decode("utf-8", "replace")
            prefix = block[345:500].split(b"\x00")[0].decode("utf-8", "replace")
            name = f"{prefix}/{raw_name}" if prefix else raw_name
            try:
                fsize = int(block[124:136].split(b"\x00")[0].strip() or b"0", 8)
            except ValueError:
                fsize = 0
            ftype = block[156:157]
            yield name, pos + 512, fsize, ftype
            pos += 512 + ((fsize + 511) // 512) * 512


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--tar", action="store_true", help="list the embedded tar")
    ap.add_argument("--extract", metavar="DIR", help="extract the tar")
    args = ap.parse_args()

    info = parse(args.file)

    if args.tar or args.extract:
        print()
        print(f"tar members ({info['entry count']} expected):")
        members = list(iter_tar(args.file, info["tar offset"], info["tar size"]))
        for name, off, size, ftype in members:
            kind = "d" if ftype == b"5" else "f"
            print(f"  {kind} {name:<48} {size:>10,}  @0x{off:x}")
        print(f"  {len(members)} members")

    if args.extract:
        out = Path(args.extract)
        out.mkdir(parents=True, exist_ok=True)
        with open(args.file, "rb") as fh:
            for name, off, size, ftype in iter_tar(args.file, info["tar offset"],
                                                    info["tar size"]):
                target = out / name
                if ftype == b"5":
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                fh.seek(off)
                target.write_bytes(fh.read(size))
        print(f"extracted to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
