# The Restriction Evaluator — Reading the Decision Table

Follow-up to [`restriction-model.md`](restriction-model.md). That document argued the
behaviour is a drive-mode restriction rather than an FPS clamp; this one shows what the
evaluator actually looks like, with the guard conditions read out of the code.

All addresses are `appFw.so` v4.00. Reproduce any line with:

```bash
python3 scripts/caution_map.py appFw.so --around 0x1db0290 --context 12
```

## Structure

A single dispatcher re-evaluates every restriction on state change:

```
0x1db68e0  stp   x29, x30, [sp, #-0x20]!
0x1db68f0  bl    0x1db079c        ; domain evaluator
0x1db68f8  bl    0x1dadb3c
0x1db6900  bl    0x1dadd88
0x1db6908  bl    0x1dafb24        ; <- the big one: 116 cautions
0x1db6910  bl    0x1db0c80
0x1db6918  bl    0x1db4f4c
0x1db6920  bl    0x1db46b8
0x1db6928  bl    0x1db65a8
0x1db6930  bl    0x1db56e4
0x1db6938  bl    0x1db170c
0x1db6940  bl    0x1db5aec
0x1db6948  bl    0x1db3e0c
0x1db6950  bl    0x1db5ba0
```

Each evaluator raises or clears cautions through one helper:

```
mov  x0, x19        ; context object
mov  w2, #0         ; flag
mov  w1, #<id>      ; caution id
bl   0x1dacff4      ; raise/clear
```

`scripts/caution_map.py` resolves `<id>` through the sequential table, so the disassembly
reads as sentences. There is no return value and no call to any FPS setter: the evaluator's
entire output is caution state.

## The lens block, annotated

`0x1db01ac` – `0x1db02b4`, condensed:

```
; --- iris / lens-status cautions: only when w25 > 2
0x1db01ac  cmp  w25, #2
0x1db01b0  b.ls 0x1db021c
0x1db01bc  raise 0xa1  CAM_LENS_BREATHING_COMP_NOT_SUPPORT_MSG
0x1db01cc  raise 0xa2  CAM_INTERNAL_LENS_ZOOM_STATUS_POWER_MSG
0x1db01dc  raise 0xa3  CAM_LENS_RETRACTED_STATUS_IN_MSG

0x1db01e4  cmp  w27, #1
0x1db01e8  b.eq 0x1db021c
0x1db01f4  raise 0xa4  LENS_IRIS_RING_MANUAL
0x1db0204  raise 0xa5  LENS_IRIS_FIXED
0x1db0214  raise 0xa6  LENS_IRIS_DRIVE_HIGH_SPEED_ATTACHED_GPMA_MSG

; --- phase-shift family: only when w28 == 0
0x1db021c  cbnz w28, 0x1db0280
0x1db0228  raise 0x93  CAM_LENS_PHASE_SHIFT_OTHER_MSG
0x1db0238  raise 0x94  CAM_LENS_GPMA_1_3_MSG
0x1db0248  raise 0x95  CAM_LENS_FUNCTION_RING_NOT_SUPPORT_MSG
0x1db0258  raise 0x96  CAM_LENS_FUNCTION_SHADING_AUTO_LOW_NOT_SUPPORT_MSG
0x1db0268  raise 0x98  CAM_SET_EXC_LENS_FOCAL_PLANE_PHASE_DETECTION_...
0x1db0278  raise 0x97  CAM_LENS_AF_SYSTEM_PHASE_DETECTION_AF_MSG

; --- the 15: only when w26 == 0
0x1db0280  cbnz w26, 0x1db02b4
0x1db028c  raise 0x91  CAM_LENS_PHASE_SHIFT_15_MSG
0x1db029c  raise 0x90  CAM_LENS_AF_AREA_CENTER_ONLY_EXC_CONF_LENS_CHANGEABLE_EMOUNT_MSG
0x1db02ac  raise 0x92  CAM_LENS_PHASE_SHIFT_NA_MSG
```

## Where the guards come from

Both flags are computed once, higher in the same function, from two fields of the context
object (`x24 = ctx + 0x33000`, `x23 = ctx + 0x3b000`):

```
0x1db0100  ldr  w0, [x24, #0xb60]
0x1db0108  cmp  w0, #0
0x1db010c  cset w1, eq            ; w1 = (v == 0)
0x1db0110  cmp  w0, #9
0x1db0114  ldr  w0, [x23, #0xd58]
0x1db0118  cset w28, eq           ; w28 = (v == 9)
0x1db0120  orr  w28, w1, w28      ; w28 = (v == 0) || (v == 9)

0x1db00fc  mov  w26, #1
0x1db0124  cmp  w0, w26           ; is [x23+0xd58] == 1 ?
0x1db0128  b.ne 0x1db013c         ; no  -> w26 stays 1 (suppress)
0x1db012c  ldr  w0, [x23, #0xc58]
0x1db0130  sub  w0, w0, #2
0x1db0134  cmp  w0, #2
0x1db0138  cset w26, hi           ; w26 = ([x23+0xc58] - 2) > 2
```

So, in C:

```c
w28 = (state->lens[0xb60] == 0) || (state->lens[0xb60] == 9);
w26 = (state->lens[0xd58] != 1) || (state->lens[0xc58] > 4);

if (!w28) raise(PHASE_SHIFT_OTHER, GPMA_1_3, FUNCTION_RING, SHADING, ...);
if (!w26) raise(PHASE_SHIFT_15, AF_AREA_CENTER_ONLY, PHASE_SHIFT_NA);
```

* `PHASE_SHIFT_15` appears exactly when the lens reports `[+0xd58] == 1` **and**
  `[+0xc58] <= 4`.
* `[+0xb60]` is a small enum in which `9` behaves like `0` — a likely "unknown / no lens"
  sentinel.

Both fields are lens-state fields, and `0x1db0124`–`0x1db0138` is the only place in the
function that sets `w26`. That is the complete guard chain for the only "15" the lens
vocabulary contains — and that 15 is a phase-AF point count, not a frame rate (see below).

## What the numbers most likely are — and what they are not

`[+0xc58] <= 4` is a bounded value and `[+0xd58] == 1` is a flag. It is tempting to read
them as "lens capability class" and "lens type", and an earlier revision of this document
did exactly that. **That reading is not supported.**

The context object is a large state buffer accessed in fixed sections — `ctx+0x33000`,
`ctx+0x34000`, `ctx+0x3b000`, `ctx+0x3e000`, `ctx+0x3f000` — each holding hundreds of slots
(the evaluator alone touches offsets `0x298`, `0x420`, `0x440`, `0x4a0`, `0x858`, `0x878`,
`0x898`, `0x8b8`, `0x8d8`, `0x8f8`, `0x918`, `0xba8`, `0xb60`, `0xbf0`, `0xc58`, `0xce0`,
`0xd58`, `0xd20`, `0xe08`, `0xe38`, `0xe98`, …). These are cached parameter values and
camera state, not a hand-built lens record. Naming `[+0xd58]` a "lens type" is guesswork.

What *is* proved is the shape: a bounded, table-free comparison on two cached state slots,
with no FPS value anywhere in the chain, and the caution text as the only output.

The way to name those slots is not more guessing — it is to find which parameter writes them
(`scripts/xref.py` plus a store-offset scan), or to observe the camera and correlate.

## Why this strengthens the restriction model

- The output of the evaluator is caution state, not a rate. There is no `Set(burstFps)`,
  no write to `CaptureInfo+0x1d`, and no call into the dataflow layer from this function.
- The same evaluator raises the drive-mode cautions (`0x0cf`–`0x0d3`, including
  `CAM_SET_DRIVE_MODE_SPEED_PRIORITY_CONT_MSG` and `CAM_SET_DRIVE_MODE_SINGLE_SELF_MSG`)
  from the same state pass, which is consistent with drive-mode availability and lens
  cautions being computed together.
- The camera's own words for the situation are "phase shift 15", "phase shift NA",
  "AF area center only" — descriptions of a *lens capability state*, not of a frame-rate
  variable. There is now no "15 fps" anywhere in the lens vocabulary at all.

## Next

The remaining edge is factor → drive-mode order.

**Correction:** `0x1daf3f8` is *not* a factor table. It is a precondition/assertion helper —
it formats a message with `printf` and a source line (1503 at `0x1daf44c`, 1482 at
`0x1daf4b8`), selects a check by its `w1` argument, and returns a byte. The evaluator calls
it three times with index 0/1 to ask "is this state self-consistent" before raising a group
of cautions. There is no index→flag table to decode.

So the open items are:

1. **Name the two slots.** `[ctx+0x3b000+0xd58]` and `[…+0xc58]` are written somewhere;
   a store-offset scan gives ~10 candidate writers for each, and narrowing them needs the
   consumer chain, not another guess.
2. **Find the writer of `order_for_drive_mode_limit_cont_shooting_hi_plus`** — the parameter
   that actually removes Hi+ from the selectable set.
3. **The runtime check stays cheapest**: with a third-party lens mounted, does the drive-mode
   menu still offer Hi+? If it disappears, the restriction model is confirmed at the UI level
   and the rest is bookkeeping.

## Correction to earlier notes

The earlier hypothesis that the 15 fps cap is enforced by the sensor MCU is **not
supported by this evidence**. The body has an explicit, per-lens, in-userspace state
machine that decides which drive modes are offered, and 15 is the rate of the fallback
mode. The sensor may still impose a readout ceiling, but the *observed* behaviour is
explained one layer earlier, in code we can read.
