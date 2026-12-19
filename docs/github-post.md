# Findings thus far — Sony A1 firmware and the third-party lens 15 fps question

**Status:** work in progress. This is a snapshot of an investigation, posted to be
**reviewed and argued with** — not a finished result. Several claims below are
well-supported, one is a hypothesis, and two measurements are still missing. Corrections,
counter-measurements and contradictions are exactly what this post is for.

**Repo:** <https://github.com/7hrs-23min/sony-emount-re> — static analysis of ILCE-1 (A1)
v4.00 and SEL200600G v4.00, plus measurements on hardware.

---

## What I am asking from you

- **If you have an A1 and a third-party lens:** run the two tests at the end. They take five
  minutes and each one can kill a claim below.
- **If you have done this analysis already:** tell me where I'm wrong. The repo has the
  scripts; every claim has a command behind it.
- **If you know the AF-C priority behaviour:** does "AF-C Priority Set → Release" restore the
  burst on third-party glass? That is the whole question.
- **If you have a different mechanism in mind:** I would rather be corrected here than
  quoted later.

## What we know (measured)

| Lens | AF mode | Drive | Shutter | Rate |
|---|---|---|---|---|
| third-party | AF-C | Hi+ | electronic | **9.8 fps** (51 frames / 5.09 s) |
| third-party | AF-C | Hi | electronic | **10.0 fps** (51 frames / 5.00 s) |
| third-party | AF-S | Hi+ or Hi | electronic | **faster** (qualitative) |
| third-party | AF-C | either | electronic | **unchanged by subject motion** |

Three things follow, and they are the part I am most confident about:

1. The rate is **~10 fps regardless of drive mode**. Hi+ asks for 30, Hi asks for 15; both
   deliver 10. No clamp on a drive-mode rate can do that.
2. The deciding variable is **AF mode, not the lens**: AF-S is fast, AF-C is slow, same lens,
   same shutter, same drive mode.
3. **Subject motion is irrelevant** — a static subject is just as slow. So it is not a
   reactive "wait for focus to settle" loop; it is a fixed cadence while AF-C is engaged.

Method: 5-second bursts, stopwatch, rate = (frames − 1) / elapsed. A 1-second count is
unusable here — my first attempt gave "~7 fps" and it was wrong, because first-frame latency
dominated the window.

## What the firmware says (static)

Against a background of everyone assuming a lens-ID gate, what I actually found:

- **No numeric FPS clamp anywhere.** Not in 297 userspace shared objects, not in the kernel,
  not in 123 kernel modules. No `15` compared against anything rate-related.
- **The only "15" in the lens vocabulary is a 15-point phase-AF class** —
  `PHASE_AF_15POINT_GPMA_2_6` — an autofocus capability, not a frame rate.
- **Drive mode is an enum** (`HI_PLUS=0xb5`, `HI=0xb6`, `LIMITED_HI=0xb9`, …) with pre-encoded
  limited variants and **no `LIMITED_HI_PLUS`**.
- **Parameter ids are table rows** — `.rodata:0x9c3080`, 5,322 rows, index = id. That is why
  searching for literal ids fails; they are generated.
- **The AF/lens message dictionary** in the `nflasha5` imaging payload contains
  `PID_SET_PRIORITY_SETUP_AF_RELEASE` (0x4062) and the app exposes
  `PRM_setting_af_c_priority_setup` (0x06c7).

## What I think is happening (hypothesis — please test it)

There is an explicit **AF-versus-release priority** model. Under AF priority, each frame in a
burst waits for focus confirmation before the shutter fires. A lens that cannot confirm focus
quickly costs a full focus cycle per frame, and the burst rate becomes whatever that cycle
allows.

That would explain every observation without a clamp: AF-S focuses once then fires; AF-C
waits every frame; a static subject still waits for confirmation; the drive mode is irrelevant
because the wait sets the tempo. And it explains why there is no `15` in code — the number is
an outcome, not a constant.

**But I have not been able to test it.** That is the main reason for this post.

## What would change my mind

Stated as falsifiers, so this is easy to attack:

- **If AF-C Priority = Release does not speed up the third-party burst**, the priority
  explanation is wrong.
- **If a Sony lens in AF-C also runs ~10 fps** in the same settings, everything about lens
  capability is wrong and AF-C itself is capped on this body.
- **If someone measures a clean 15 fps** on a third-party lens in AF-C, my measurements are
  wrong (wrong mode, wrong lens, wrong method) and I want to know.
- **If the 30 fps Hi+ number is reachable** with a third-party lens in some configuration I
  haven't tried, the "third-party lens limit" is not a lens limit at all.

## What is still untested

1. **Sony-lens control** — same settings, same 5-second method. Expected ~150 frames if 30 fps
   is reachable; ~51 would falsify the lens-capability thread.
2. **AF-C Priority Set → Release (or Balanced)** with the third-party lens, then re-measure.
   ~150 frames would confirm the priority explanation.

Both are menu changes and a stopwatch. I will update this post and the repo when they can be
run.

## Where I might be wrong

Being specific about the weak points, since that is what a review needs:

- **The stopwatch counts.** 51 frames / 5.09 s is 9.8 fps; the timing is human and the
  interval is short. Five seconds is enough to be confident about "~10, not ~15 or ~30", but
  not to claim 9.80.
- **"Electronic shutter"** was reported for these bursts, not verified in EXIF by me.
- **Static coverage is uneven.** ~10 % of `appFw.so` read; most other libraries string-scanned
  only; 98 binaries and `/share` untouched. "No clamp" means "none found in what was checked",
  which is a lot — but not everything.
- **The priority mechanism** is inferred from command-id vocabulary, not from a traced call
  path. It is the most likely explanation, not a proven one.

## How to contribute

- **Run a test** and post the numbers in this discussion.
- **Open an issue** — templates exist for a new candidate location, hardware collaboration,
  and decryption failures.
- **Open a PR** — corrections to offsets, sizes, or reasoning are welcome; so are new
  measurements.
- **Browse the evidence** — everything is in the repo, and every claim has a command:
  `docs/negative-results.md`, `docs/map.md`, `findings/field-measurements.md`,
  `findings/open-questions.md`, `scripts/README.md`.

## What is in the repo

Container formats for both packages (UFU → FDAT → cramfs/tar), the exact partition map, the
lens model gate, the 5,322-row parameter table, the drive-mode enum, the caution/restriction
evaluator at `0x1db68e0`, the generated settings architecture, field measurements with the
method, working tools (xref engine, caution mapper, parameter resolver, ARM64 pattern
searchers), and a record of six claims from my own earlier write-up that turned out wrong.

Everything is analysis and tooling — no firmware, no patches, nothing flashed.

Thanks to ma1co (fwtool.py), OlliV (fx30_fw), weiziqian (E-mount-protocol-RE), and
ArcaneLantern — their Open Gate work is what makes the platform worth poking at.
