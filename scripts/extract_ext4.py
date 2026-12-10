#!/usr/bin/env python3
"""List/extract files from an ext2/ext3/ext4 image using pytsk3 (nflasha15).

Usage:
    extract_ext4.py <image>                       # list only
    extract_ext4.py <image> <output_dir>          # extract matching files
    extract_ext4.py <image> <output_dir> --all    # extract everything

Requires: pytsk3 (pip install pytsk3)
"""

import argparse
import sys
from pathlib import Path

try:
    import pytsk3
except ImportError:
    print("Error: pytsk3 not installed. Run: pip install pytsk3", file=sys.stderr)
    sys.exit(1)

INTERESTING = {".so", ".json", ".conf", ".sh", ".txt", ".cfg", ".xml", ".bin",
               ".nvm", ".dat", ".ini", ".db"}
KEYWORDS = {"appfw", "lensfile", "feature", "burst", "lens", "drive", "fps"}


def interesting(name, extract_all):
    if extract_all:
        return True
    low = name.lower()
    return any(k in low for k in KEYWORDS) or Path(low).suffix in INTERESTING


def walk(directory, prefix, on_file):
    for entry in directory:
        name = entry.info.name.name.decode("utf-8", "replace")
        if name in (".", ".."):
            continue
        meta = entry.info.meta
        if meta is None:
            continue
        path = f"{prefix}/{name}" if prefix else f"/{name}"
        if meta.type == pytsk3.TSK_FS_META_TYPE_DIR:
            yield from walk(entry.as_directory(), path, on_file)
        elif meta.type == pytsk3.TSK_FS_META_TYPE_REG:
            yield path, meta.size, entry


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("outdir", nargs="?")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()

    img = pytsk3.Img_Info(args.image)
    fs = pytsk3.FS_Info(img)
    out = Path(args.outdir) if args.outdir else None
    if out:
        out.mkdir(parents=True, exist_ok=True)

    files = 0
    dirs = 0
    for path, size, entry in walk(fs.open_dir(path="/"), "", None):
        files += 1
        print(f"  {path:<48} {size:>12,}")
        if out and interesting(Path(path).name, args.all):
            data = entry.read_random(0, size)
            target = out / path.lstrip("/")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    print(f"{files} files")
    if out:
        print(f"extracted to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
