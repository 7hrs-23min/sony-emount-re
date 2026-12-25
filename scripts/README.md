# Scripts

Everything here is a single file with a `main()`, no package layout, no config. Run them
with any Python 3.10+.

## Requirements

```bash
python3 -m venv venv
./venv/bin/pip install capstone pytsk3 pycryptodomex
```

| Dependency | Needed by |
|---|---|
| `capstone` | `disas_arm64.py`, `xref.py`, `caution_map.py`, `find_* --disas` |
| `pytsk3` | `extract_ext4.py` |
| `PyCryptodome` | only if you extend `decrypt_fdat.py` |
| [`fx30_fw`](https://github.com/OlliV/fx30_fw) | `decrypt_fdat.py` |

The rest are stdlib only: `parse_lfu_container.py`, `parse_fdat_header.py`,
`extract_fat12.py`, `profile_entropy.py`, `find_cmp.py`, `find_movz.py`,
`find_mov_pair.py`, and the `elf.py` helper they share.

Optional, for convenience:

```bash
brew install e2fsprogs        # cramfsck, for updater.img
```

## Setup

```bash
git clone https://github.com/OlliV/fx30_fw.git
git clone https://github.com/ma1co/fwtool.py.git
```

Put the firmware you own in a work directory — never in this repo. `.gitignore` excludes
`*.dat`, `*.fdat`, `*.tar`, `*.dmg`, `fdat.bin` and the extracted trees.

## Usage

### Decrypt a package

```bash
# camera
python3 scripts/decrypt_fdat.py BODYDATA.DAT fdat.bin

# lens
python3 scripts/decrypt_fdat.py FirmwareData_user_Updater_SEL200600GV4D.dat lens.fdat \
        --toolchain fx30_fw/tools/decrypt_fdat.py
```

### Inspect the containers

```bash
python3 scripts/parse_lfu_container.py lens_payload.dat
python3 scripts/parse_fdat_header.py fdat.bin
python3 scripts/parse_fdat_header.py fdat.bin --tar
python3 scripts/parse_fdat_header.py fdat.bin --extract fw_extracted
```

`parse_lfu_container.py` also verifies the `DEND` CRC32, and `parse_fdat_header.py` verifies
the header CRC32 — if either says `MISMATCH`, stop.

### Extract filesystems

```bash
tar -xf firmware.tar -C fw_extracted

python3 scripts/extract_fat12.py fw_extracted/0700_part_image/dev/nflasha8 out/nflasha8
python3 scripts/extract_fat12.py fw_extracted/0700_part_image/dev/nflasha3 out/nflasha3
python3 scripts/extract_ext4.py  fw_extracted/0700_part_image/dev/nflasha15 out/usr
```

`extract_fat12.py` lists without a second argument, and `--all` extracts every file.
`extract_ext4.py` applies a filename filter by default; `--all` extracts all 881 files.

### Profile a binary

```bash
python3 scripts/profile_entropy.py fdat.bin
python3 scripts/profile_entropy.py fdat.bin --window 0x4000
```

### Search ARM64 code by encoding

```bash
# mov w?, #0x170e  (the burst-FPS parameter id)
python3 scripts/find_movz.py libInfraRemote.so 0x170e

# cmp w?, #15
python3 scripts/find_cmp.py libInfraRemote.so 15

# two constants near each other
python3 scripts/find_mov_pair.py appFw.so 15 30 200
```

Addresses are reported as virtual addresses for ELF files, matching objdump. For a raw
blob, pass `--base`.

### Follow references

```bash
# who reads this table / string / function?
python3 scripts/xref.py appFw.so --target 0x4db7840 --window 4
python3 scripts/xref.py appFw.so --target-string DRIVE_MODE_LIMIT_CONTINUOUS_SHOOTING_HI_PLUS

# names reached through a pointer table: resolve the .rela.dyn slot first
python3 scripts/xref.py appFw.so --target 0x459b370 --slots

# only page loads (adrp), no add required
python3 scripts/xref.py appFw.so --target 0x4d7bbe0 --page
```

This is how Sony's table-driven parameter system is navigated: names are packed in string
blobs, the pointer to a name lives in a `R_AARCH64_RELATIVE` slot, and the code references
the *table*, not the string. `--slots` closes that loop.

### Resolve parameter names and ids

```bash
python3 scripts/param_ids.py appFw.so --id 0x40f
python3 scripts/param_ids.py appFw.so --name drive_mode_limit
python3 scripts/param_ids.py appFw.so --dump params.txt
```

The parameter table at `.rodata:0x9c3080` has 5,322 24-byte records and **the record index
is the id**, so this is what turns `mov w1, #0x40f` into
`setting_drive_mode_limit_cont_shooting_hi_plus`.

### Index which functions touch a parameter family

```bash
python3 scripts/param_refs.py appFw.so --ids 0x40a-0x41e
python3 scripts/param_refs.py appFw.so --ids 0x40f --verbose
python3 scripts/param_refs.py appFw.so --name drive_mode_limit
```

Attributes each `mov w?, #id` to the nearest preceding branch target, so you get "which
functions deal with this family" in about a second instead of walking 87 MB by hand. For
the drive-mode limit family that narrows 87 MB to eight functions.

### Read the caution / restriction logic

```bash
# id -> name table
python3 scripts/caution_map.py appFw.so --list

# annotated disassembly: every caution raise is named
python3 scripts/caution_map.py appFw.so --around 0x1db0290 --context 12
python3 scripts/caution_map.py appFw.so --start 0x1db0160 --end 0x1db02c0
```

Sony raises cautions with `mov w1, #id; bl 0x1dacff4`, and the id is resolved through a
sequential 16-byte-record table, so the output reads as

```
01db028c:  mov      w1, #0x91
01db0290:  bl       #0x1dacff4   ; CAUTION_ID_FACTOR_CAM_LENS_PHASE_SHIFT_15_MSG
```

That single annotation is what makes the restriction logic legible.

### Disassemble

```bash
# whole .text (large)
python3 scripts/disas_arm64.py appFw.so

# a range
python3 scripts/disas_arm64.py libInfraRemote.so --start 0xee400 --end 0xee460

# context around one address, with strings
python3 scripts/disas_arm64.py libInfraRemote.so --around 0xee420 --context 12 --resolve-strings
```

Output annotates `bl` targets with dynsym symbols and PLT stub names, which is what makes
Sony's stripped libraries readable:

```
0xee414:  bl   #0x750e0  <MrpwDebugManager::Print(unsigned int, char const*, ...)>
0xee420:  cmp  w20, #0xf
0xee440:  bl   #0x74de0  <MrpwProtocolManager::openSession(unsigned int)>
```

## `elf.py`

A minimal ELF64 reader, shared by the other scripts. It exposes sections, symbols, imports
and a PLT map, with no third-party dependency. `nm` on these libraries reports "no symbols"
because the static table is stripped; the dynamic table survives, and `elf.py` reads that.

## Reproducing the FPS result

```bash
LIB=fw_extracted/nflasha15_extracted/lib/libInfraRemote.so
python3 scripts/find_cmp.py  $LIB 15     # 7 hits
python3 scripts/find_cmp.py  $LIB 30     # 0 hits
python3 scripts/find_movz.py $LIB 0x170e # 5 hits, all remocon
```

Expected outputs are listed in [`../docs/negative-results.md`](../docs/negative-results.md).

### A1 service-mode command table

```bash
python3 scripts/a1_service_commands.py /path/to/libsencore.so
```

Lists the A1 Jiritsu commands and their `0x4000 | id` opcodes. The read-only probe that uses them lives in the
A1 kit's `windows/tools/camera_tests/CT7_service_read/a1_service_read.py`; see `docs/service-mode-a1.md`.
