# Findings thus far — Sony A1 firmware and the third-party lens 15 fps question

**Repo:** <https://github.com/7hrs-23min/sony-emount-re> — static analysis of ILCE-1 (A1)
v4.00 and SEL200600G v4.00, plus measurements on hardware.

**Status:** work in progress. This is where the investigation stands, not a final answer —
the one measurement that would confirm or kill the current explanation is listed at the end
and has not been run yet.

---

## The short version

Everyone knows the behaviour: in **AF-C**, a third-party lens drops the A1's burst from 30 fps
to 15. Everyone assumed there was a gate in the firmware — some comparison against a lens ID
that clamps the rate. That is the thing to patch.

I went looking for it across 480 MB of firmware. **It does not exist.** No comparison against
15, no rate clamp, in 297 userspace libraries, the kernel, or any of 123 kernel modules.

Then I measured the camera, and the measurements point at a mechanism that has no gate in it at
all.

| Lens | AF mode | Drive | Shutter | Result |
|---|---|---|---|---|
| third-party | AF-C | Hi+ | electronic | **9.8 fps** (51 frames / 5.09 s) |
| third-party | AF-C | Hi | electronic | **10.0 fps** (51 frames / 5.00 s) |
| third-party | AF-S | Hi+ or Hi | electronic | **faster** |
| third-party | AF-C | either | electronic | **unchanged by subject motion** |

Read that table carefully: Hi+ (which asks for 30) and Hi (which asks for 15) both deliver
**10**. A rate clamp cannot produce that. AF-S is fast and AF-C is slow with the same lens,
same shutter, same drive mode — so it is not the lens, it is the *autofocus mode*.

## What it looks like in the firmware

The AF/lens message dictionary (found in the 184 ELF imaging cores inside `nflasha5`) contains:

```
PID_SET_PRIORITY_SETUP_AF_RELEASE     0x4062
PID_SET_AF_PRIORITY_IRIS_DRIVE_MODE   0x4101
PID_SET_FOCUS_CONT_DRIVE              0x4069
PID_SET_CAPTURE_START / END           0x4038 / 0x4039
```

and the app exposes the matching user setting:

```
PRM_setting_af_c_priority_setup   0x06c7
PRM_setting_af_s_priority_setup   0x06c6
```

There is an explicit **AF-versus-release priority model**. Under AF priority, each frame in a
burst waits for focus confirmation before the shutter fires. A lens that cannot confirm focus
fast — no phase-detect feedback — costs a full focus cycle per frame, and the burst rate
becomes whatever that cycle allows.

That explains every observation without a single clamp: AF-S focuses once and fires (fast),
AF-C waits every frame (slow), a static subject is still slow (the wait is for *confirmation*),
and the drive mode is irrelevant because the wait sets the tempo. It is also why no `15` exists
anywhere — **the number is an outcome, not a constant**.

## Honest status

- **Proven:** no FPS clamp; no `15` in any code path; the rate is mode-independent.
- **Measured:** ~10 fps, AF-C specific, motion-independent, electronic shutter.
- **Hypothesis, not yet confirmed:** AF priority is the reason. The deciding test is a
  menu change I have not been able to run:
  **AF-C Priority Set → Release (or Balanced)**, then re-measure the third-party burst.
  ~30 fps means the "cap" is AF-priority behaviour, not a lens lock.
- **Still needed:** the Sony-lens control at identical settings, to prove 30 fps is reachable
  in AF-C on this body at all.

If you have an A1, a third-party lens and five minutes: that menu test is worth more than any
further disassembly, and it would settle the question.

## What is in the repo

- Container formats for both packages (UFU → FDAT → cramfs/tar), partition map with exact
  sizes, the lens model gate (`BackupCmpModel`), and a 5,322-entry parameter table where the
  row index *is* the id
- The drive-mode enum (`HI_PLUS=0xb5`, `LIMITED_HI=0xb9`, and the fact that there is **no**
  `LIMITED_HI_PLUS`)
- The caution/restriction evaluator at `0x1db68e0` and the generated settings architecture
- Field measurements with the method
- Working scripts: xref engine, caution-id mapper, parameter-id resolver, ARM64 pattern
  searchers
- Negative results, including six claims from my own earlier write-up that were wrong

Everything is analysis and tooling — no firmware, no patches, nothing flashed.

## Why this is worth posting

The useful deliverable is a negative result that saves the next person weeks: the cap is not in
the firmware, so patching firmware won't remove it. If the AF-priority hypothesis holds, the
community's framing ("someone needs to reverse-engineer a lens check and patch it") is wrong,
and the answer is a menu setting — or a firmware change to *how* AF-C waits, not *whether* a
lens is allowed.

Thanks to ma1co (fwtool.py), OlliV (fx30_fw), weiziqian (E-mount-protocol-RE), and
ArcaneLantern — their Open Gate work is what makes the platform worth poking at.
