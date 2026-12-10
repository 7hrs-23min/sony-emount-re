#!/usr/bin/env python3
"""List/extract files from a FAT12 or FAT16 image (nflasha3 / nflasha8).

Usage:
    extract_fat12.py <image>                      # list only
    extract_fat12.py <image> <output_dir>         # list + extract
    extract_fat12.py <image> <output_dir> --all   # extract everything

By default only files whose extension looks interesting are written out;
--all extracts every file. The A1's nflasha3 (75 MB) and nflasha8 (64 MB)
are both FAT12 with a single FAT and 512-byte sectors.
"""

import argparse
import struct
import sys
from pathlib import Path

INTERESTING = {".bin", ".txt", ".conf", ".dat", ".json", ".xml", ".cfg",
               ".sum", ".log", ".sh", ".ini", ".nvm", ".fw"}


class Fat:
    def __init__(self, data):
        self.data = data
        (self.bps, self.spc, self.reserved, self.nfats, self.root_entries,
         self.total16, self.media, self.spf16) = struct.unpack_from(
            "<HBHBHHBH", data, 0x0B)
        self.total32, = struct.unpack_from("<I", data, 0x20)
        if self.bps not in (512, 1024, 2048, 4096):
            raise ValueError(f"implausible bytes-per-sector {self.bps}")
        self.root_secs = (self.root_entries * 32 + self.bps - 1) // self.bps
        fat_size = self.spf16 or struct.unpack_from("<I", data, 0x24)[0]
        total = self.total16 or self.total32
        root_dir_sectors = self.root_secs
        data_secs = total - (self.reserved + self.nfats * fat_size + root_dir_sectors)
        self.clusters = data_secs // self.spc
        if self.clusters < 4085:
            self.kind = 12
        elif self.clusters < 65525:
            self.kind = 16
        else:
            self.kind = 32
        self.fat_off = self.reserved * self.bps
        self.root_off = (self.reserved + self.nfats * fat_size) * self.bps
        self.data_off = self.root_off + root_dir_sectors * self.bps
        self.fat = data[self.fat_off:self.fat_off + fat_size * self.bps]

    def entry(self, cluster):
        if self.kind == 12:
            off = cluster + cluster // 2
            val = struct.unpack_from("<H", self.fat, off)[0]
            return val >> 4 if cluster & 1 else val & 0xFFF
        off = cluster * 2
        return struct.unpack_from("<H", self.fat, off)[0]

    def chain(self, cluster):
        out = []
        seen = set()
        while 2 <= cluster < 0xFF8 if self.kind == 12 else 2 <= cluster < 0xFFF8:
            if cluster in seen:
                break
            seen.add(cluster)
            out.append(cluster)
            cluster = self.entry(cluster)
        return out

    def cluster_bytes(self, cluster):
        start = self.data_off + (cluster - 2) * self.spc * self.bps
        return self.data[start:start + self.spc * self.bps]

    def read_chain(self, cluster):
        return b"".join(self.cluster_bytes(c) for c in self.chain(cluster))

    def read_dir(self, offset, count):
        for i in range(count):
            raw = self.data[offset + i * 32:offset + (i + 1) * 32]
            if len(raw) < 32 or raw[0] == 0:
                return
            if raw[0] == 0xE5:
                continue
            attr = raw[11]
            if attr & 0x0F == 0x0F:      # long file name entry
                continue
            if attr & 0x08:              # volume label
                continue
            name = raw[0:8].decode("ascii", "replace").rstrip()
            ext = raw[8:11].decode("ascii", "replace").rstrip()
            if not name or name == ".":
                continue
            full = f"{name}.{ext}" if ext else name
            start = struct.unpack_from("<H", raw, 26)[0]
            size = struct.unpack_from("<I", raw, 28)[0]
            yield full, attr, start, size

    def walk(self, offset, count, prefix=""):
        for name, attr, start, size in self.read_dir(offset, count):
            path = f"{prefix}/{name}" if prefix else name
            if attr & 0x10:
                if name in (".", ".."):
                    continue
                data = self.read_chain(start) if start >= 2 else b""
                yield from self.walk_offset(data, path)
            else:
                yield path, size, self.read_chain(start) if start >= 2 else b""

    def walk_offset(self, data, path):
        for i in range(0, len(data) - 32, 32):
            raw = data[i:i + 32]
            if raw[0] == 0:
                return
            if raw[0] == 0xE5 or raw[11] & 0x0F == 0x0F or raw[11] & 0x08:
                continue
            name = raw[0:8].decode("ascii", "replace").rstrip()
            ext = raw[8:11].decode("ascii", "replace").rstrip()
            if not name or name in (".", "..") :
                continue
            full = f"{name}.{ext}" if ext else name
            start = struct.unpack_from("<H", raw, 26)[0]
            size = struct.unpack_from("<I", raw, 28)[0]
            child = f"{path}/{full}"
            if raw[11] & 0x10:
                if start >= 2:
                    yield from self.walk_offset(self.read_chain(start), child)
            else:
                yield child, size, self.read_chain(start) if start >= 2 else b""

    def list_root(self):
        return self.walk(self.root_off, self.root_entries)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("outdir", nargs="?")
    ap.add_argument("--all", action="store_true", help="extract every file")
    args = ap.parse_args()

    data = Path(args.image).read_bytes()
    fs = Fat(data)
    print(f"{args.image}: FAT{fs.kind}, {fs.clusters} clusters, "
          f"{fs.bps} B/sector, {fs.spc} sectors/cluster")

    out = Path(args.outdir) if args.outdir else None
    total = 0
    for path, size, blob in fs.list_root():
        print(f"  {path:<52} {size:>10,}")
        total += 1
        if out and (args.all or Path(path).suffix.lower() in INTERESTING):
            target = out / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(blob[:size])
    print(f"{total} files")
    if out:
        print(f"extracted to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
