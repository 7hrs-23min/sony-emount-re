#!/usr/bin/env python3
"""Decrypt a Sony FDAT payload by driving the fx30_fw toolchain.

Usage:
    decrypt_fdat.py <input.dat> <output.bin>
    decrypt_fdat.py <input.dat> <output.bin> --toolchain /path/to/fx30_fw

fx30_fw (https://github.com/OlliV/fx30_fw) implements the CXD90057_k8
scheme. Clone it next to this repository, or point --toolchain at it.

The scheme, as far as it can be observed here, is AES-128-ECB keyed with the
first 16 bytes of SHA-256("") (the PS3 LV0 key, public since 2011):

    e3b0c44298fc1c149afbf4c8996fb924

ECB over the whole payload reproduces the first 1020 bytes of plaintext and
then diverges, so the stream is re-keyed on a 1024-byte boundary; the
decrypted stream is offset by 4 bytes and the tail carries 5 KiB of padding
(5 x 1024). Those per-chunk details are what fx30_fw supplies, so this
script delegates rather than reimplementing them.
"""

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

LV0 = hashlib.sha256(b"").digest()[:16]


def find_toolchain(explicit):
    here = Path(__file__).resolve().parent.parent
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    candidates += [
        here / "fx30_fw" / "tools" / "decrypt_fdat.py",
        here / "tools" / "fx30_fw" / "tools" / "decrypt_fdat.py",
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--toolchain", help="path to fx30_fw/tools/decrypt_fdat.py")
    args = ap.parse_args()

    src = Path(args.input)
    if not src.exists():
        print(f"Error: {src} not found", file=sys.stderr)
        return 1

    tool = find_toolchain(args.toolchain)
    if tool is None:
        print("Error: fx30_fw toolchain not found.", file=sys.stderr)
        print("  git clone https://github.com/OlliV/fx30_fw.git", file=sys.stderr)
        print("  decrypt_fdat.py <input> <output> --toolchain ./fx30_fw/tools/decrypt_fdat.py",
              file=sys.stderr)
        print(f"\nBase key (AES-128, SHA-256(\"\")[:16]): {LV0.hex()}", file=sys.stderr)
        return 1

    print(f"using {tool}")
    result = subprocess.run([sys.executable, str(tool), str(src), args.output])
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
