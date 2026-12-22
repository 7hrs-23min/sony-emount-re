# Open gate for the A1: the 3x3 sensor-mode swap

*2026-12-22. An A1-side consequence of the firmware map, and the port prepared for the ArcaneLantern A1 test kit.*

The A1's 3840 x 2560 open gate was being chased by making the four 4K movie modes read the full height in sensor mode 0x14 (2x2 binning).
The A1 result of 2026-11-29 made that route negative: test5 applied, then the camera restarted with "S-Ele Refresh ng", and the extra
rows never arrived. This repository's sensor-mode map gives the reason.

## Why stretching 0x14 cannot work

From `nflasha8/CPAPP-B.BIN` in the A1 4.00 update, the 44 drive modes use 13 sensor modes. Their stock geometry:

| Sensor mode | Stock use | Frame | Full 3:2? |
|---:|---|---|---|
| 0x02 | drive 0x5020 | 2880 x 1920 | **yes** (3x3 binning) |
| 0x06 | drive 0x5000 | 1440 x 960 | **yes** (6x6) |
| 0x21 | drive 0xa000 | 8640 x 5760 | **yes** (full 50 MP still) |
| 0x30-0x33 | 0xa001-0xa232 | 1440 x 960 | **yes** but 1.4 MP |
| 0x11 | 0x8000 | 2048 x 1364 | **yes** |
| 0x14 | 0x820, 0x2820, 0x8c0, 0x28c0, 0x7e0, ... | 4320 x 2430 / 3840 x 2160 / 2880 x 1620 | no |
| 0x12 | 8K, S35 | 8640 x 4860 / 5760 x 3240 | no |
| 0x17 | 0xb20, 0xaa0, ... | 2880 x 1620 / 2320 x 1306 | no |

The 4K mode 0x14 has no full-height column. Changing the register-matrix window cells changes where it reads, but not the mode's
read-out limit: the camera core still receives only the 16:9 band. Every stock movie sensor mode is 16:9; full height exists only in
still and live-view modes.

**Hardware confirmation (tester run3, 2026-11-30).** The old `test6_ladder` ran on an A1 4.00: rung 0 ran cleanly, rung 16 restarted
with `REMOTE Exception detected:irq93` and the firmware's `S-Ele Refresh ng` force exception (pc 0x42b1ba, counter 11). The saved
ladder result is `[[0, "ran"], [16, "restarted"]]`, so the mode had no more than 15 extra rows below the stock 16:9 band. The same
run's dump read the panel type bytes as rear 2 (4:3), viewfinder 2 (4:3). Those results concern the old 0x14 route, not the 3x3 mode
swap.

The correct next step is to borrow a sensor mode that is already full height. The A1 II kit v4 (2026-11-29) did exactly that: it gives
the four 4K movie modes the set-up of drive mode 0x5020 (sensor mode 0x02, 3x3 binned, full-height 2880 x 1920), then scales to
3840 x 2560. The A1 sensor tables are byte-identical to the A1 II's, so the table side of that design ports directly.

An earlier note here listed 0x30-0x33 as "fast full-resolution still modes". They are 1440 x 960; the only full-resolution 3:2 mode is
0x21 (8640 x 5760), used by the still drive modes. That remains a possible later route for a sharper or 8K open gate, but 0x02 is the
A1 II v4 route and the one ported.

## The A1 port prepared in the ArcaneLantern kit

The work is on a local branch `a1-3x3-mode-swap` of
[`ArcaneLantern/a1-open-gate-test`](https://github.com/ArcaneLantern/a1-open-gate-test) (not pushed):

- **design** `ogm2_a1_v1`: 16 sites. Matrix column map indices 2-5: column 2 -> 8. Crop, stream-0, stream-1, LC, 0x28, 0x3c,
  read-out and geometry rows from 0x5020, both timing tables, the four 3x3 picture records, and the 4K picture pairs. The stored
  drive-parameter records are the A1's own calculator's output for NTSC and PAL. 3x3 sampling, 348-byte records.
- **source** `windows/tools/modding/a1/build_og_a1_m2.py`: builds the design and its evidence from the A1 4.00 image. It uses the A1 II
  kit's design only for its 3x3 record field changes; the A1's own 3x3 record supplies the A1 body-specific bytes, all of which the
  A1 II design leaves untouched and the A1 port preserves.
- **checks**: the picture records pass `lint_split_record` and give 2888 x 1928, crop 4,4 2880 x 1920, first scaler 1:1; the stored
  records are generated, not copied; all 16 sites match the A1's stock bytes.
- **kit**: helpers M5/M6, `mode_swap_only`, `mode_swap_only_putback`, `open_gate_3x3`, `open_gate_3x3_putback` launchers,
  `a1_apply`/`a1_run` entries, and the desktop actions.

The builder's inputs are the A1 image, the A1 II CPAPP-B (for its 3x3 FHD base pair), and the A1 II kit's
`designs/ogm2_a1m2_v1.json` (for the new 4K records). No A1 II value is carried into the A1 design except through those fields.

## What is still unknown

The A1 has not run any of this. Specifically, the 23.976p timing row, the 3x3 FHD pair's image-tuning words in the 4K path, whether the
A1's older image pipeline accepts 2880 x 1920 records, and whether the camera core runs the 3x3 live-view sensor mode under a movie drive
mode are untested. The A1 II kit v4 is itself untested on a camera. The first test is `mode_swap_only` (file stays 3840 x 2160); if
clean, `open_gate_3x3` asks for the 3840 x 2560 file. A restart is harmless: the patch is memory only and a cold boot returns stock.

## Related

- [`../findings/restriction-model.md`](../findings/restriction-model.md) — the stills 15 fps investigation; no numeric clamp, the
  drive-mode enum, and the limited variants.
- [`../findings/brief-crosscheck.md`](../findings/brief-crosscheck.md) — the cross-check of the Open Gate brief against the A1 image.
- [`camera-firmware-analysis.md`](camera-firmware-analysis.md) — the package and partition map.
- The port's `E_MOUNT_FINDINGS.md` in the A1 kit: the same sensor map and the stills findings, in the kit's own words.
