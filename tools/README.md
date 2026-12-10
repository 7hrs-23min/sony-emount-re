# Tools

This directory documents the external toolchain this work depends on. Nothing here is
vendored — clone the tools below next to the repository (paths in parentheses are what the
scripts look for).

| Tool | Used for | Why not reimplemented |
|---|---|---|
| [fx30_fw](https://github.com/OlliV/fx30_fw) (`fx30_fw/`) | FDAT decryption | the per-1024-byte re-keying and the 4-byte stream offset are implemented there and verified against real packages |
| [fwtool.py](https://github.com/ma1co/fwtool.py) (`fwtool.py/`) | UFU container handling, lens package extraction | it is the reference implementation and already handles the edge cases |
| cramfsck (e2fsprogs) | unpacking `updater.img` | a maintained, correct cramfs implementation exists |
| [pytsk3](https://github.com/py4n6/pytsk3) | ext2 extraction | filesystem recovery is not the interesting part of this project |
| [capstone](https://www.capstone-engine.org/) | ARM64 disassembly | a disassembler is not worth writing |
| PyCryptodome | AES, for anyone extending `decrypt_fdat.py` | — |

See [`external.md`](external.md) for what each project contributed and its licence.
