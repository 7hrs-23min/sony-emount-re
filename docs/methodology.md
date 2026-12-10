# Methodology

How the analysis was done, so it can be repeated or challenged. Nothing here is magic; the
only unusual part is that every negative result was written down instead of thrown away.

## 1. Get the package open

```bash
# outer container
python3 scripts/parse_lfu_container.py lens_payload.dat

# decrypt (delegates to fx30_fw)
python3 scripts/decrypt_fdat.py BODYDATA.DAT fdat.bin

# inner container
python3 scripts/parse_fdat_header.py fdat.bin --tar
```

Checks that should pass at every step, and did:

- `DEND` CRC32 matches `crc32(bytes before DEND)`
- FDAT header CRC32 matches `crc32(header[0x0C:0x200])`
- decrypted size equals `tar offset + tar size`

If one of those fails, the decrypt is wrong and everything downstream is noise.

## 2. Get the filesystems out

```bash
tar -xf firmware.tar -C fw_extracted

python3 scripts/extract_fat12.py fw_extracted/0700_part_image/dev/nflasha8 out/nflasha8
python3 scripts/extract_fat12.py fw_extracted/0700_part_image/dev/nflasha3 out/nflasha3
python3 scripts/extract_ext4.py  fw_extracted/0700_part_image/dev/nflasha15 out/usr
```

`file` on each partition image is the fastest way to tell a filesystem from a container
from padding:

```
nflasha3   DOS/MBR boot sector, FAT12
nflasha5   "WBI2" container (not a filesystem)
nflasha7   ext2 filesystem
nflasha8   DOS/MBR boot sector, FAT12
nflasha15  ext2 filesystem
```

Do not trust the partition *names* in `partinf.conf`. `nflasha5` is called "Warm Boot
Image" and was assumed to be a device tree; it contains the kernel.

## 3. Identify what matters

`scripts/profile_entropy.py` separates compressed payload from padding from code. Then
strings, then symbols, then disassembly, in that order — cheapest first.

For a stripped-but-exported ELF, `nm -D` still gives C++ names. `scripts/disas_arm64.py`
annotates `bl` targets with both dynsym symbols and PLT stubs, which turns

```
bl #0x750e0
```

into

```
bl #0x750e0  <MrpwDebugManager::Print(unsigned int, char const*, ...)>
```

That single change is what makes the disassembly readable enough to classify a function at
a glance.

## 4. Search by encoding, not by text

Sony's binaries are stripped, so searching for a symbol name finds nothing. Search for the
instruction instead:

| Want | Encoding | Script |
|---|---|---|
| `mov wN, #imm` | `0x52800000 \| imm<<5 \| N` | `scripts/find_movz.py` |
| `cmp wN, #imm` | `0x71000000 \| imm<<10 \| N<<5 \| 0x1F` | `scripts/find_cmp.py` |
| two constants near each other | both of the above, by distance | `scripts/find_mov_pair.py` |

Then, and this is the part that matters, **disassemble every hit and classify it**. A
`cmp #15` is meaningless on its own; `cmp #15` followed by `sub #16` is a length check,
`cmp #15` followed by `mov #0x2001` is a PTP response code, and `cmp #15` between
`ldr w0, [x1, #0x1d]` and `str w0, [x2, #0x1d]` would be the gate.

## 5. When a field is exported, follow the field, not the code

`SetData_burstFps` is 8 bytes and inlined everywhere, so it has no callers to find. The
searchable thing is the *parameter ID* the field is registered under, `0x170e`, and the
`0x1d` struct offset. Both were searched across every library, plus `strb #0x1d` and
`ldrb #0x1d`.

## 5b. Two id spaces that look identical — the trap that wasted the most time

`appFw.so` has two registries that both number from zero:

| Registry | Row `0xb5` | Row `0xb9` | Used as |
|---|---|---|---|
| parameter table (`0x9c3080`, 5,322 rows) | `PRM_setting_s_q_tl_shoot_mode_mode_toggle_slow_quick_motion` | `PRM_HAITA_exposure_mode_digital_zoom` | `mov w1, #id; bl <get/set param>` |
| value table (per-domain, registered at `0x13d1c00`) | `DRIVE_MODE_CONT_SHOOTING_HI_PLUS` | `DRIVE_MODE_CONT_SHOOTING_LIMITED_HI` | stored into a mode field, compared in dispatch |

So `mov w2, #0xb9` means "digital zoom" in one context and "limited Hi drive mode" in
another. Every proximity search that pairs "the Hi+ constant" with "the limited-Hi
constant" across the two spaces is noise — and several of the searches in this repository
initially produced exactly that noise.

Rule: decide from the **callee**, not the number.

- `bl <get/set param>` with the id in `w1` → parameter table.
- `str`/`strb` into a struct field, or a comparison feeding a mode dispatch → value table.

Worse, `mov w2, #imm` is also how the log macros pass a **source line number**:

```
adrp x20, <file> ; adrp x22, <fmt> ; mov w2, #0xb9   ; line 185, not an enum
bl   0x3081520   ; log setup
bl   printf
```

Filtering those out by call proximity removed 40% of the `0xb9` hits.

A third layer of noise: `0xb9` is reused across unrelated subsystems. `0x1d9c594` stores it
into a request struct next to `PRM_toggle_aelock_mode` (`0x487`) — AE lock, nothing to do
with drive modes. Constant-only identification is therefore unreliable even after
namespace filtering; the enclosing function has to be read.

## 6. Write down what you did not find

The negative results are the expensive part. Each row in
[`negative-results.md`](negative-results.md) cost a search plus a disassembly, and each one
is a place nobody has to check again. A negative that is documented is a result; an
undocumented negative is just a wasted afternoon.

State the boundary precisely. "Not in the userspace" is weaker than "not in userspace, not
in the kernel, not in any of 123 modules" — and the second is what the evidence supports.

## Reproducing the headline result

```bash
LIB=fw_extracted/nflasha15_extracted/lib/libInfraRemote.so

python3 scripts/find_cmp.py  $LIB 15
python3 scripts/find_cmp.py  $LIB 30
python3 scripts/find_movz.py $LIB 0x170e
python3 scripts/disas_arm64.py $LIB --around 0xee420 --context 12 --resolve-strings
```

Expected: 7 hits for `#15`, 0 for `#30`, 5 for `#170e`, and a disassembly showing
`MrpwProtocolManager::openSession` around the last `#15`.

## Tools that did the heavy lifting

- **capstone** — ARM64 disassembly
- **pytsk3** — ext2 extraction
- **objdump** (LLVM) — sanity checks; it resolves PLT names too, which is a useful
  cross-check on `scripts/disas_arm64.py`
- **fwtool.py**, **fx30_fw** — container and crypto handling

## What was not done

- No patching of any image. Every claim is about static content.
- No device was flashed.
- No dynamic analysis, no JTAG, no logic analyzer — that is the remaining work.
- `nflasha5` beyond the kernel image was not disassembled.
