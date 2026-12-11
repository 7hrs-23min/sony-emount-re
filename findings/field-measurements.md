# Field Measurements

The empirical half of this investigation. Every number here was observed on hardware, not
inferred from firmware — which makes it more reliable than anything in
[`fps-investigation.md`](fps-investigation.md).

Body: ILCE-1 (A1), firmware 4.00. Lens: a third-party E-mount lens, plus Sony glass as a
control where noted.

## Method

Bursts timed with a stopwatch: press, count 5 seconds, release. Frame count from the card.
Rate = (frames − 1) / elapsed, so the first frame does not inflate the quotient.

This matters: a naive "frames in one second" count conflates first-frame latency with the
steady-state rate. An early attempt at exactly that measured "~7 frames in one Mississippi"
and was unusable — the same burst measured properly came out at 9.8 fps.

## Data

| # | Lens | AF mode | Drive | Shutter | Frames | Elapsed | Rate | Notes |
|---|---|---|---:|---|---:|---:|---:|---|
| 1 | third-party | AF-C | Hi+ | electronic | 51 | 5.09 s | **9.8 fps** | same as #2 |
| 2 | third-party | AF-C | Hi | electronic | 51 | 5.00 s | **~10.0 fps** | same as #1 |
| 3 | third-party | AF-S | Hi+/Hi | electronic | — | — | "faster" | qualitative, not framed |
| 4 | third-party | AF-C | Hi+/Hi | electronic | — | — | unchanged by subject motion | static subject is equally slow |
| 5 | **Sony** | AF-C | Hi+ | electronic | *pending* | | | the control |

## What the data rules out

| Hypothesis | Killed by |
|---|---|
| The camera removes `Hi+` from the menu | observation: `Hi+` is present with and without a lens |
| The mechanical shutter ceiling explains it | measurement #1 used the electronic shutter |
| A proportional per-shot cost (2/3 rule) | #1 and #2 both land at ~10 fps; 30 → 10 and 15 → 10 cannot be one ratio |
| The rate is the requested drive mode's rate | #1 and #2 are identical across a 2× difference in request |
| Reactive focus hunting | #4: a static subject is just as slow |
| Iris / aperture cadence | #3: changing AF mode alone changes the rate, with no aperture change |

## What the data establishes

1. **The restriction is AF-C specific.** AF-S is fast, AF-C is slow, same lens, same shutter,
   same drive mode.
2. **The rate is ~10 fps regardless of drive mode.** Requesting 30 or 15 both yield 10. So the
   limiter is downstream of drive-mode selection and is not a mode rate.
3. **The rate does not depend on subject motion**, so it is not a feedback loop waiting for
   focus to settle — it is a fixed cadence while AF-C is engaged.
4. **There is no `15` anywhere in 480 MB of firmware**, and no numeric FPS clamp in any code
   path. The measured ~10 is not a value the software appears to store.

## The leading explanation

AF-C with a lens that does not report focal-plane phase-detection support runs a
contrast-detect servo loop at a fixed cadence, and continuous shooting cannot outrun the loop
that confirms focus between frames. The firmware already contains the vocabulary for that
split — `LENS_AF_SUPPORTED_AF_C` vs `LENS_AF_NOT_SUPPORTED_AF_C`,
`LensFocalPlanePhaseDetectionAFSupport`, `PHASE_AF_SHIFT_INVALID` — so the capability is
modelled explicitly, even though no rate is.

Under this reading there is **no gate and no clamp**. The number falls out of autofocus
timing, which is why four passes of static analysis kept finding nothing: there is nothing to
find.

## The one measurement that decides it

Sony lens, AF-C, electronic shutter, 5 seconds:

- **~150 frames (30 fps)** → confirmed. The third-party lens costs the phase-detect path, and
  ~10 fps is the contrast-detect loop rate.
- **~51 frames (10 fps)** → falsified. The limit is not lens-dependent and AF-C itself is
  capped on this body; the entire lens-capability line of reasoning collapses and the next
  question is what AF-C does differently regardless of glass.

Until that number exists, everything above is a well-supported hypothesis, not a finding.

## Reproducing the measurement

1. Electronic shutter, AF-C, wide open, one drive mode at a time.
2. 5-second burst with a stopwatch; do not trust a 1-second count.
3. Rate = (frames − 1) / elapsed seconds.
4. Repeat each configuration twice — the first burst of a session is often the slow one.
