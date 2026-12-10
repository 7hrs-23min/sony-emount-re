# A1 Partition Map

Recovered from `0300_partconf/partinf.conf`, a Sony-authored text config inside
`firmware.tar` in `BODYDATA.DAT` v4.00. Starts and sizes are in 512-byte sectors; the
byte counts below are `sectors × 512`.

The map describes the body's NAND. The last partition ends at sector `0x35E000`
(1,807,679,488 bytes, 1.684 GiB), which is the addressable size of the device.

## Table

| Device | Start | Sectors | Bytes | MiB | Group | Role |
|---|---:|---:|---:|---:|---|---|
| `/dev/nflasha1` | 0x80 | 0xBF80 | 25,100,288 | 23.9375 | System | SYSTEM (Updater) |
| `/dev/nflasha2` | 0xC000 | 0xA000 | 20,971,520 | 20 | System | SYSTEM (Setting) |
| `/dev/nflasha3` | 0x16000 | 0x25800 | 78,643,200 | 75 | System | SYSTEM (Main) |
| `/dev/nflasha4` | 0x3B800 | 0x6000 | 12,582,912 | 12 | System | MPR Flash Backup |
| `/dev/nflasha5` | 0x41800 | 0x96000 | 314,572,800 | 300 | System | Warm Boot Image |
| `/dev/nflasha6` | 0xD7800 | 0xC800 | 26,214,400 | 25 | System | Jiritsu |
| `/dev/nflasha7` | 0xE4000 | 0x8000 | 16,777,216 | 16 | System | Rootfs |
| `/dev/nflasha8` | 0xEC000 | 0x20000 | 67,108,864 | 64 | System | CP Data |
| `/dev/nflasha9` | 0x10C000 | 0 | 0 | 0 | System | reserved |
| `/dev/nflasha10` | 0x10C000 | 0x6000 | 12,582,912 | 12 | Work | Work |
| `/dev/nflasha11` | 0x112000 | 0xFA000 | 524,288,000 | 500 | Work | Log |
| `/dev/nflasha12` | 0x20C000 | 0x14000 | 41,943,040 | 40 | Work | Network |
| `/dev/nflasha13` | 0x220000 | 0x2000 | 4,194,304 | 4 | Work | UpdaterWork |
| `/dev/nflasha14` | 0x222000 | 0 | 0 | 0 | Work | reserved |
| `/dev/nflasha15` | 0x222000 | 0xFA000 | 524,288,000 | 500 | User | usr |
| `/dev/nflasha16` | 0x31C000 | 0 | 0 | 0 | User | reserved |
| `/dev/nflasha17` | 0x31C000 | 0 | 0 | 0 | User | reserved |
| `/dev/nflasha18` | 0x31C000 | 0xA000 | 20,971,520 | 20 | User | LensData |
| `/dev/nflasha19`–`22` | 0x326000 | 0 | 0 | 0 | User | reserved |
| `/dev/nflasha23` | 0x326000 | 0x20000 | 67,108,864 | 64 | Customer | PMBP |
| `/dev/nflasha24` | 0x346000 | 0 | 0 | 0 | Customer | Storage |
| `/dev/nflasha25` | 0x346000 | 0 | 0 | 0 | Customer | BGM(MP3) |
| `/dev/nflasha26` | 0x346000 | 0 | 0 | 0 | Customer | BGM(AC3) |
| `/dev/nflasha27`–`29` | 0x346000 | 0 | 0 | 0 | Customer | reserved |
| `/dev/nflasha30` | 0x346000 | 0x18000 | 50,331,648 | 48 | User | LutData |

The fourth column in `partinf.conf` (`0x4`, `0x5`, `0x6`) is a flag field, almost
certainly a mount/attribute class (read-only vs. read-write vs. raw). It is not decoded
here.

## What each partition actually contains

The update package ships the *used* portion of each partition, so the files in
`0700_part_image` are smaller than the partitions they describe.

| Device | Shipped image | Filesystem | Contents |
|---|---:|---|---|
| `nflasha3` | 31,680,512 | FAT12 | Main system volume; "not a bootable disk" boot sector |
| `nflasha5` | 294,202,816 | WBI2 container | FDT at 0x200, Linux `Image` at 0x11200, further payload beyond |
| `nflasha7` | 5,222,400 | ext2 | Boot scripts, 5.5 MB used |
| `nflasha8` | 23,439,360 | FAT12 | Communication-processor firmware (`CPAPP-B.BIN`, `CPIMG.DAT`, …) |
| `nflasha15` | 374,075,392 | ext2 | Linux userspace, 881 files |

Not present in the package: `nflasha1` (updater binary), `nflasha2` (settings), and
`nflasha18` (per-lens data). Those are written by other packages or by the camera at
runtime.

### `nflasha5` is not just a device tree

Earlier notes described `nflasha5` as a 300 MB Flattened Device Tree with no executable
code. The first 16 KB are indeed an FDT, but the partition continues:

```
0x000000  32    WBI2 header (magic "WBI2", length field at 0x34 = 0x1183C000,
                DTB offset 0x200 at 0x28)
0x000200  16,841  Flattened Device Tree (\xD0\x0D\xFE\xED), hardware description
0x011200  7,078,400  ARM64 Linux Image, image_size 0x6AF000, text_offset 0x80000
0x618B200 ...    ELF object
```

The kernel identifies itself as:

```
Linux version 4.9.337-scel (jp10239@dic-build-scm-u20-014)
(gcc version 6.4.0 (20201211 (Sony CE Linux 14.0.1.0))) #1 SMP PREEMPT
Wed Nov 5 03:03:32 JST 2025
```

That is the body's kernel, and it is analysed in
[`negative-results.md`](negative-results.md#the-kernel-image). Nothing in it enforces the
burst cap.

## Filesystem types (verified with `file`)

| Device | Type | Note |
|---|---|---|
| `nflasha3` | FAT12 | "This is not a bootable disk" boot sector |
| `nflasha5` | WBI2 | Container, not a filesystem |
| `nflasha7` | ext2 | Root filesystem |
| `nflasha8` | FAT12 | "This is not a bootable disk" boot sector |
| `nflasha15` | ext2 | 881 files, 297 shared objects |
