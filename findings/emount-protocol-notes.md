# E-mount link notes — continuing `emount_tools`

Upstream contribution: the standalone decoder and a short version of the 60 Hz observation were
sent as [Entropy512/emount_tools#1](https://github.com/Entropy512/emount_tools/pull/1).

Starting point: [Entropy512/emount_tools](https://github.com/Entropy512/emount_tools), his
`libsigrokdecode` fork (`emount` branch, decoder `sony_emount`), and his
`sigrok-dumps` repo (`emount` branch, five A6000 init captures). The decoder there needs
sigrok-cli/PulseView; we had neither, so this work reimplements it standalone and adds one
observation his notes do not spell out.

Tools added here:

- `scripts/emount_decode.py` — decodes `.sr` captures without sigrok. Verifies checksums,
  detects the baud rate per frame from the sync byte, and can emit the exact annotation text
  `emount_plotdata.py` expects (`--sigrok`), so his plotting pipeline consumes our output.
- Everything below was measured with it on the five captures in `sigrok-dumps/emount`.

## Verified against his protocol notes

Frame format from weiziqian's [E-mount-protocol-RE](https://github.com/weiziqian/E-mount-protocol-RE):
`F0 | len u16 LE | class | seq | id | payload | ck u16 | 55`. Our decoder implements exactly
that; for the SELP1650 capture it extracts **876 frames (438 each direction)**, and
**876/876 checksums verify**. That is a good independent confirmation of both the framing and
the checksum rule (low 16 bits of the sum of the length field through the payload).

## The link runs on a 60 Hz tick

This is the part worth carrying forward. In every capture the two directions exchange on a
rock-steady **16.684 ms** period, 59.94 Hz, jitter under 10 µs:

| Capture | frames | TX `0x03` (aperture/config) | median interval |
|---|---:|---:|---:|
| a6000_ef50_viltrox_init | 832 | 205 | 16.683 ms — 59.94 Hz |
| a6000_efs24_viltrox_init | 616 | 150 | 16.684 ms — 59.94 Hz |
| a6000_sel55210_init_210 | 679 | 176 | 16.684 ms — 59.94 Hz |
| a6000_sel55210_init_55 | 373 | 94 | 16.684 ms — 59.94 Hz |
| a6000_selp1650_init | 876 | 215 | 16.684 ms — 59.94 Hz |

Per tick the body sends `0x03` + `0x04` (aperture/config), and the lens returns `0x05` + `0x06`
(status). The lens replies ~7 ms before the next body command, so the two directions are
half a tick apart, not simultaneous. Init (`0x01`…`0x10`) happens first, then the tick starts.
The 60 Hz matches his README note that `BODY_VD_LENS` pulses low at 60 Hz.

## Why the heartbeat matters to the 15 fps question

The A1's Hi+ electric-shutter ladder recovered from the firmware (option ids 848–855, see
[`brief-crosscheck.md`](brief-crosscheck.md)) is:

```
120, 60, 30, 20, 15, 10, 5 shots/sec
```

Every one of those rates except 120 is an integer division of 60:

| rate | 60 / rate | ticks per shot |
|---:|---:|---:|
| 120 | 0.5 | 2 per tick |
| 60 | 1 | 1 |
| 30 | 2 | 2 |
| 20 | 3 | 3 |
| 15 | 4 | 4 |
| **10** | **6** | **6** |
| 5 | 12 | 12 |

Our measured A1 + third-party AF-C rate was **9.8–10 fps = every 6th tick**, while Hi+ (30 fps)
is every 2nd. That is a clean quantisation: the achievable burst rate is the link tick divided
by an integer, and the integer is how many ticks the per-frame lens exchange costs.

The hypothesis this gives, which no one has tested: **a third-party lens costs more ticks per
AF exchange than a Sony lens** (the body waits for a status it does not trust/get in time), so
the burst falls from 60/2 to 60/6. It is consistent with AF-C failing while AF-S is fine (AF-S
is one exchange, not per-frame), with the rate being independent of drive mode (the tick count
is fixed), and with the rate being independent of subject motion.

Caveats, stated plainly:

- The tick was measured on an **A6000** with his init captures. The A1 may run the same
  60 Hz (it is what the `BODY_VD_LENS` 60 Hz pulse implies), but that is not proven here.
- Those captures are **init/idle**, not AF-C bursts. The per-exchange tick count is inferred
  from the ladder, not observed during a burst.

## What would test it

A logic-analyser capture of an AF-C burst on the A1, with a Sony lens and a third-party lens,
using his rig (`capture_emount.sh`). Decode with `scripts/emount_decode.py`, then count the
ticks between consecutive body `0x1D`/`0x1F` focus commands. If the third-party trace shows
the body idling whole ticks or retrying an exchange, the rate quantisation is explained.

## Lens identity — reproduced

The `0x07` identity reply in the captures matches weiziqian's field map exactly (`pl[0]` class,
`pl[1]` speed bits, `pl[2..3]` protocol version, `pl[9..10]` lens ID, u16 LE):

| Capture | `pl[0]` | version | lens ID | weiziqian's table |
|---|---|---|---|---|
| SELP1650 | 01 | 0x0120 | **0x8019** | 32793, E-mount |
| SEL55210 | 01 | 0x0135 | **0x8012** | 32786, E-mount |
| Viltrox EF-NEX II | 02 | 0x0108 | **0x004E** | 78, legacy/A-mount |

So the adapter reports `pl[0] = 02` (adapter mode — straight-to-target focus, no AF during
video) and an ID outside the E-mount and third-party blocks. That matches the independent
documentation and confirms the decoder is reading the right offsets.

## Caveats about the captures

- A6000, not A1; init only; one adapter, two Sony lenses.
- The captures contain no focus commands (`0x1D`, `0x1F`, `0x3C`, `0x22`) — they are the
  idle/status loop after init. `emount_plotdata.py`'s focus analysis needs captures that
  include those; those are not in the public dump.
- Our decoder reproduces his annotation format but not his plotting; matplotlib is not
  installed here.
