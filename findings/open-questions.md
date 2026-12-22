# State of the Search

A status document, kept honest. What is proven, what has been disproven, what is still open,
and what the next person should not waste time re-doing.

Last updated after the third pass (parameter table decoded, drive-mode enum recovered).

## Proven

| Finding | Evidence |
|---|---|
| No numeric FPS clamp exists anywhere in `BODYDATA.DAT` | exhaustive pattern scans across 297 userspace objects, the kernel `Image`, 123 modules |
| `SetData_burstFps` is dead code and `0x170e` is a boolean field of the `CaptureInfo` MWF message | 0 callers, 0 imports; `ObjMsg::AddParam(0x170e, ParamStd<bool>)` at `0x2f56d3c` |
| Drive mode is an enum with pre-encoded limited variants | value registry: `HI_PLUS=0xb5`, `HI=0xb6`, `MID=0xb7`, `LOW=0xb8`, `LIMITED_HI=0xb9`, `LIMITED_MID=0xba`, `LIMITED_LOW=0xbb` |
| There is no `LIMITED_HI_PLUS` | same registry; `+3` holds for HI/MID/LOW only, and `0xb8+3` is `LIMITED_LOW` |
| The body decides drive-mode availability in userspace | dispatcher at `0x1db68e0` runs 13 restriction evaluators |
| Parameter ids are table rows (`0x9c3080`, 5,322 entries) | verified: `setting_drive_mode_limit_cont_shooting_hi_plus` = `0x40f`, and code walks `0x404..0x41e` in id order |
| The only "15" in the lens vocabulary is a 15-**point** phase-AF class | `PHASE_AF_15POINT_GPMA_2_6`, `PHASE_AF_SHIFT_INVALID`, `PHASE_AF_UNKNOWN` |

## Disproven

| Earlier claim | Why it is wrong |
|---|---|
| "The gate is on the sensor MCU" | the body has an explicit in-userspace state machine for drive-mode availability; the cap is one layer earlier |
| "`0x170e` is the burstFps parameter and controls burst rate" | it is a message field id, transported as a bool, written by nothing |
| "`nflasha5` is a device tree with no executable code" | it contains a 7,078,400-byte ARM64 Linux `Image` at `0x11200` plus further payload |
| "`libInfraLensCommunicator.so` has two exports" | 16 exported methods, all message plumbing |
| "The seven `cmp #15` sites are the last candidates" | all PTP protocol; and `cmp #30` does not exist in that library |
| "`nflasha30` is 22 MB" | 48 MiB, per `partinf.conf` |

## Open

The one question: **which input marks `Hi+` restricted.** The only individual write of
`setting_drive_mode_limit_cont_shooting_hi_plus` (`0x40f`) is at `0x22abae8`, and it is
gated on camera-mode state — including a movie frame-rate parameter — not on lens identity.
So the lens→mode edge is indirect.

The surface is now enumerated. `scripts/param_refs.py` attributes every parameter access to
a function; for `setting_drive_mode_limit_cont_shooting_hi_plus` (`0x40f`) there are exactly
**eight** functions in the whole binary:

```
0x1369574   the name-registration helper (incidental)
0x15e591c   the bulk applier — writes one value to 0x404..0x41e
0x20d2654   unread
0x22ab3fc   contains the only individual write, 0x22abae8 (mode-gated)
0x278a25c   builds a get-request for 0x40f
0x29e034c   unread
0x2aa566c   unread; also touches 0x412, the Hi+ order parameter
0x2d7b764   unread
```

Four of them also touch `setting_drive_mode_limit_cont_shooting_hi` (`0x40e`, 29 functions)
or the order parameter `0x412` (6 functions). That is the complete reading list for this
question — not 87 MB, five functions.

Two viable paths, in order of cost:

1. **Runtime observation (minutes).** Mount a third-party lens, open the drive-mode menu,
   and look at whether `Hi+` is still listed.
   - `Hi+` absent → the mode is removed; the restriction model is confirmed at the UI level
     and the remaining work is cosmetic.
   - `Hi+` present but the burst runs at 15 → there is a clamp somewhere after all, and the
     search reopens with the knowledge that it is not a literal `15`.

2. **Protocol reconstruction (days).** The settings layer is generated: parameter table →
   `ObjMsg` schema → vtable setters (`ldr x4,[x0]; blr x4`). Mapping the schema for the
   drive-mode messages would name the fields being compared and settle the question
   statically. This is a real project, not an afternoon.

## The generated-settings architecture (why the edge is hard to xref)

The three large functions that touch the drive-mode limit family are not readers or writers
of the values — they are a **reaction table**, uniformly generated:

```
0x2aaa6ec  mov  w0, #0x40e
0x2aaa6f0  movk w0, #0x2cf, lsl #16   ; token = (group 0x2cf, param 0x40e)
0x2aaa6f4  bl   0x29dd9fc             ; is this condition active?
0x2aaa6f8  tst  w0, #0xff
0x2aaa6fc  b.eq 0x2aaa714             ; no -> next param
0x2aaa700  adrp x2, #0x7c3c000
0x2aaa704  mov  w1, w19
0x2aaa708  add  x2, x2, #0xf68
0x2aaa70c  mov  w0, #0x709            ; action
0x2aaa710  bl   0x2936cdc             ; dispatch(action, ctx, arg)
```

One block per parameter, ascending, 40 bytes apart, action ids incrementing with the param
(`0x708`, `0x709`, `0x70a`, …). The same generator emits this for stills, movie and playback
contexts — hence three copies.

Consequences for anyone continuing:

- The parameter's *value* is never read here; only its change is observed. So an xref chain
  from a param id will lead into the reaction layer, not into the decision.
- The decision is upstream, in whatever writes the param (bulk applier `0x15e591c`, the
  mode-gated write at `0x22abae8`, or the defaults table at `0x20f49a0`).
- Which means: **static xref cannot connect the lens to the drive mode**, because the link is
  a value flowing through a generic message bus (`ObjMsg` → vtable setters), not a call edge.
  Following it requires modelling the message schema, or observing the camera.

This is the single most useful thing learned in the third pass: the absence of a call edge is
not an absence of the feature.

## Field observation #1 (camera, third-party lens)

Reported from an A1 with a third-party lens:

- **`Hi+` is present in the drive-mode menu, with or without a lens attached.** The mode is
  *not* removed.
- **What changes is the sound** — the burst is noticeably slower on the third-party lens.

What this settles and what it overturns:

| Claim | Status after observation |
|---|---|
| The camera removes `Hi+` from the selectable set | **falsified** — the menu offers it |
| `LIMITED_HI` substitution as the explanation | weakened: no mode change is visible to the user |
| Something slows the cadence at capture time | **new primary hypothesis** |
| A literal `15` comparison exists in any code path | still unproven, and still absent from static search |

The audible difference is the important part: a slower *sound* means the actuator cycle is
slower, not that frames are dropped invisibly. That points at the mechanism being **per-frame
mechanical or focus work**, not a rate clamp.

### Field observation #2 — the cap is AF-mode specific

- Third-party lens, **AF-C** → slower burst.
- Third-party lens, **AF-S** → faster burst.

So it is not aperture, not shutter, not the drive-mode menu: the deciding variable is the
autofocus mode. This matches the community description (15 fps in AF-C) and it means the
limit lives in the AF-C path, where the body has to drive the lens between frames.

That points at **focus cadence**, not iris cadence, as the primary hypothesis: in AF-C the
body needs per-frame lens focus updates; a lens that cannot deliver them at Sony's rate
forces the loop to wait, and the burst rate falls out of that wait. AF-S does one focus
operation and then fires, so it is unaffected.

**Fourth observation (measured):** **51 frames in 5.09 s** = 50 inter-frame intervals =
**≈9.8 fps steady state**, with the **electronic shutter** on a third-party lens in AF-C.

Electronic shutter removes the mechanical ceiling (10 fps) from the explanation, so ~9.8 fps
is a genuine limit imposed in this configuration — roughly **one third of the A1's 30 fps**.

This is the most interesting number so far, because **10 fps is the `Mid` rate** and
`LIMITED_MID` (`0xba`) is a distinct enum value. Two readings:

| Reading | What it implies |
|---|---|
| selected mode was `Hi+` (30) and it ran at ~10 | the fallback is **two** steps, to Mid, not one step to `LIMITED_HI` (15) — which contradicts the `+3` enum symmetry |
| selected mode was `Hi` (15) and it ran at ~10 | same conclusion, one step down from Hi |
| Sony lens also runs ~10 in the same settings | the limit is not lens-related at all |

**Selected mode: `Hi`** (nominal 15 fps) — so 15 → 9.8 is a **2/3 ratio**, not the two-step
fallback the `Hi+` reading would have implied. The enum story survives; the interesting part
is the ratio.

If the body pays one extra frame-time per shot for lens communication, every mode scales by
2/3: 30 → 20, 15 → 10, 10 → 6.7. The `Hi` measurement fits this exactly (15 → 9.8).

Predictions to test, 5.09 s bursts:

| Config | 2/3 rule | flat 10 cap | 1/3 |
|---|---:|---:|---:|
| third-party `Hi+` | ~100 frames | ~50 | ~50 |
| Sony `Hi` | ~76 frames | ~76 | ~76 |

**Result: `Hi+` and `Hi` both measure 51 frames in 5 s.** So the rate is a **flat ~10 fps**,
independent of the requested drive mode. The 2/3 scaling hypothesis is dead.

That is the signature of a bottleneck *downstream of the drive mode*: the mode asks for 15 or
30 and the camera delivers 10 either way. Nothing about a mode table explains that; a fixed
per-shot cost does.

### Leading hypothesis: the AF-C loop rate

Contrast-detect AF runs as a servo loop at a fixed rate, and continuous shooting in AF-C
cannot outrun the loop that has to confirm focus between frames. A lens that does not report
focal-plane phase-detection support forces AF-C onto that loop, and the burst rate becomes the
loop rate — 10 Hz.

It fits every observation, which no previous hypothesis has:

| Observation | Explained? |
|---|---|
| AF-C slow, AF-S fast | AF-S is one focus operation, no servo loop |
| Static subject just as slow | the loop runs at its rate whether or not focus moves |
| `Hi+` and `Hi` both ~10 | the loop is the bottleneck, not the mode |
| No `15` anywhere in the firmware | there is no rate to clamp; the number emerges from AF timing |
| Lens vocabulary distinguishes `LENS_AF_SUPPORTED_AF_C` / `LENS_AF_NOT_SUPPORTED_AF_C` | exactly this capability split |
| `PHASE_AF_SHIFT_INVALID`, `LensFocalPlanePhaseDetectionAFSupport` params exist | the body models phase-detect support explicitly |

Under this reading there is **no gate and no clamp** — which is precisely what 480 MB of
firmware has been saying. The 15 fps figure the community reports may be a different body's
CDAF rate, or the A1 with a lens that sits somewhere between the two AF modes.

### The one measurement that would confirm it

Sony lens, AF-C, electronic shutter, `Hi+` or `Hi`, 5 seconds:

- **~150 frames (30 fps)** → confirmed: the third-party lens costs the phase-detect path, and
  the ~10 fps is the contrast-detect loop rate.
- **~51 frames (10 fps)** → falsified: the limit is not lens-dependent, and AF-C itself is
  capped on this body.

Everything now rests on that control.

(An earlier, rougher count of ~7 frames in "one Mississippi" is consistent with this once
first-frame latency is subtracted.) Two readings, and they differ a lot:

- If ~7 fps is real, it is not a Sony drive rate at all (5/10/15/20/30) and not the 15 fps
  everyone reports. That would be a new phenomenon, and the absence of any `15` in the code
  would suddenly make sense.
- If it is ~15 fps with ~500 ms of first-frame latency, the count of a 1 s burst lands near
  7–8 and everything is consistent with the published behaviour.

Counting cannot distinguish these, because the first-frame latency is inside the measurement
window. The next measurement must come from EXIF `SubSecTime` on consecutive frames, which
gives the interval between *frames*, not frames per second.

**Third observation:** the cadence does *not* change with subject tracking — a static subject
is just as slow as a moving one. So it is not a reactive wait for focus to settle; the body is
running a **fixed, slower cadence for the whole time AF-C is selected** with that lens.

That is the signature of a *selected* interval decided once (when AF mode or lens changes),
not of a per-frame stall. Which is consistent with the drive-mode picture after all: the user
requested `Hi+`, the menu keeps showing `Hi+`, and the internal mode the capture path runs is
the limited one — the substitution just isn't reflected back to the UI.

The discriminating measurement is now: **is the limit absolute or proportional?**

- If `Hi+` in AF-C measures the same as `Hi` in AF-C (both ≈ 15), the loop has a fixed floor
  — an absolute cadence.
- If `Hi` in AF-C measures ≈ half of `Hi+` (≈ 7–8), the loop is scaling the rate — a
  proportional slowdown.

Those two outcomes imply different code: a fixed wait constant versus a rate divisor.

Prepared for the "absolute" case and already negative: a scan of every 32-bit constant
assembled by `movz`+`movk` in `appFw.so` (7,577 of them) contains **no `33333`, `66666` or
`66667`** — so the cadence is not expressed as a microsecond interval. It is either a count
in the sensor's line timebase, a divisor, or a value held in the sensor/CP layer rather than
in `appFw.so`.

### The superseded hypothesis: iris drive cadence

`PRM_lens_iris_drive_high_speed_mode_support` exists, is aperture-thresholded (its metadata
holds `F14`, `F16`, `F18`, `F19`), and a `CAUTION_ID_FACTOR_LENS_IRIS_DRIVE_HIGH_SPEED_NOT_SUPPORT_MSG`
sits in the lens caution table. If the body cannot hold or cycle the aperture quickly on a
lens that lacks high-speed iris drive, it has to stop the lens down between frames, and the
burst cadence collapses to whatever that cycle allows. No clamp required: 15 fps would simply
be how fast the mechanism can go.

This makes a falsifiable prediction, and it costs one test:

- **Wide open** on the third-party lens → cadence should be *fast* (no iris cycling).
- **Stopped down** (f/8, f/16) → cadence should *slow down*, and the sound should change with
  it.
- A Sony lens at the same apertures should stay fast, because it reports high-speed iris
  drive support.

If aperture makes no difference, the alternative is focus cadence: repeat the test in **MF**
versus **AF-C**. If MF restores the rate, the limit is the autofocus cycle, not the iris.

## Three vocabularies, one direction of flow

The package uses three parallel naming schemes, and knowing which is which prevents a lot of
wrong turns.

| Prefix | Where | Role |
|---|---|---|
| `PRM_` / `VAL_` | parameter table at `.rodata:0x9c3080`, 5,322 rows, index = id | the settings layer: current values, their domains, and their reactions |
| `BO_` | `/scenario/*.so` (519 `BO_` symbols, 426 `BO_STATE_`) | **body state exported to the media pipelines** — drive mode, burst speed, burst max, GPMA, imager size, media state |
| `CAUTION_ID_` | 16-byte-record tables in `.data.rel.ro` | user-facing warnings and restriction notices |

The `BO_` set is the interesting one for this investigation because of what it *doesn't* have:

```
BO_STATE_BURST_SPEED_HI_PLUS
BO_STATE_BURST_SPEED_HI
BO_STATE_BURST_SPEED_MID
BO_STATE_BURST_SPEED_LOW
BO_STATE_BURST_MAX_UNKNOWN
```

Only the user-facing speeds and an "unknown". No limited variants, no rate. The AVBB pipeline
is told *which speed the user selected* and *nothing about the achieved rate*. So the media
layer cannot be the source of the 10 fps, and it has no way to represent a 15 fps clamp even
if one existed.

That is consistent with the measurements: the restriction is invisible to every layer that
has a vocabulary for drive modes, because it is not a drive-mode property.

Two other symbols in the same set corroborate earlier findings: `BO_ID_GPMA` (the body exports
its GPMA phase-AF class) and `BO_ID_DRIVE_MODE`, `BO_ID_BURST_SPEED` individually exported.

## The `nflasha5` payload, examined

The ~280 MB beyond the kernel image is **184 ARM64 ELF executables** — the imaging / display /
scene cores of the warm-boot bundle, not userspace duplicates:

| Contains | Evidence |
|---|---|
| imaging wrappers | `infra_wrapper_imaging::detail::set_iris_drive(...)`, 44 hits |
| scene selection | `AUTO_SCN_SCENE_SELECTION_*` |
| memory recall | `RECALL_SHOOT_SET_DRIVE_MODE_CONT_SHOOTING_HI_PLUS` … |
| **the AF/lens message dictionary** | 594 `PID_`/`NID_`/`EID_` ids in one ELF at `0x38d3200` |
| no lens-identity logic | zero hits for `PRM_`/`CAUTION_ID_` lens strings |

### What the message dictionary says

The core at `0x38d3200` defines the commands the app sends to the imaging stack:

```
PID_SET_DRIVE_MODE                0x4008
PID_SET_CAPTURE_START             0x4038
PID_SET_CAPTURE_END               0x4039
PID_SET_FOCUS_CONT_DRIVE          0x4069
PID_SET_AF_DRIVE_SPEED            0x4021
PID_SET_AF_PRIORITY_IRIS_DRIVE_MODE 0x4101
PID_SET_IRIS_DRIVE_MODE           0x405A
PID_SET_SHUT_DRIVE_MODE           0x405B
PID_SET_PRIORITY_SETUP_AF_RELEASE 0x4062   <-- priority model
EID_REL_CAPTURE_START             0x300C
NID_CAPTURE_START_NOTIFY          0x1000
NID_CONT_COUNT_NOTIFY             0x1007
```

`PID_SET_PRIORITY_SETUP_AF_RELEASE` is the important one: the camera has an explicit
**AF-versus-release priority** model. Under AF priority, each frame in a burst waits for focus
confirmation before the shutter fires; under release priority it fires on the requested
cadence and accepts soft frames.

That is exactly the observed behaviour:

- **AF-S** — a single focus operation, then fire. No wait per frame → fast.
- **AF-C** — every frame waits for focus confirmation. With a lens that confirms slowly (no
  phase-detect feedback), each frame costs a full focus cycle → flat ~10 fps regardless of the
  drive mode, because the wait, not the mode, sets the tempo.

### The setting that should expose it

`PRM_setting_af_c_priority_setup` — id **`0x06c7`** — and its AF-S twin at `0x06c6`. A
user-facing menu item (AF-C Priority Set) that feeds `PID_SET_PRIORITY_SETUP_AF_RELEASE`.

**Test:** set AF-C priority to *Release* (or *Balanced* where offered) and re-measure. If the
third-party burst jumps to ~30 fps, the "15 fps cap" is not a lens lock at all — it is
AF-priority behaviour, and the community complaint is really "third-party lenses cannot
confirm focus fast enough under AF priority".

## Outside brief (2026-12-22)

An external brief from the open-gate project maps the same cap and answers this repo's
open question. Its structural claims verify against these files: the Hi+ electric-shutter
ladder at `0x4dd7700` (15/s is ordinal 5), option ids 848–855, the 12-cell lens-capability
grid, the order-value family, and the coprocessor strings in `nflasha8/CPAPP-B.BIN`
(`ParamCheckErr` at `0x203610`, `frate_req` at `0x20362d`). See
[`brief-crosscheck.md`](brief-crosscheck.md) for the verification and the two label
corrections.

What it changes:

- `setting_drive_mode_limit_cont_shooting_*` (`0x40a`–`0x40f`) is the **user menu**, not the
  lens gate. The gate is the `order_for_drive_mode_limit_*` family (`0x411`–`0x41c`), set by
  a rule engine from the lens-capability grid (`0xb7`/`0xb8`).
- The 15/s tier is a **first-class registered rung** on every body — the number is a
  selection, not a clamp.
- Discrepancy: the brief predicts limited → 15 fps; measurement here was ~10 fps. See the
  confounder list in the cross-check (Cont. Shooting Speed menu, Aperture Drive in AF, RAW
  compression) before trusting the 10.

## Traps for the next person

- **Two id registries, same numbering.** Row `0xb9` is `exposure_mode_digital_zoom` in the
  parameter table and `DRIVE_MODE_CONT_SHOOTING_LIMITED_HI` in the value registry. Decide
  the namespace from the callee, not the number. See
  [`../docs/methodology.md`](../docs/methodology.md#5b-two-id-spaces-that-look-identical--the-trap-that-wasted-the-most-time).
- **`mov w2, #imm` is often a source line number** in Sony's log macros
  (`bl 0x3081520; bl printf`). Roughly 40% of small-constant hits are line numbers.
- **`0xb9` is reused across unrelated subsystems** — AE-lock state among them (`0x1d9c594`
  stores `0xb9` next to `PRM_toggle_aelock_mode`). Constant-only identification does not work.
- **`adrp+mov+add` addressing** defeats simple adrp+add xref patterns; `xref.py --slots`
  handles the relocation case but not the three-instruction form.
- The `.rodata` byte run `0f 0a 05 14 0f` (15, 10, 5, 20, 15) at `0x39b1b5f` looks like the
  rate ladder and is referenced by **nothing** in `.text`. It is a tantalising dead end.

## What would change the conclusion

Any of these, in order of strength:

1. A drive-mode menu that lists `Hi+` with a third-party lens attached while the burst runs
   at 15 fps (restores the clamp hypothesis, but somewhere other than a literal 15).
2. A `0xb9` write reached from a lens-state comparison, traced end to end.
3. An SPI capture showing the body instructing a 15 fps readout mode rather than selecting a
   different mode value.
