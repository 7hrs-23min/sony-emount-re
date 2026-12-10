# Not a Gate — the Restriction Model

A second pass over `appFw.so` with an xref engine ( [`../scripts/xref.py`](../scripts/xref.py) )
changed the shape of the question. This document records what the "gate" framing got wrong,
what replaced it, and which parts are still hypothesis.

**Summary:** there is no `if (third_party) fps = 15` anywhere, and there probably never was.
Sony models the behaviour as *drive-mode restriction*: the camera removes a drive mode
(`Hi+`) from the selectable set when lens/AF factors say it cannot be honoured, and the
observed 15 fps is the rate of the mode it falls back to (`Hi`). The number 15 is a
*property of a mode*, not a clamp.

## Why the constant hunt could never have worked

### 0. `0x170e` is a message field, not an FPS parameter

The code that "registers" `0x170e` is at `0x2f56d28` and it is not a registry — it is
message construction:

```
0x2f56d04  ldrb  w1, [x22, #0x1c]                              ; a flag
0x2f56d0c  bl    MWF::ParamStd_Template<bool,...>::ParamStd_Template(bool)
0x2f56d18  mov   w1, #0x1706
0x2f56d1c  bl    MWF::ObjMsg::AddParam(unsigned int, MWF::Param const&)

0x2f56d28  ldrb  w1, [x22, #0x1d]                              ; <- the "burstFps" field
0x2f56d30  bl    MWF::ParamStd_Template<bool,...>::ParamStd_Template(bool)
0x2f56d3c  mov   w1, #0x170e
0x2f56d40  bl    MWF::ObjMsg::AddParam(unsigned int, MWF::Param const&)
```

Three things follow:

- `0x170e` is a **field id in the `CaptureInfo` MWF message schema**, and `AddParam` packs
  the value into an outgoing `ObjMsg`. The same id appearing in `libInfraRemote.so`'s
  remocon messages is the same mechanism, not a cross-library coincidence.
- The value is wrapped in `ParamStd_Template<bool>`, i.e. it is transported as a **boolean**,
  not as a frame rate. Whatever `CaptureInfo+0x1d` means, the camera sends it as a flag.
- The neighbouring ids (`0x1704`, `0x1705`, `0x1706`, `0x170e`, `0x1707`) come from one
  struct (`x22`) field by field, so the "parameter id" space is a per-message schema and
  carries no global meaning.

### 1. The field is provably dead

| Check | Result |
|---|---|
| direct `bl` to `C_DataflowInfra_Entry_CaptureInfo::SetData_burstFps` (0x3a1d4) inside `dataflowInfraFramework.so` | 0 |
| `SetData_burstFps` in `appFw.so`'s import list | absent |
| `dataflowInfraFramework.so` imports containing `burst` | 0 |

The setter neither is called nor is exported-and-imported. Whatever writes
`CaptureInfo+0x1d`, it is not this function. The message builder copies that field into a
boolean and ships it; no code in the package ever sets it from lens state. It cannot be a
control.

### 2. Parameter IDs are table indices, not constants

`appFw.so` resolves parameters and cautions through packed tables:

- **Names** live in a sorted, NUL-separated string blob (e.g. `setting_drive_mode_cont_shooting`,
  `setting_drive_mode_cont_shooting_limited`, …) — not as individual strings referenced by
  code, which is why `--target-string` finds nothing for them.
- **IDs** come from a record table. The caution table starts at `0x4d7bbe0` and holds
  16-byte records:

  ```
  +0x00  char *name
  +0x08  u32   id          sequential: 0x8b, 0x8c, 0x8d, … (400 records checked, 0x8b..0x21a)
  +0x0C  u32   type        a type discriminant, small enum
  ```

So `0x170e`-style numbers are *derived* from a table position, and a search for a numeric
constant in code finds only the places where the compiler happened to materialise one. The
absence of `cmp #15` was therefore never evidence of absence — it was evidence that this is
the wrong instrument.

A second consequence: `movz #0xc000` does not exist anywhere in `appFw.so` or in any of the
146 libraries under `/usr/lib`. The `0xC000–0xFFFF` third-party range test documented by
E-mount-protocol-RE is not performed in body userspace code as a literal comparison. The
body does not know "third party"; it knows *capabilities*.

### 3. The enum has no limited Hi+

`HI_PLUS=0xb5`, `HI=0xb6`, `MID=0xb7`, `LOW=0xb8`, and the limited variants are
`LIMITED_HI=0xb9`, `LIMITED_MID=0xba`, `LIMITED_LOW=0xbb` — each original mode `+3`. There
is no `LIMITED_HI_PLUS`, so restricting an active Hi+ has exactly one target: `LIMITED_HI`,
the Hi rate. Full table and method in [`drive-mode-enum.md`](drive-mode-enum.md).

### 4. The vocabulary is restrictions, not gates

`appFw.so` contains hundreds of parameters of the form:

```
PRM_HAITA_order_for_drive_mode_limit_cont_shooting_hi_plus
VAL_HAITA_order_for_drive_mode_limit_cont_shooting_hi_plus_ORDER_FOR_CONT_SHOOTING_HI_PLUS_LIMITED
VAL_HAITA_order_for_drive_mode_limit_cont_shooting_hi_plus_ORDER_FOR_CONT_SHOOTING_HI_PLUS_NON_LIMITED
VAL_setting_drive_mode_limit_cont_shooting_hi_plus_DRIVE_MODE_LIMITED
VAL_setting_drive_mode_limit_cont_shooting_hi_plus_DRIVE_MODE_NON_LIMITED
```

Every drive mode has a `_LIMITED` and a `_NON_LIMITED` variant: single, burst, cont
bracket, cont self-timer, cont shooting Hi / Hi+ / Mid / Lo, focus bracket, WB bracket, DRO
bracket. There is no parameter anywhere of the form "burst fps cap".

`HAITA` appears in this vocabulary throughout — it is the A1's internal platform tag, so
A1-specific restriction behaviour is exactly the set of `*_haita` / `PRM_HAITA_*`
parameters.

## The lens-facing half of the model

The lens-compatibility cautions sit together in the same table, which makes the model
visible in one place:

| id | name |
|---|---|
| `0x08d` | `CAUTION_ID_FACTOR_CAM_LENS_AF_SUPPORT_MSG` |
| `0x08f` | `CAUTION_ID_FACTOR_CAM_LENS_AF_A_NOT_SUPPORT_MSG` |
| `0x090` | `CAUTION_ID_FACTOR_CAM_LENS_AF_AREA_CENTER_ONLY_EXC_CONF_LENS_CHANGEABLE_EMOUNT_MSG` |
| **`0x091`** | **`CAUTION_ID_FACTOR_CAM_LENS_PHASE_SHIFT_15_MSG`** — the 15 is a *phase-AF point count*, not fps |
| `0x092` | `CAUTION_ID_FACTOR_CAM_LENS_PHASE_SHIFT_NA_MSG` |
| `0x093` | `CAUTION_ID_FACTOR_CAM_LENS_PHASE_SHIFT_OTHER_MSG` |
| `0x097` | `CAUTION_ID_FACTOR_CAM_LENS_AF_SYSTEM_PHASE_DETECTION_AF_MSG` |
| `0x0a6` | `CAUTION_ID_FACTOR_LENS_IRIS_DRIVE_HIGH_SPEED_ATTACHED_GPMA_MSG` |
| `0x0a7` | `CAUTION_ID_FACTOR_LENS_IRIS_DRIVE_HIGH_SPEED_NOT_SUPPORT_MSG` |
| `0x0cf`–`0x0d3` | drive-mode cautions (single, burst, **speed-priority continuous**, self-timer) |

Caution `0x91` is the only "15" in the entire lens vocabulary, and it is **not a frame
rate**: `GPMA` elsewhere in the same vocabulary expands to 15-point phase AF
(`PHASE_AF_15POINT_GPMA_2_6`), and the caution triad is `PHASE_SHIFT_15` / `_NA` / `_OTHER`. It is raised from the lens-caution evaluator, e.g.:

```
0x1db0270  mov  x0, x19
0x1db0274  mov  w2, #0
0x1db0278  mov  w1, #0x97          ; ...PHASE_DETECTION_AF_MSG
0x1db027c  bl   caution_raise
0x1db0280  cbnz w26, 0x1db02b4     ; <- the guard
0x1db0284  mov  x0, x19
0x1db0288  mov  w2, #0
0x1db028c  mov  w1, #0x91          ; ...PHASE_SHIFT_15_MSG
0x1db0290  bl   caution_raise
0x1db0294  mov  x0, x19
0x1db0298  mov  w2, #0
0x1db029c  mov  w1, #0x90          ; ...AF_AREA_CENTER_ONLY...
0x1db02a0  bl   caution_raise
```

Read: a lens whose phase-detection capability is unusable (`w26` false) gets cautions
"phase shift 15", "AF area centre only", "phase shift NA". That is a lens-capability
classification producing user-facing warnings — and a plausible trigger for dropping the
next drive mode down.

## What the 15 most likely is

On the A1 the drive rates are Hi+ 30 (electronic) / 20 (mechanical), Hi 15, Mid 10, Lo 5.
If Hi+ becomes unavailable, the camera lands on Hi = **15 fps** — which is exactly what
"Hi+ silently becomes Hi" describes.

Supporting data artefact: at `0x39b1b5f` in `.rodata` there is an unreferenced byte run

```
0f 0a 05 14 0f 00 00     =  15, 10, 5, 20, 15, 0, 0
```

which reads like `{Hi, Mid, Lo}` (15/10/5) followed by `{20, 15}` for the mechanical
variant. It is *not* referenced by any `adrp`/`add` pair in `.text`, so it is either dead
data or reached through a pointer table. **This is suggestive, not proven.**

## Status of each claim

| Claim | Confidence |
|---|---|
| No code compares a lens-derived value against 15 | high — exhaustive pattern scan plus the dead-field result |
| `SetData_burstFps` / parameter `0x170e` is dead | high — 0 callers, 0 imports |
| Parameters and cautions are table-indexed, not constants | high — table decoded, ids verified sequential over 400 records |
| Behaviour is modelled as drive-mode `LIMITED`/`NON_LIMITED` variants | high — parameter vocabulary |
| The 15 fps is the `Hi` rate reached by removing `Hi+` | medium — consistent with all of the above, not observed |
| Lens phase-AF capability is the factor that removes `Hi+` | medium — caution id `0x91` is adjacent to that logic, but the exact factor→order edge is untraced |

## What to probe next

Each of these is a command, not a hope.

```bash
LIB=fw_extracted/nflasha15_extracted/lib/appFw.so

# 1. Who reads/writes the ORDER_FOR_* parameters? The order params are the decision surface.
python3 scripts/xref.py $LIB --target-string ORDER_FOR_CONT_SHOOTING_HI_PLUS_LIMITED

# 2. The evaluator that raises caution 0x91 -- trace w26 back to its source
python3 scripts/disas_arm64.py $LIB --start 0x1db0000 --end 0x1db0450 --resolve-strings

# 3. The predicate at 0x1daf3f8 (called with index 0/1) -- likely a factor table lookup
python3 scripts/disas_arm64.py $LIB --start 0x1daf3f8 --end 0x1daf4c0 --resolve-strings

# 4. Find code indexing the caution table base (id -> name decoding path)
python3 scripts/xref.py $LIB --target 0x4d7bbe0 --max 10
```

The decisive runtime test, for anyone with the camera: mount a third-party lens, put the
drive dial on Hi+, and check whether the menu *lists* Hi+ (restriction model) or lists Hi+
and silently shoots at 15 (gate model). That single observation separates the two
hypotheses without any further disassembly.

## What this changes in the repository

- `findings/fps-investigation.md` stands as the search record, but its conclusion should be
  read as "the cap is not in the package as a numeric clamp".
- The remaining work is not "find the comparison" — it is "trace which factor removes
  `Hi+`". That is a data-flow question inside `appFw.so`, and it is answerable statically.
