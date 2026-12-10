# SEL200600G v4.00 — Lens Firmware Analysis

## Package structure

Sony distributes lens firmware as a macOS disk image containing one `.dat` file:

```
Update_SEL200600GV4D.dmg
└── LensSystemSoftwareUpdater.app
    └── Contents/Resources/
        └── FirmwareData_user_Updater_SEL200600GV4D.dat   (1,123,480 bytes)
```

The `.dat` is a **UFU container**. `scripts/parse_lfu_container.py` prints it:

| Block | Offset | Size | Contents |
|---|---:|---:|---|
| UFU header | 0x000 | 12 | Magic `89 55 46 55 0D 0A 1A 0A`, version `0x00000004` |
| DATV | 0x00C | 12 | Data version `0x01000001`, payload type `0x00000004` |
| PROV | 0x018 | 12 | Provider `0x01000000`, content size `0x0000005C` |
| UDID | 0x024 | 96 | 11 USB device IDs (10 lens PIDs + 1 updater PID) |
| FDAT | 0x084 | 1,123,336 | Size field, `FDAT` magic, encrypted payload |
| DEND | 0x11248C | 12 | CRC32 terminator |

## UDID block

11 entries, each `pid:u16, vid:u16, mode:u32 LE`:

| # | VID | PID | Mode |
|---|---|---|---|
| 0 | 0x054C | 0x0448 | 1 |
| 1 | 0x054C | 0x047D | 1 |
| 2 | 0x054C | 0x0575 | 1 |
| 3 | 0x054C | 0x0573 | 1 |
| 4 | 0x054C | 0x0578 | 1 |
| 5 | 0x054C | 0x0576 | 1 |
| 6 | 0x054C | 0x057B | 1 |
| 7 | 0x054C | 0x0579 | 1 |
| 8 | 0x054C | 0x057E | 1 |
| 9 | 0x054C | 0x057C | 1 |
| 10 | 0x054C | 0x03E2 | 2 |

Mode 1 is "normal lens", mode 2 is "updater". The same list appears in the package's
`config.yaml`, which is a cached parse of the UFU — the YAML adds no information.

## Integrity

The `DEND` block holds a CRC32 of every byte before it:

```
stored  = 0x91D40DF0
crc32(lens_payload.dat[:0x11248C]) = 0x91D40DF0
```

Trivial to recompute after modification. There are no signatures at this layer, or at any
later one.

## Encryption

AES-128-ECB keyed with the first 16 bytes of SHA-256(""):

```
E3 B0 C4 42 98 FC 1C 14 9A FB F4 C8 99 6F B9 24
```

That is the PS3 LV0 key, public since 2011 (fail0verflow). It is not a secret and not a
Sony-specific value.

Straight ECB over the whole ciphertext reproduces the first 1020 bytes of plaintext and
then diverges, so the stream is re-keyed on each 1024-byte boundary. The decrypted stream
is also offset by 4 bytes relative to the ciphertext blocks. `scripts/decrypt_fdat.py`
delegates those details to `fx30_fw`, which implements them correctly; reimplementing them
is left as an exercise (see the script's docstring for the observed structure).

### Size accounting

| Value | Bytes |
|---|---:|
| Encrypted FDAT payload | 1,123,328 |
| Decrypted FDAT | 1,118,208 |
| Difference | 5,120 = 5 × 1024 |

The 5 KiB is padding to a 1024-byte boundary. The decrypted size is exactly
`tar offset + tar size` (`0x1F200 + 0xF1E00 = 0x111000`), so nothing is trimmed from the
tail beyond the padding blocks.

## FDAT header

After decryption (`scripts/parse_fdat_header.py`):

| Offset | Size | Field | SEL200600G value |
|---|---:|---|---|
| 0x00 | 8 | Magic | `UDTRFIRM` |
| 0x08 | 4 | Header checksum | `0x753E33F1` = crc32(header[0x0C:0x200]) |
| 0x0C | 4 | Version | `0100` (container format 1.0.0) |
| 0x10 | 8 | `0x55` marker + length `0x4E` | |
| 0x20 | 4 | Table size | `0x400` |
| 0x24 | 4 | **Model code** | **`0x19A08053`** |
| 0x30 | 4 | Tar offset | `0x1F200` |
| 0x34 | 4 | Tar size | `0xF1E00` (990,720) |
| 0x38 | 4 | Entry count | 2 |
| 0x44 | 4 | Image offset | `0x200` |
| 0x48 | 4 | Image size | `0x1F000` (126,976) |

### Model code

`0x19A08053` is a 32-bit value:

- low 16 bits `0x8053` = 32,851 — the canonical lens ID, matching ExifTool's lens table
- high 16 bits `0x19A0` — vendor / product-line identifier

The model code is **not** in `ACCYFIRM.BIN`. It lives only in the FDAT header and in the
lens's flash flag region.

## Contents

| Region | Offset | Size | Format |
|---|---:|---:|---|
| `updater.img` | 0x200 | 126,976 | cramfs v2 |
| `firmware.tar` | 0x1F200 | 990,720 | POSIX ustar |

### cramfs (`updater.img`)

Read-only, fully compressed, 44 entries (38 files, 5 directories, root). No slack space and
no hidden data — in cramfs every byte contributes to the decompressed tree, so there is
physically nowhere to hide a payload. Contents: `libupdaterbody.so` (114,184 bytes),
`libupdatercommon.so` (38,924), 18 ELF executables (`uc_ca_firmup.elf`, `ud_frfup2.elf`,
`pformat3.elf`, …) and 15 shell scripts. Full listing in
[`../data/sel200600g-partition-map.txt`](../data/sel200600g-partition-map.txt).

### tar (`firmware.tar`)

Four entries:

| Entry | Size |
|---|---:|
| `1100_accsy/` | dir |
| `1100_accsy/ACCYFIRM.BIN` | 987,136 |
| `1101_accsy_sum/` | dir |
| `1101_accsy_sum/accsy.sum` | 77 |

`accsy.sum` is the manifest for the MCU firmware:

```
0,7faa774e,000f1000,000001a4,0000f281,000003e8,root,root,-1,-1,ACCYFIRM.BIN
```

| Field | Value | Meaning |
|---|---|---|
| type | `0` | regular file |
| crc32 | `7faa774e` | CRC32 of `ACCYFIRM.BIN` |
| size | `000f1000` | 987,136 bytes |
| mode | `000001a4` | 0644 |
| uid/gid | `f281`/`03e8` | unused |
| mtime | `-1` | — |

The CRC is verified by `uc_crc32sum.elf` during the update. No signature.

## MCU firmware (`ACCYFIRM.BIN`)

987,136 bytes, ARM Cortex-M Thumb-2.

| Offset | Size | Content |
|---|---:|---|
| 0x000000 | 4 | Magic `AB CD 55 AA` |
| 0x001000 | 0xA000 | Config tables |
| 0x00A000 | 0x50000 | Code (entropy 5.5–7.0) |
| 0x05A000 | 0x6F000 | Interleaved code + calibration |
| 0x0C9000 | 0x28000 | Calibration tables |
| 0x0F0C00 | 0x270 | Dispatch table |
| 0x0F0F00 | 0xF8 | Model name strings |
| 0x0F0FF8 | 4 | Complement magic `BA DC AA 55` |
| 0x0F0FFC | 4 | Trailer checksum |

Model strings present in the MCU image:

```
FE 200-600mm F5.6-6.3 G OSS
FE 200-600mm F5.6-6.3 G OSS + 1.4X Teleconverter
FE 200-600mm F5.6-6.3 G OSS + 2X Teleconverter
```

These are diagnostic only. The camera does not read the model string to identify the lens;
it reads the model code from flash.

The MCU drives focus, aperture and OIS. It does not receive, store or evaluate the
camera's burst rate.

## Why cross-lens flashing is blocked

`libupdaterbody.so` contains `Updater::NewFirmwareBackupFile::BackupCmpModel(const char*)`
at `0x12544`, which compares the firmware's model code against the connected lens's model
code and throws a C++ exception on mismatch. See
[`../findings/model-gate.md`](../findings/model-gate.md).
