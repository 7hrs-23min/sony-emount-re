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

## Cross-check against LexOptical's traffic samples

[LexOptical/E-Mount](https://github.com/LexOptical/E-Mount) (Arduino lens emulator + protocol
doc) and its companion [E-Mount-Traffic-Samples](https://github.com/LexOptical/E-Mount-Traffic-Samples)
give a second, independent capture set: **NEX-7**, 2015-16 era, with a Sony 28-70, a Sony/Zeiss
55/1.8, a Zeiss 28/2.8 and a manual Voigtlander 15/4.5. The tick is the same on all of them:

| sample | msgs | median interval (TX 0x03) |
|---|---:|---:|
| nex7-sony-28-70mm-at-70mm | 451 | 16.683 ms (59.9 Hz) |
| nex7-sony-55mm-init | 1132 | 16.684 ms |
| nex7-voigtlander-15mm-4.5-30cm-to-inf | 2157 | 16.683 ms |
| nex7-voigtlander-15mm-closing-aperture | 1858 | 16.683 ms |
| nex7-zeiss-28mm-at-2.8-init | 266 | 16.683 ms |
| nex7-zeiss-28mm-at-2.8-mid | 301 | 16.683 ms |

So the 60 Hz tick is **not an A6000 quirk** — it holds on a second body, through a third-party
manual lens, over two different eras of Sony glass. That strengthens the 60/n ladder hypothesis
(30 = 2 ticks, 20 = 3, 15 = 4, 10 = 6, 5 = 12) without proving it: still no A1 burst capture.

Two things from LexOptical's protocol doc
([link](https://docs.google.com/document/d/1iw54nzrF0bzQgLINpcP9F8Odd0N5cd7LjlwCDPTNZK0/edit))
matter:

- The 60 Hz pulse is **region-dependent**: "60 Hz. It is reported in some regions this may
  also run at 50 Hz." If true, the drive-rate quantisation should follow the local tick — a
  testable prediction for a PAL-region body (25 = 50/2, 12.5 = 50/4, ...).
- Their message 0x06 "Limit Flags" are **focus travel limits** (Focus Max / Focus Min), not
  drive-mode limits. Same word, different thing — not to be confused with
  `setting_drive_mode_limit_*`.

Their **lens emulator** is the more concrete asset. It is a working Arduino implementation of
the lens side with fixed init templates (0x01, 0x07, 0x08, 0x0B, ...), a 0x05/0x06 generator,
and a lens ID in the third-party range (`0x07` payload: class `01`, protocol version `0x0160`,
ID `0xC730`). That is exactly the platform you would use to test the capability-grid
hypothesis under control: synthesise a lens that reports one capability cell and see which
drive-mode tier the body offers. Caveats: NEX-7 era, 750 kbaud only, missing the newer
message IDs (0x3D/0x3F) a current body asks for.

## The Dyxum thread (2016–2026)

The primary historical record: Entropy512's
["E-mount electronic protocol reverse engineering"](https://www.dyxum.com/dforum/emount-electronic-protocol-reverse-engineering_topic119522_page1.html)
thread, opened May 2016 and still alive (its last page has weiziqian announcing
E-mount-protocol-RE, Oct 2026). Useful bits not repeated elsewhere:

- **The 60 Hz loop behaves like the AF loop.** A 2019 post shows the 60 Hz command/response loop
  being *paused* on a shutter press (`0x0A` then `0x0B` exchanges) and resumed afterwards. That
  gives a per-shot protocol cost and is one candidate for the burst ladder's tick count.
- **AF-C drives absolute positioning (`0x1D`).** "Mode 0x0000 — first two bytes are absolute
  position ... pretty much the sole AF command for EA3 ... rare to see anything else when a
  native lens is in AF-C." The other `0x1D` modes are relative moves used by CDAF. So in AF-C a
  lens gets a position target every cycle; whether it can execute it in one 60 Hz tick is
  exactly our question.
- **Newer fast lenses add new messages.** In 2019 they found SEL24105G + A7M3 (24-105G is one of
  the "20 fps" lenses) "uses a whole PILE of new messages, and frequently sets the message type
  to 3" — i.e. high-speed capability may be negotiated via new messages, not just a lens ID
  table. This is the most interesting pointer for the FPS question in the thread.
- **Lens debug UART.** Leegong decoded a debug interface inside SEL55210 firmware (AD, GPIO, RAM,
  syslog). Not relevant to rate, but it is a route into lens firmware internals.
- **Message-size tables from the laea firmware** (Leegong: B2L/L2B lengths per message id) and
  the 2017 `0x1D` mode analysis (`0x0000` absolute, `0x3cff`/`0x0400` relative).
- **Aperture encoding** — stops/256, f/1.0 = 16 stops; the "focus distance" field in `0x05` is
  about `100 * sqrt(focal length)` at infinity.

Not useful: the thread has essentially no coverage of the 15 fps lens cap itself — its only
related lines are "the 24-105G is one of the newer 20 FPS lenses" and pointers to Sony's
compatibility lists. Those lists, fetched from Sony, are collected in
[`../docs/sony-continuous-shooting-rules.md`](../docs/sony-continuous-shooting-rules.md).

PDF set supplied: pages 1–8 and 10–15; page 9 is missing and the live site returns 403 to a
fetcher, so that one page was not read.

## LexOptical's protocol document (the supplied `.docx`)

It is the same document as their public Google Doc — no conflict with it, and the tables are
cleaner. What it contains that is worth having here:

**The main loop** — "Two message slots in each direction run at 60 Hz":

```
Lens->Body: 0x05 (aperture/focus status)
Lens->Body: 0x06 (focus position status)
Body->Lens: 0x03 (aperture / camera state)
Body->Lens: 0x04 (focus / other records)
```

This is the same four-frame cycle weiziqian documents, and it is what we measured at 16.68 ms.
The doc also notes the 60 Hz pulse "may run at 50 Hz in some regions".

**A minimal init for a manual lens.** Voigtlander 15mm on a NEX-7, 750 kbaud only, no speed
negotiation, and it skips 0x01/0x07/0x08 entirely:

```
0x0B, 0x09, 0x0D, 0x10, 0x0A   (body, with matching lens replies)
```

That is the shortest valid handshake in the document and the natural starting point for a
synthetic lens. Shutdown is the inverse: 0x0A pair, then 0x16 pair.

**Message definitions** (its numbering, NEX-7-era): `0x03` aperture/camera state, `0x05`
aperture + focus status (focus position, aperture in stops/256 with 0x4AB darkest, moving flag,
targets echoing 0x03 bytes 21–22), `0x06` focus position status, `0x0C` baud switch
(`0x02` sent, `0x01` returned), `0x1C` stop AF, `0x1D` absolute/relative move, `0x1F` AF hunt,
`0x22` absolute move, `0x2F` echo, `0x3C` move at speed.

**"Limit flags"** are the focus travel limits (Focus Max / Focus Min), not frame-rate limits —
same caveat as above.

What it does not contain: any of the modern AF records (weiziqian's `0x04` record set), any
burst-rate or drive-mode field, and no lens-ID or capability-bitmap layout (the `0x01`/`0x07`
payloads are cross-referenced by weiziqian's docs, not this one).

## LexOptical's open PR #4: a body emulator

[LexOptical/E-Mount#4](https://github.com/LexOptical/E-Mount/pull/4) (open since Mar 2026,
unmerged) adds the mirror image of the LensEmulator:

- **`BodyEmulator/`** drives a real lens: generates the BODY_VD_LENS pulse with an
  `IntervalTimer` (`VD_FREQUENCY_HZ 60`), runs the init sequence, sends periodic `0x04` queries
  and optional `0x03` AF/aperture commands (`requestAF(position)`); timestamps every message
  with `micros()`.
- **`LISTEN_ONLY`** mode sniffs real body↔lens traffic (a Teensy in the middle) — the same role
  as Entropy512's logic-analyser rig, but cheaper.
- Fixes for the speed-change pin reassignment (issue #3) and pin wiring (issue #1).

Why it matters for the rate question: this is the first piece of equipment described here that
can put the *lens* under test without a camera. Issuing an AF move at a controlled 60 Hz cadence
and timing the lens's response would show directly how many 60 Hz ticks a given lens needs per
AF exchange — the quantity the 60/n ladder hypothesis says decides the burst rate. Caveat: it
uses the 2016-era `0x03` fields (bytes 21/22) for the AF target, not the modern `0x04` focus
records, so it would need the newer records added for a meaningful A1/third-party-lens test.

## The 50 Hz tick — field confirmation

[Issue #2](https://github.com/LexOptical/E-Mount/issues/2) (closed, Oct 2024): a user reports
"a 50 Hz pulse instead of 60 Hz" on a **EU model**. That turns the 60/50 Hz regional note from a
docs remark into an observed fact. It matters because the drive-rate ladder is 60/n on a
60 Hz body; a 50 Hz-tick body should quantise to 50/n instead (25 = 50/2, 12.5 = 50/4), which
is a clean prediction to test by changing the region setting.

## Caveats about the captures

- A6000, not A1; init only; one adapter, two Sony lenses.
- The captures contain no focus commands (`0x1D`, `0x1F`, `0x3C`, `0x22`) — they are the
  idle/status loop after init. `emount_plotdata.py`'s focus analysis needs captures that
  include those; those are not in the public dump.
- Our decoder reproduces his annotation format but not his plotting; matplotlib is not
  installed here.
