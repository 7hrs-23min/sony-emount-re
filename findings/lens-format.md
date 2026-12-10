# UFU + FDAT + cramfs — Lens Package Format

The complete container chain for a Sony lens update, with the values observed in
SEL200600G v4.00. Everything below is verified by the parsers in [`../scripts`](../scripts);
where a value is specific to this lens it is marked "(this package)".

## Layer 1 — UFU container

```
magic "\x89UFU\r\n\x1a\n"  8
version                    4   BE, 0x00000004
"DATV"                     4
  data version             4   BE, 0x01000001
  payload type             4   BE, 0x00000004
"PROV"                     4
  provider                 4   BE, 0x01000000
  content size             4   BE, 0x0000005C
"UDID"                     4
  count                    4   BE
  entries              count*8   pid u16 BE, vid u16 BE, mode u32 LE
size                       4   BE, ciphertext length
"FDAT"                     4
ciphertext               size  AES-128-ECB, re-keyed every 1024 bytes
size                       4   BE, 0x00000004
"DEND"                     4
checksum                   4   BE, crc32(everything before this field)
```

Two things to note: the size field precedes both `FDAT` and `DEND`, so those blocks span
`8 + size` and `12` bytes respectively; and `mode` is little-endian while its neighbours
are big-endian, which is easy to get wrong (`mode = 0x01000000` instead of `1`).

`DEND` is a plain CRC32 over the whole file so far. It is recomputable in one line, and it
is the only integrity check at this layer.

## Layer 2 — FDAT

Decrypted payload begins with a 0x200-byte header:

```
0x00  "UDTRFIRM"
0x08  crc32(header[0x0C:0x200])          BE
0x0C  "0100"                             container format 1.0.0
0x10  0x55, 0x4E                          marker + length
0x20  0x400                               table size
0x24  model code                          see below
0x30  tar offset
0x34  tar size
0x38  entry count
0x44  image offset
0x48  image size
```

### Model code

`0x19A08053` for the SEL200600G:

- low 16 bits `0x8053` (32,851) — the canonical lens ID, the value ExifTool reports
- high 16 bits `0x19A0` — vendor / product-line tag

The body's packages use the same field with a different vendor tag (`0x9103` for the A1),
so this field is a general model code, not a lens-specific one.

## Layer 3a — cramfs (`updater.img`)

cramfs v2, 126,976 bytes at FDAT offset 0x200. Read-only and fully compressed; 44 entries
(38 files, 5 directories, root). There is no slack space: every byte contributes to the
decompressed tree, so there is nowhere to hide data.

Contents are a small updater runtime: `libupdaterbody.so`, `libupdatercommon.so`, 18 ELF
executables and 15 shell scripts. Full listing in
[`../data/sel200600g-partition-map.txt`](../data/sel200600g-partition-map.txt).

Mount or unpack with `cramfsck -x <dir> updater.img` (e2fsprogs).

## Layer 3b — tar (`firmware.tar`)

POSIX ustar, 990,720 bytes at FDAT offset 0x1F200.

```
1100_accsy/ACCYFIRM.BIN      987,136 bytes   MCU firmware
1101_accsy_sum/accsy.sum          77 bytes   manifest
```

### `accsy.sum` format

One line per file, comma separated, with the file's CRC32:

```
0,7faa774e,000f1000,000001a4,0000f281,000003e8,root,root,-1,-1,ACCYFIRM.BIN
```

```
type,crc32,size,mode,uid,gid,uname,gname,mtime1,mtime2,name
```

`uc_crc32sum.elf` verifies this during the update. No signature, only CRC32.

## Layer 4 — MCU firmware (`ACCYFIRM.BIN`)

987,136 bytes, ARM Cortex-M Thumb-2, `AB CD 55 AA` magic, `BA DC AA 55` complement at the
end. Section map and model strings are in
[`../docs/lens-firmware-analysis.md`](../docs/lens-firmware-analysis.md).

## Summary of the chain

```
.dmg
└── FirmwareData_user_Updater_SEL200600GV4D.dat   1,123,480
    └── UFU container
        └── FDAT (AES-128-ECB, LV0 key)           1,123,328 ciphertext
            └── UDTRFIRM + header                 1,118,208 plaintext
                ├── updater.img (cramfs)            126,976
                └── firmware.tar (ustar)            990,720
                    └── ACCYFIRM.BIN                987,136
```

Every layer is CRC32. There is no signature anywhere in the chain, which is why a modified
package can be rebuilt — and why the model gate in
[`model-gate.md`](model-gate.md) is the thing that actually stops cross-lens flashing.
