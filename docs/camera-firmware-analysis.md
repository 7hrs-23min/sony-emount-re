# A1 (ILCE-1) v4.00 — Camera Firmware Analysis

## Package

`BODYDATA.DAT` (798,702,984 bytes) is a UFU container with the same layout as a lens
package. It decrypts to `fdat.bin` (795,581,952 bytes) using the fx30_fw toolchain.

### FDAT header

| Offset | Field | Value |
|---|---|---|
| 0x00 | Magic | `UDTRFIRM` |
| 0x08 | Header checksum | `0x98D346BC` = crc32(header[0x0C:0x200]), verifies |
| 0x0C | Version | `0100` |
| 0x20 | Table size | `0x400` |
| 0x24 | Model code | `0x91030085` |
| 0x30 | Tar offset | `0x132200` |
| 0x34 | Tar size | `0x2F587C00` (794,328,064) |
| 0x38 | Entry count | 2 |
| 0x44 | Image offset | `0x200` |
| 0x48 | Image size | `0x132000` (1,253,376) |

Same cipher, same three CRC32 layers, no signatures anywhere.

## Contents

`firmware.tar` is 794,328,064 bytes with 153 members. It contains the whole partition
set except the user-data and updater partitions:

| Partition | Role |
|---|---|
| `0100_config` | `mount.conf`, `big_backup.conf` |
| `0110_backup` | Language packs |
| `0300_partconf` | Partition table (`partinf.conf`) |
| `0600_gps` | GPS firmware |
| `0630_ca` | CA chip — empty in this package |
| `0640_darwin` | `darwin_core.bin` |
| `0650_prfile` | PMBP licenses + Qualcomm WiFi firmware |
| `0700_part_image` | Raw block-device images (695 MB) |
| `0750_nor_loader` | NOR bootloader |
| `0800_appli` | Lens database + settings |
| `1030_genlock` | Genlock (A1-specific) |
| `1050_i2c` | I²C bus firmware |

See [`partition-map.md`](partition-map.md) for the `nflasha1`–`nflasha30` layout and what
each shipped image actually contains.

## The three layers

The update package ships the body's software at three levels, and all three were
analysed.

### 1. Kernel

`nflasha5` was previously described as a 300 MB device tree with no code. That is wrong.
It is a `WBI2` container holding:

```
0x000000  32        WBI2 header
0x000200  16,841    Flattened Device Tree
0x011200  7,078,400 ARM64 Linux Image (image_size 0x6AF000, text_offset 0x80000)
0x618B200 onward    ELF object, then further payload
```

The kernel is Sony CE Linux 4.9.337-scel, built 2025-11-05, the same day as the package.

### 2. Kernel modules

`nflasha15:/kmod` holds 123 modules, including the camera-facing drivers:

| Module | Size | Note |
|---|---:|---|
| `upm.ko` | 470,528 | Power management; only `lens` strings are power-exclusion |
| `mcmn_drv.ko` | 253,216 | Media/common driver |
| `dmm.ko` | 118,336 | |
| `liro.ko` | 121,488 | |
| `elpspacc.ko` / `elpspaccusr.ko` | 44,632 / 23,856 | SPI access |
| `osal_uipc.ko` | 76,360 | Inter-processor IPC |
| `icdt.ko` | 21,776 | |
| `indctr.ko` | 20,920 | Indicator |
| `usbg_stillimage.ko` | 49,448 | USB still-image class |
| `codec_drv.ko` | 19,216 | |

### 3. Userspace

`nflasha15` is an ext2 image (374,075,392 bytes) with **881 files**, of which **297** are
shared objects: 270 in `/lib`, 26 in `/scenario`, 1 in `/tool`. Full inventory:
[`../data/a1-library-inventory.txt`](../data/a1-library-inventory.txt).

| File | Size | Role |
|---|---:|---|
| `appFw.so` | 87,727,872 | Main camera application |
| `libInfraSKD.so` | 7,611,988 | Infrastructure SDK |
| `libInfraCryptCore.so` | 7,611,960 | Cryptography |
| `libSysDef.so` | 6,041,280 | System definitions |
| `libmpr.so` | 3,524,776 | Media processor |
| `libInfraAvbbc.so` | 1,734,648 | Audio/video behaviour |
| `dataflowInfraFramework.so` | 310,600 | Dataflow framework |
| `libInfraLensCommunicator.so` | 14,544 | Lens IPC wrapper |
| `libInfraRemote.so` | 1,333,240 | SPI/I²C transport |
| `libInfraRemoteShooting.so` | 151,672 | Remote shooting |
| `libInfraPtpControl.so` | 165,352 | PTP control |
| 26 shared objects in `/scenario` | 80–300 KB each | `AVBB_SCN_*` / `CAMERA_SCN_*` plugins |

### Lens database

`0800_appli/lens/lensfile.bin` (262,592 bytes) holds 57 lens family codes — VX8900 through
VX9202, plus teleconverter variants, 8924 for 1.4× and 8925 for 2× — followed by
calibration tables.

## Integrity

The same three CRC32 layers as the lens package: UFU `DEND`, FDAT header, and a
`part_image.sum` manifest over `0700_part_image`. No signatures.

## What is not here

`BODYDATA.DAT` does not contain:

- the CXD90057's internal boot firmware (factory-flashed, not user-updatable)
- the sensor MCU firmware (separate chip, separate bus)
- user-data partitions (`nflasha2`, `nflasha18`, …)

The FPS gate is not in any of the files that *are* here. See
[`../findings/fps-investigation.md`](../findings/fps-investigation.md).
