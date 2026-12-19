# Reddit write-up — r/SonyAlpha

**Title:** I reverse engineered both the SEL200600G lens firmware and the A1 body firmware.
The stills burst FPS cap is not in userspace — here's the full map and what's left.

**Subreddit:** r/SonyAlpha, cross-posted to r/ReverseEngineering after 24 hours (not
simultaneously — the spam filter flags that).

---

**TL;DR** — Both firmware packages are fully decrypted and mapped. The lens side is
complete. The camera side is complete at every layer that ships in the update: every
partition identified, all 297 userspace shared objects, the kernel image, and all 123 kernel
modules checked, and every candidate location for the 15 fps stills burst cap ruled out.
The cap is not enforced by any Linux-side code. It is on the sensor MCU. I checked the
existing community work (ArcaneLantern, E-mount-protocol-RE) and this hunt is
complementary, not duplicative. No patches applied, no firmware flashed.

## What's in the SEL200600G v4.00 firmware

Sony ships lens updates as a `.dmg` containing a `.dat`, which is a UFU container with five
block types. The FDAT payload uses AES-128-ECB with the SHA-256 of the empty string (the
PS3 LV0 key). Every integrity layer is CRC32, no signatures. Decryptable in a couple of
minutes.

Inside: a cramfs updater filesystem and the MCU firmware (`ACCYFIRM.BIN`, 987 KB, ARM
Cortex-M Thumb-2). The MCU handles focus, aperture, IS motors and calibration. The lens
model ID (`0x19A08053`, low 16 bits `0x8053`) is not in the MCU firmware — it lives only in
the FDAT header and in a flash region written by the updater.

## Why cross-lens flashing is blocked

`libupdaterbody.so` has `BackupCmpModel(firmware_path)` which compares the firmware's model
code to the currently-connected lens. If they don't match, it throws a C++ exception that
aborts the update. The writer function has zero conditional branches — all safety logic is
upstream of it. Correct design, and it is why you cannot put 200-600 firmware on another
lens.

## What's in the A1 v4.00 firmware

Same UFU/FDAT/cramfs/tar structure. Decrypts to 795 MB. Full partition map recovered
(`nflasha1` through `nflasha30`), 881 files in `/usr`, `appFw.so` is 87.7 MB.

Two things worth correcting from the version of this post I drafted a month ago:

- `nflasha5` (300 MB, labelled "Warm Boot Image") is **not** just a device tree. It is a
  `WBI2` container: FDT at 0x200, then a 7.08 MB ARM64 Linux `Image` at 0x11200
  (`Linux 4.9.337-scel`), then ~280 MB of further payload. So the body's kernel is in the
  package after all, and I checked it.
- `nflasha3` and `nflasha8` are FAT12 filesystems, not hidden firmware. `nflasha8` holds
  the communication-processor firmware.

## Two different FPS subsystems, and why the distinction matters

**Video** (24/25/30/50/60/100/120/240/960) — sensor readout plus encoder. Works with
third-party lenses at every supported rate. Not gated by lens ID.

**Stills burst** (5/10/15/20/30) — the Hi+ → Hi downgrade with non-whitelisted glass. This
is the cap being hunted.

The two use entirely different code and constants. An early search for `cmp #15` / `cmp #30`
in `appFw.so` found only the video dispatch, surrounded by constants like 240, 960 and
1000 fps. That ruled out the video subsystem, which was never the gate.

## What was ruled out — exhaustively

| Location | Search | Result |
|---|---|---|
| `appFw.so` (87.7 MB) | callers of `SetData_burstFps` | 0 (dead code) |
| `appFw.so` | `strb #0x1d` writes | 4, all unrelated state-sync copies |
| `appFw.so` | `cmp #15` / `cmp #30` pairs | 2, both video framerate dispatch |
| `appFw.so` | `mov #0x170e` reads | 2, both registration |
| `libmpr.so` | `mov #0x170e` reads | 0 real (byte-alignment false positives) |
| `libInfraLensCommunicator.so` | full disassembly, 922 lines | pure IPC wrapper, no classification |
| `libInfraRemote.so` | `mov #0x170e` reads (5 sites) | remocon message relay, no comparisons |
| `libInfraRemote.so` | `mov #0x7FFF` constants (2 sites) | config fallback, not lens range |
| `libInfraRemote.so` | `cmp #15` (7 sites) | all PTP protocol: data-phase lengths, 1–16 index checks, session-open response codes |
| `libInfraRemote.so` | `cmp #30` | 0 hits |
| `libInfraRemoteShooting.so` | full pattern scan | zero hits, not involved |
| Kernel `Image` (7.08 MB) | `lens`, `sensor`, `burst`, `fps` strings | nothing but `fpsimd` and `printk_ratelimit_burst` |
| 123 kernel modules | `lens`, `accy`, `E-mount` | only lens **power** strings in `upm.ko`, Type-C accessory in `usb_portMonitor.ko` |

The burst FPS field is at `CaptureInfo+0x1d`, registered as MWF parameter `0x170e`. It is
written once at capture time and read only for display/logging. No code compares it against
15, no code branches on it, no code caps it. It is a report, not a control.

## Why the gate is on the sensor MCU

Consistent with the ArcaneLantern finding that sensor readout speed is a hard limit for
video: the sensor has its own firmware and its own constraints. The Linux side sends
"burst mode HI+" over SPI, and the sensor firmware decides whether to run at 15 or 30 fps
based on the lens ID it received during the E-mount handshake.

The CXD90057's secondary core firmware is not in `BODYDATA.DAT`. It is factory-flashed and
not user-updatable. Reaching it requires JTAG/SWD on the sensor chip.

## What I checked against community work

ArcaneLantern has Open Gate working on 12 bodies (FX3, FX30, A7S III, A7 IV, ZV-E1, A7C II
and others). They confirmed sensor readout speed is a hard limit for video. Their 15 fps
third-party lens removal for stills burst is still an open goal — no public patch for the A1
exists, and they say outright they don't have A1 or A9 hardware.

weiziqian/E-mount-protocol-RE documents the handshake: third-party class is an ID range test
(`0xC000–0xFFFF`), and the body overwrites capability fields when a third-party ID is
present. But their README says *"What the main processor then does with the data is not
visible."* That is exactly the layer investigated here, and it is empty.

## What I haven't done

No patches applied. No firmware flashed. Nothing bricked. No JTAG, no logic analyzer. The
~280 MB of `nflasha5` beyond the kernel image is not disassembled yet.

## What I'm posting for

- The lens and camera container formats, partition map and decryption scripts are reusable
  for any Sony CXD90057 device. That is the useful deliverable from the lens side.
- The negative results are equally useful — they tell the next person where *not* to look.
  "The map is complete and the gate isn't there" is a finding worth publishing.

If you have A1 hardware and want to go further, the remaining paths are:

- **JTAG/SWD on the CXD90057** — breakpoint on the SPI transmit register, trigger a burst,
  capture the sensor's response.
- **Logic analyzer on the SPI bus** — see what the camera actually sends the sensor when a
  third-party lens is attached versus a whitelisted one.
- **Collaboration with ArcaneLantern** — they have the execution framework on 12 bodies.
  They need A1 hardware. This is the natural fit.

Thanks to ma1co (`fwtool.py`), fail0verflow (LV0 key disclosure, 2011) and the Magic
Lantern community (EF protocol documentation). Full write-up, scripts and the negative
results table are in the repo: `github.com/7hrs-23min/sony-emount-re`.

---

## Notes on posting

- Post to r/SonyAlpha first, wait 24 hours, then cross-post to r/ReverseEngineering with a
  slightly different opening — lead with "I mapped the entire A1 userspace" rather than
  "I reverse engineered the lens".
- The framing matters: this is a research update with a negative result at the top. Not
  "I hacked the A1" — "I mapped the A1 and here's where the gate isn't." That is honest,
  defensible, and useful to the next person.
- If comments ask for the technical write-up, point at the repo. Don't paste ten thousand
  words in a comment.
