# Cross-check: the Open Gate brief on the 15 fps cap

An outside brief ("Lens-limited burst rate — a firmware map for the open gate project",
Alpha 1 4.00) was shared on 2026-12-22. This document verifies its claims against the
`appFw.so` / `nflasha8` copies in this repo, records where it corrects earlier notes here,
and notes the one place where it disagrees with field measurement.

Short verdict: **the structural claims verify exactly** — addresses, table layout, ids and
strings all land. Two labels are off. The model is compatible with everything this repo
found, and it answers the question this repo had left open ("who marks Hi+ limited").

## Verified independently

### The Hi+ electric-shutter ladder

`0x4dd7700`, 16-byte records `{char *name, u32 ordinal, u32 tail}`, ascending ordinals:

| Address | Ordinal | Name | Tail |
|---|---:|---|---:|
| `0x4dd7700` | 1 | `HI_PLUS_IN_ELECTRIC_SHUTTER_120SHOTS_SEC` | 0x28 |
| `0x4dd7710` | 2 | `HI_PLUS_IN_ELECTRIC_SHUTTER_60SHOTS_SEC` | 0x28 |
| `0x4dd7720` | 3 | `HI_PLUS_IN_ELECTRIC_SHUTTER_30SHOTS_SEC` | 0x28 |
| `0x4dd7730` | 4 | `HI_PLUS_IN_ELECTRIC_SHUTTER_20SHOTS_SEC` | 0x28 |
| **`0x4dd7740`** | **5** | **`HI_PLUS_IN_ELECTRIC_SHUTTER_15SHOTS_SEC`** | 0x28 |
| `0x4dd7750` | 6 | `HI_PLUS_IN_ELECTRIC_SHUTTER_10SHOTS_SEC` | 0x27 |
| `0x4dd7760` | 0 | `HI_PLUS_IN_ELECTRIC_SHUTTER_5SHOTS_SEC` | 0x14 |

The brief's "the 15/s pointer sits in a different read-only region" is confirmed: that
`0x4dd7740` pointer is `0x45fcae2` while the others point into `0x3093xxx`. Two identical
`HI_PLUS_IN_ELECTRIC_SHUTTER_15SHOTS_SEC` strings exist — one at `0x3093a06` (prefixed
`PLUS_HI_…` in that region) and the one the ladder uses. The 15/s rung really is an
odd-man-out insertion.

### Option ids 848–855

Registration function `0x1374ee8`–`0x1375070`, `mov w0, #id` before each name:

| Id | Dec | Name at registration |
|---:|---:|---|
| 848 | `0x350` | `DRIVE_MODE_LIMIT_DRO_BRACKET` |
| 849 | `0x351` | (120/s) |
| … | | |
| 855 | `0x357` | `HI_PLUS_IN_ELECTRIC_SHUTTER_5SHOTS_SEC` |

Ids 848 and 855 fall exactly where the brief says. The table's 5/s entry is both the
ordinal-0 terminator and a registered option — the two are separate structures.

### The lens-capability grid

`VAL_HAITA_Lens_Information_Contrast_AF_Focal_Plane_TYPE_{MOUNT,NONE}_AF_{SUPPORTED,NOT_SUPPORTED}_DETECTION_AF_{SUPPORTED,NOT_SUPPORTED,NA}`
— all 12 cells exist. Parameter rows are `0xb7` / `0xb8` in the parameter table
(`…LensFocalPlanePhaseDetectionAFSupport_LensContrastAFSupport_lens_information`). Confirms
"no third-party flag: a GPMA lens lands in an incomplete cell."

### The order-value family

At `0x4d4a9e0` there is a pointer table (8-byte entries) into the value-name strings,
including the exact family the brief cites:

```
…ORDER_FOR_CONT_SHOOTING_HI_PLUS_LIMITED_CONT_SHOOTING_HI_NON_LIMITED
…ORDER_FOR_CONT_SHOOTING_HI_PLUS_LIMITED_CONT_SHOOTING_MID_NON_LIMITED
…ORDER_FOR_CONT_SHOOTING_HI_PLUS_LIMITED_CONT_SHOOTING_LOW_NON_LIMITED
…HI_PLUS_…_INVALID
```

### The coprocessor strings

In `nflasha8` → `CPAPP-B.BIN` (the communications/coprocessor firmware, 16.7 MB):

| String | Offset | Brief |
|---|---:|---|
| `…FW: LiroSeq ParamCheckErr@…` (format string starts here) | `0x203610` | `0x203610` |
| `frate_req` | `0x20362d` | `0x20362d` |
| `customFps_Elec_HiPlus` | `0xd143f8` | — |

The brief's addresses are exact once that file is isolated. It also means "coprocessor"
in the brief = `nflasha8`, not the imaging payload `nflasha5`.

## Corrections to the brief's labels

1. **`0x4d2e900` is not the "lens-capability parameter slot".** It is a parameter
   *name-pointer* table, and the entry at `0x4d2e950` is the pointer to
   `PRM_setting_drive_mode_limit_cont_shooting_hi_plus` — the user-facing limit setting,
   not lens capability. The lens capability rows are `0xb7`/`0xb8`. The brief's own §7 calls
   these params "the drive-mode-limit user menu", so this is a label slip, not a wrong
   address.
2. **`0x4d4a9e0` holds name pointers, not values.** It is the value-name table for the
   order family; the values themselves are computed at run time. This matters for a live
   diff: comparing the string-pointer table shows nothing, you need the resolved value slot.

## Where it disagrees with the field measurement

The brief's chain predicts: lens-capability grid → rule → order value → **15/s tier
(option 853)**. Measurements in this repo, with a third-party lens:

| Condition | Measured |
|---|---|
| AF-C, Hi+, electronic shutter | **9.8 fps** |
| AF-C, Hi, electronic shutter | **10.0 fps** |
| AF-S, third-party lens | faster |

**10 fps is not 15 fps.** The difference could be:

- **A confounder**, several of which the brief itself lists: *Aperture Drive in AF = Focus
  Priority*, RAW compression (30 → 20), flash sync priority, temperature, and the
  `PRM_setting_drive_mode_limit_cont_shooting_*` user menu ("Cont. Shooting Speed") not at
  maximum. Any of these can shave the top off a rate before the lens rule is even applied.
- **The rule selecting 10/s (option 854) rather than 15/s** in this configuration. The
  brief admits the specific rule record has not been identified, so the mapping
  "limited → ordinal 5" is itself still an inference.
- **The 10 rather than 15 is the real third-party-lens tier**, and the community's "15" is a
  different body, lens, or menu setting.

What the measurement *does* corroborate is the brief's main point: the rate is a **selected
tier**, not a clamp, which is why Hi+ and Hi both land on the same number and why no `15`
exists in code.

The brief also does not address the AF-mode dependence: its rule inputs are lens AF
capabilities, and the observed difference AF-S vs AF-C suggests the rule is only consulted
when AF-C is active (consistent with Sony's "continuous rate varies in AF-C" note).

## What this resolves here

- **The `0x40f` question is answered.** `setting_drive_mode_limit_cont_shooting_hi_plus`
  (`0x40f`, and the `0x404`–`0x41e` family) is the user-menu / per-mode limit setting, not
  the lens gate. The gate is the `order_for_drive_mode_limit_*` family (`0x411`–`0x41c`),
  computed by the rule engine from the capability grid. The reaction tables this repo mapped
  observe those values; they do not decide them.
- **The rule engine is the missing call edge.** The brief points at the open-gate project's
  live-access capability to read it (their test 3: read two ladder entries and the order block
  with a Sony and a limited lens from the same live addresses).
- **The "AF-C priority" hypothesis from the measurements is superseded by the brief's
  model** — same observable "a wait per frame", but the mechanism is lens-capability →
  order value, not an AF-priority setting. Both remain untested; the settings-backup diff
  (§4 of the brief) is the cheaper discriminator and is read-only.

## Cheap tests that remain

In order of accessibility:

1. **Settings backup diff** — dump twice (Sony lens, limited lens), diff the `BKID_APP_SETTING_DRIVE_MODE_LIMIT_*` properties. Read-only.
2. **Check the confounders** — Cont. Shooting Speed menu at max; Aperture Drive in AF = Standard;
   RAW compression off; measure again. If the ~10 moves to ~15, the 10 was a confounder.
3. **Live reads** — read the ladder entries and order block with each lens (needs the service
   channel; the brief's session shows the address base is stable across sessions).
4. **Ladder swap** — 30/s ↔ 15/s pointers (their minimal experiment), read-only until tried;
   check the coprocessor log for `ParamCheckErr`.
