# Camera Package Format — A1 v4.00

The body package uses the same container chain as a lens package. Differences are noted.

## UFU → FDAT

`BODYDATA.DAT` is 798,702,984 bytes and decrypts to 795,581,952 bytes.

| Field | Value |
|---|---|
| UFU version | `0x00000004` |
| UDID | 7 entries at 0x24, so `FDAT` starts at 0x64 |
| FDAT ciphertext | 798,702,864 (block at 0x64, `DEND` at 0x2F9B3D7C) |
| FDAT magic | `UDTRFIRM` |
| Header CRC32 | `0x98D346BC`, verifies |
| Container version | `0100` |
| Model code | `0x91030085` |
| Image | offset `0x200`, size `0x132000` |
| Tar | offset `0x132200`, size `0x2F587C00` (794,328,064) |
| Entry count | 2 |
| Decrypted size | 795,581,952 = tar offset + tar size |

The only structural difference from a lens package is scale: the tar is 794 MB instead of
1 MB, and it contains raw block-device images rather than a single MCU blob.

## Tar layout

153 members. The interesting ones:

| Path | Notes |
|---|---|
| `0100_config/` | `mount.conf`, `big_backup.conf` |
| `0300_partconf/partinf.conf` | The partition table — see [`../docs/partition-map.md`](../docs/partition-map.md) |
| `0700_part_image/dev/nflashaN` | Raw partition images, 695 MB total |
| `0701_part_image_sum/part_image.sum` | CRC manifest over `0700_part_image` |
| `0800_appli/lens/lensfile.bin` | 262,592 bytes: 57 lens family codes + calibration |
| `0800_appli/setting/` | `DmmCfg.bin` and per-feature config |
| `0640_darwin/darwin_core.bin` | Image-processing core |
| `0650_prfile/` | PMBP licences, Qualcomm WiFi firmware |
| `0750_nor_loader/` | NOR bootloader |
| `1030_genlock/` | Genlock, A1-specific |
| `1050_i2c/` | I²C bus firmware |

## `lensfile.bin`

256 KB database:

```
0x00  u32 count = 57
0x04  57 × 16-byte entries (VX8900 … VX9202, 8924 = 1.4× TC, 8925 = 2× TC)
then  calibration tables
```

This is the camera's own list of which lens families it knows about. It does not contain
FPS policy — the entries carry optical calibration data, not behaviour flags.

## `part_image.sum`

Same format as a lens `accsy.sum`: `type,crc32,size,mode,uid,gid,uname,gname,mtime1,mtime2,name`.
CRC32 only.

## Integrity summary

| Layer | Algorithm | Scope |
|---|---|---|
| UFU `DEND` | CRC32 | everything before it |
| FDAT header | CRC32 | `header[0x0C:0x200]` |
| `part_image.sum` | CRC32 | each partition image |

No signatures. A modified package can be rebuilt by recomputing three CRC32s, which is why
the interesting question is never "can I repack this" (yes) but "what checks the content
after it boots" (see [`fps-investigation.md`](fps-investigation.md)).

## Three layers of executable content

Unlike a lens package, the body package ships a full OS:

| Layer | Location | Size |
|---|---|---|
| Kernel | `nflasha5` at `0x11200` | 7,078,400 (`Linux 4.9.337-scel`) |
| Kernel modules | `nflasha15:/kmod` | 123 modules |
| Userspace | `nflasha15` | 881 files, 297 `.so` |

All three are analysed in [`../docs/negative-results.md`](../docs/negative-results.md).
