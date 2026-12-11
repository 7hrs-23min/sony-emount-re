# What Is Mapped

A tree of both firmware packages, annotated with how far each branch has been taken.
Legend: **✓** mapped and verified · **~** partially mapped · **?** not examined.

```
BODYDATA.DAT  (798,702,984 B)                                    ✓ container mapped
│
├─ UFU wrapper                                                  ✓
│    magic \x89UFU…, ver 4, DATV, PROV, UDID (7 entries), FDAT, DEND
│    every CRC32 verified; no signatures at any layer
│
├─ fdat.bin  (795,581,952 B decrypted)                          ✓
│    UDTRFIRM header: model 0x91030085, tar @0x132200, 0x2F587C00 long
│
└─ firmware.tar  (153 members)                                  ✓
   │
   ├─ 0100_config/        mount.conf, big_backup.conf           ~  listed only
   ├─ 0110_backup/        language packs                        ~  listed only
   ├─ 0300_partconf/partinf.conf                                ✓  decoded, 30 partitions
   │      → whole flash map, 1.684 GiB, exact sector sizes
   ├─ 0600_gps/                                                  ?  untouched
   ├─ 0630_ca/            empty in this package                  ✓  confirmed empty
   ├─ 0640_darwin/        darwin_core.bin                        ~  listed, not analysed
   ├─ 0650_prfile/        PMBP licences + Qualcomm WiFi fw       ?  untouched
   ├─ 0750_nor_loader/                                           ?  untouched
   ├─ 1030_genlock/       A1-specific                            ?  untouched
   ├─ 1050_i2c/                                                  ?  untouched
   │
   ├─ 0700_part_image/    the block-device images                ✓
   │   ├─ nflasha3   31,680,512  FAT12                           ~  mounted, listed
   │   ├─ nflasha5  294,202,816  WBI2 container                  ~  see below
   │   ├─ nflasha7    5,222,400  ext2 rootfs                     ~  listed
   │   ├─ nflasha8   23,439,360  FAT12, CP firmware              ✓  extracted
   │   │      CPAPP-B.BIN 16.7 MB, CPIMG.DAT, MIS.BIN, …
   │   ├─ nflasha15 374,075,392  ext2, 881 files                 ✓  extracted
   │   └─ nflasha5 detail:
   │        0x000000  WBI2 header
   │        0x000200  FDT, 16,841 B                             ✓
   │        0x011200  ARM64 Linux Image, 7,078,400 B            ✓  Linux 4.9.337-scel
   │        0x618B200 ELF object                                 ?  NOT EXAMINED
   │        … remaining ~280 MB of payload                      ?  NOT EXAMINED
   │
   └─ 0800_appli/         8.1 MB                                 ✓
       ├─ lens/lensfile.bin      262,592 B                       ✓  57 lens codes, no FPS fields
       └─ setting/               DmmCfg.bin, cxd90057.dtb, …      ~  listed
```

```
nflasha15  (ext2, 881 files)                                    ✓
│
├─ /lib/     270 shared objects                                 ✓  inventoried
│   ├─ appFw.so  87,727,872 B                     ✓✓ the main target
│   │    ├─ parameter table  .rodata:0x9c3080, 5,322 rows       ✓  index == id
│   │    │     (scripts/param_ids.py)
│   │    ├─ value registry   0x13d1c00…                         ✓  drive-mode enum
│   │    ├─ caution tables   .data.rel.ro, 16-B records         ✓  400+ ids decoded
│   │    │     (scripts/caution_map.py)
│   │    ├─ restriction dispatcher 0x1db68e0 → 13 evaluators    ~  one read in full
│   │    ├─ drive-mode values  0xb5…0xbb                        ✓  no LIMITED_HI_PLUS
│   │    ├─ drive-limit param  0x40f                            ~  writer at 0x22abae8
│   │    ├─ reaction tables    0x2aa6ec etc.                    ✓  generated observe-only
│   │    ├─ xref engine        (scripts/xref.py)                ✓
│   │    └─ ~90 % of 87 MB                                      ?  untouched
│   ├─ dataflowInfraFramework.so  310,600                        ~  CaptureInfo fields
│   ├─ libInfraRemote.so        1,333,240                        ✓  fully searched
│   ├─ libInfraLensCommunicator.so 14,544                        ✓  923 insns, 16 exports
│   ├─ libmpr.so                3,524,776                        ~  pattern-scanned
│   ├─ libSysDef.so             6,041,280                        ?  untouched
│   └─ 265 others                                                ?  string-scanned only
│
├─ /scenario/  26 shared objects                                ✓  BO_ state bus mapped
│   └─ AVBB_SCN_*  ·  519 BO_ symbols, 426 BO_STATE_            ✓  no rate, no limited mode
│
├─ /kmod/  123 kernel modules                                   ✓  keyword-scanned
│   ├─ upm.ko      470,528   lens POWER management only         ✓  ruled out
│   ├─ dmm.ko      118,336   utimer subsystem                   ~  timers, not AF
│   ├─ mcmn_drv.ko 253,216   free-run timer                     ~
│   └─ 120 others                                               ~  strings only
│
├─ /bin /sbin /sabin  98 binaries                                ?  untouched
└─ /share 286 files                                              ?  untouched
```

```
Lens package:  FirmwareData_user_Updater_SEL200600GV4D.dat (1,123,480 B)
│
├─ UFU container                                                ✓  DEND CRC verified
├─ FDAT  1,123,328 → 1,118,208                                  ✓
├─ updater.img  cramfs, 126,976                                 ✓  44 entries
│    └─ libupdaterbody.so 114,184                               ✓  model gate decoded
├─ firmware.tar  990,720                                        ✓  4 members
└─ ACCYFIRM.BIN  987,136                                        ~  section map, no code analysis
     └─ ARM Cortex-M Thumb-2, drives focus/aperture/OIS
```

## The one branch that matters and is not finished

```
appFw.so
 └─ who writes setting_drive_mode_limit_cont_shooting_hi_plus (0x40f)
     ├─ 0x1369574  name registration                    ✓  incidental
     ├─ 0x15e591c  bulk applier, 0x404…0x41e            ✓  one value to all
     ├─ 0x22ab3fc  contains the only individual write   ✓  mode-gated, not lens
     ├─ 0x278a25c  builds a get-request                 ~
     ├─ 0x20d2654  generated reaction table             ✓
     ├─ 0x29e034c  generated reaction table             ✓
     ├─ 0x2aa566c  generated reaction table             ✓
     └─ 0x2d7b764  static destructor                    ✓  dead end
```

Eight functions, seven of them understood. The eighth — whatever actually decides — is not in
that list, which is why the static search is considered exhausted: the decision is not a write
to `0x40f`, it is a timing outcome.

## Coverage summary

| Layer | Status |
|---|---|
| Container formats (both packages) | complete |
| Partition map | complete, exact sizes |
| Lens MCU firmware | section map only |
| Camera kernel image | string-scanned, no logic traced |
| Camera kernel modules | keyword-scanned |
| Userspace libraries | inventory complete, one library read in depth |
| Userspace app (`appFw.so`) | settings/caution/enum architecture mapped, ~10 % of bytes read |
| Scenario plugins | interface mapped |
| **Runtime behaviour** | **measured: ~10 fps, AF-C specific, mode-independent** |
| Remaining unexamined code | `nflasha5` payload, ~265 libraries, 98 binaries, `/share` |
