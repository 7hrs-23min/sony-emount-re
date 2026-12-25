# Sony E-mount Firmware Reverse Engineering

> **Announcement / discussion:** https://github.com/7hrs-23min/sony-emount-re/discussions/1

Static analysis of two Sony firmware packages:

- **SEL200600G v4.00** — FE 200-600mm f/5.6-6.3 G OSS lens
- **ILCE-1 (A1) v4.00** — Alpha 1 camera body

Both are decrypted and mapped. The lens side is complete. The body side is complete at
every layer that ships in the update package: Linux userspace, the kernel image, and all
123 kernel modules. Every candidate location for the stills burst 15 fps cap has been
ruled out with disassembly or string evidence.

**Measured on hardware:** with a third-party lens in AF-C, electronic shutter, the A1 runs
**~10 fps regardless of drive mode** — requesting `Hi+` (30) or `Hi` (15) both deliver 10, and
the rate does not change with subject motion. AF-S is unimpeded. See
[`findings/field-measurements.md`](findings/field-measurements.md).

**There is no `15` anywhere in the frame-rate code.** The only "15" in the lens vocabulary
is a 15-**point** phase-AF class (`PHASE_AF_15POINT_GPMA_2_6`), not 15 fps.

**There is no numeric FPS clamp in `BODYDATA.DAT`.** Not in `appFw.so`, not in the 296
other shared objects, not in the kernel, not in a module. The drive mode is an enum with
separate values for the limited variants (`HI_PLUS=0xb5`, `HI=0xb6`, `LIMITED_HI=0xb9`),
and **Hi+ has no limited twin**, so a restriction can only substitute `LIMITED_HI` — which
runs at the Hi rate, 15 fps. See
[`findings/drive-mode-enum.md`](findings/drive-mode-enum.md) and
[`findings/restriction-model.md`](findings/restriction-model.md).

No patches were applied. No firmware was flashed. Nothing was bricked.

**Open gate, 2026-12-22:** the A1 II kit v4's 3x3 sensor-mode-swap route (2880 x 1920 full-height, scaled to 3840 x 2560) has been
ported to the A1 kit from these findings. See [`docs/open-gate-3x3-a1.md`](docs/open-gate-3x3-a1.md). It has not run on an A1.

## What's here

| Path | Contents |
|---|---|
| `docs/lens-firmware-analysis.md` | SEL200600G package teardown |
| `docs/camera-firmware-analysis.md` | A1 package teardown |
| `docs/partition-map.md` | `nflasha1`–`nflasha30` layout, exact sizes |
| `docs/negative-results.md` | Every location ruled out, with evidence |
| `docs/community-context.md` | ArcaneLantern, E-mount-protocol-RE |
| `docs/methodology.md` | How the analysis was done, and how to repeat it |
| `docs/map.md` | **The tree**: what is mapped, down to which functions |
| `docs/reddit-summary.md` | The write-up posted to r/SonyAlpha |
| `docs/github-post.md` | The announcement post for GitHub |
| `docs/update-2026-12-22.md` | Short update: the Open Gate brief, cross-checked |
| `docs/memo-to-open-gate.md` | Memo to the Open Gate project: our findings vs theirs, next steps |
| `docs/sony-continuous-shooting-rules.md` | Sony's published rate rules (A1/A9) and which settings slow it |
| `docs/open-gate-3x3-a1.md` | The A1 3x3 sensor-mode-swap open gate: why mode 0x14 could not work, the A1 II v4 route, and the A1 port |
| `docs/service-mode-a1.md` | A1 Senser/Jiritsu service commands, the two file-read routes, and the read-only service probe |
| `findings/lens-format.md` | UFU + FDAT + cramfs format spec |
| `findings/camera-format.md` | Same for the body package |
| `findings/model-gate.md` | `BackupCmpModel` — why cross-lens flashing fails |
| `findings/fps-investigation.md` | The full FPS investigation, with disassembly |
| `findings/restriction-model.md` | Why "gate" is the wrong model — drive-mode restrictions |
| `findings/restriction-evaluator.md` | The evaluator read out: guards on the lens/caution state |
| `findings/drive-mode-enum.md` | Drive-mode enum values, and why 15 is a mode not a number |
| `findings/open-questions.md` | Status: proven, disproven, open, and the traps |
| `findings/field-measurements.md` | Rates measured on hardware, and what they rule out |
| `findings/brief-crosscheck.md` | Cross-check of the Open Gate brief against the firmware |
| `findings/emount-protocol-notes.md` | E-mount link: the 60 Hz tick and the drive-rate ladder |
| `data/` | Partition maps, library inventory, filtered strings |
| `scripts/` | Decrypt, parse, extract, search, disassemble |

## What you can do with this

### If you have a Sony CXD90057 or CXD4132 device

The container format, parsers, and extraction scripts work for any lens or body that uses
the same cipher. Replace the `.dat` file and the scripts should work unmodified. The
partition map applies to the A1; other bodies share the structure but not the numbers.

### If you're working on the FPS cap

Read [`findings/fps-investigation.md`](findings/fps-investigation.md) and
[`docs/negative-results.md`](docs/negative-results.md). They document what was checked and
what was ruled out, so you don't repeat it. The remaining paths are all hardware-level:

1. Trace which lens/AF factor marks `Hi+` as limited inside `appFw.so` — a static
   data-flow question, see the probe list in `findings/restriction-model.md`
2. JTAG/SWD on the CXD90057 — breakpoint on the SPI transmit register, trigger a burst,
   capture the sensor's response
2. Logic analyzer on the SPI bus between body and sensor — compare third-party vs.
   first-party lens handshakes
3. Collaboration with [ArcaneLantern](https://github.com/ArcaneLantern) — they have the
   execution framework on 12 bodies and no A1 hardware

### If you want to reuse the negative result

[`docs/negative-results.md`](docs/negative-results.md) has one row per search, with the
exact instruction or symbol and why it isn't the gate. That table is the deliverable.

## What this is not

- **Not a firmware mod.** Nothing here produces a modified image, and nothing is signed.
- **Not a flashing tool.** No code path writes to a camera or lens.
- **Not a bypass.** Whatever removes the Hi+ mode from the selectable set is not patched
  here. This repository maps where the decision is not.

## Requirements

- Python 3.10+
- `capstone` — ARM64 disassembly (`scripts/disas_arm64.py`, `--disas` modes)
- `pytsk3` — ext2 extraction (`scripts/extract_ext4.py`)
- `PyCryptodome` — only if you extend `scripts/decrypt_fdat.py`
- [`fx30_fw`](https://github.com/OlliV/fx30_fw) — FDAT decryption

`scripts/parse_lfu_container.py`, `scripts/parse_fdat_header.py`,
`scripts/extract_fat12.py`, `scripts/profile_entropy.py`, `scripts/find_*.py` are stdlib
only. See [`scripts/README.md`](scripts/README.md) for setup and usage.

## Community

This work builds on:

- **fwtool.py** by ma1co — <https://github.com/ma1co/fwtool.py>
- **fx30_fw** by OlliV — <https://github.com/OlliV/fx30_fw>
- **E-mount-protocol-RE** by weiziqian — <https://github.com/weiziqian/E-mount-protocol-RE>
- **ArcaneLantern** — <https://github.com/ArcaneLantern>

The LV0 key (AES key used by both packages) has been public since 2011 (fail0verflow).

## License

MIT — see [LICENSE](LICENSE). Sony firmware is Sony's property; this repository contains
analysis and tooling only, never firmware.

## Disclaimer

Nothing in this repository involves flashing modified firmware to a real device. If you
choose to apply any of these findings to real hardware, you do so at your own risk.
Bricking a $6,500 camera is not covered by the license, common sense, or Sony's warranty.
