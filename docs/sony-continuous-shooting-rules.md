# Sony's published rules for continuous-shooting rate

The Dyxum thread links to Sony's own "Continuous Shooting" support pages. Those pages are the
manufacturer's specification of the very behaviour this repository has been measuring, and
they explain the 10 fps measurement better than any firmware trace has.

## ILCE-1 (A1)

<https://support.d-imaging.sony.co.jp/support/ilc/products/ilce1/continuousshooting/en/index.html>

AF-C, the rate depends on the shutter type:

| Drive | Mechanical | Electronic / Auto |
|---|---:|---:|
| Hi+ | 10 | **30** |
| Hi | 8 | **20** |
| Mid | 6 | **15** |
| Lo | 3 | 5 |

AF-S/DMF/MF, electronic: 30 / 20 / 15 / 5 (same table, focus does not track).

### Which lenses get which rate

- **30 fps** — "compatible lenses" list (~55 models: GM/G primes, the tele zooms, etc.)
- **20 fps** — a short list (SEL50F14Z, SEL50F18F, SEL50M28, SEL85F14GM)
- "With the exception of the SEL16F28 lens, **lenses other than the compatible ones listed
  above are capable of continuously shooting 15 images per second at maximum in AF-C Mode.**"

So **15 fps is the published floor for any lens not on the high-speed lists** — a third-party
lens falls in that category. That matches the community's "15 fps" figure and matches the
Open Gate brief's rule selecting the 15/s tier (tier id 853).

### What drags it lower

The footnotes name several factors, and they matter because our third-party measurement was
**10 fps, not 15**:

- **Aperture Drive in AF = Focus Priority**, combined with Priority Set in AF-C:
  - with `Priority Set in AF-C = Release`: speed slows when the aperture is **> F22**;
  - with `Priority Set in AF-C = AF` or `Balanced Emphasis`: slows when aperture is **> F13**.
- The page's hint: "The continuous shooting speed may become slower depending on conditions
  such as the surrounding brightness... can be maintained by setting **Priority Set in AF-C to
  Release**."
- **Uncompressed / lossless-compressed RAW** caps the rate at 20 (affects 30 → 20 only).
- Aperture > F22: focus stops tracking.
- Lens firmware versions: several lenses need a specific firmware to reach the 30/20 list
  (footnotes *5/*6/*8-1).
- A few lenses are excluded from tracking entirely (SEL16F28).

So a third-party measurement of 10 fps instead of the published 15 is **expected if one of the
settings conditions above is in effect** — most plausibly Aperture Drive in AF and Priority Set
in AF-C, or a stopped-down aperture. That is a settings question, not a firmware one.

## The A9 page for comparison

<https://support.d-imaging.sony.co.jp/support/ilc/products/ilce9/continuousshooting/en/index.html>

A9: Hi 20 electronic / 5 mechanical, Mid 10 / 5, Lo 5 / 2.5. Same footnote structure, F16
boundaries instead of F22/F13, and the same "other lenses = 15 fps" sentence. The pattern is
Sony-wide: the lens sets the ceiling, and the settings knock it down.

## What this changes in the investigation

- The official 15 fps floor is consistent with the Open Gate brief's capability→tier rule.
- **The 10 fps measurement is not evidence of a separate mechanism** — it is what the A1 does
  below the floor when Priority Set in AF-C / Aperture Drive in AF / aperture conditions kick in.
- The next test is now precise: set `Aperture Drive in AF = Standard`, `Priority Set in AF-C =
  Release`, wide open, electronic shutter, third-party lens, 5 s burst. Expect **~15 fps** if the
  settings explanation is right; still ~10 would mean something else.
