# Drive-Mode Enumeration — How "15 fps" Is Represented

The drive mode is not a rate. It is an enum with **separate values for the limited
variants**, and the enum has no limited twin for `Hi+`. That asymmetry is the mechanism.

Values recovered from the registration function at `0x13d1c00`–`0x13d2800`, where each
entry is built as `mov w0, #value; str w0, [slot]; adrp/add name; bl register`:

| Value | Name | Rate on A1 |
|---:|---|---|
| `0xb5` | `DRIVE_MODE_CONT_SHOOTING_HI_PLUS` | 30 (electronic) / 20 (mechanical) |
| `0xb6` | `DRIVE_MODE_CONT_SHOOTING_HI` | 15 |
| `0xb7` | `DRIVE_MODE_CONT_SHOOTING_MID` | 10 |
| `0xb8` | `DRIVE_MODE_CONT_SHOOTING_LOW` | 5 |
| `0xb9` | `DRIVE_MODE_CONT_SHOOTING_LIMITED_HI` | 15 |
| `0xba` | `DRIVE_MODE_CONT_SHOOTING_LIMITED_MID` | 10 |
| `0xbb` | `DRIVE_MODE_CONT_SHOOTING_LIMITED_LOW` | 5 |
| `0xbc`–`0xbe` | `DRIVE_MODE_SINGLE_BURST_SHOOTING_HI/MID/LOW` | — |
| `0xbf`–`0xc7` | self-timer variants | — |
| `0xc8`+ | continuous bracket / self-timer burst variants | — |

(The registration also emits the UI-side enums separately: `DRIVE_MODE_DIAL_POS_CONT_SHOOTING_HI_PLUS`
= 2, `…_HI` = 3, at table `0x4d9bf30`; those are menu positions, not capture modes.)

## The asymmetry that matters

```
HI      0xb6  ->  LIMITED_HI   0xb9     (+3)
MID     0xb7  ->  LIMITED_MID  0xba     (+3)
LOW     0xb8  ->  LIMITED_LOW  0xbb     (+3)
HI_PLUS 0xb5  ->  (nothing)
```

A restriction cannot "limit" Hi+ in place, because `0xb8 + 3` is `LOW`, not a Hi+ variant.
So a camera that must restrict an active Hi+ shot has only one sane target: `LIMITED_HI`
(`0xb9`), which runs at the Hi rate — **15 fps**.

That reframes the whole hunt:

- The user selects Hi+ (30/20 fps).
- Something decides the lens cannot support it.
- The mode becomes `LIMITED_HI`, not "Hi+ with a 15 cap".
- The UI then shows what looks like a Hi+→Hi downgrade, because `LIMITED_HI` and `HI` have
  the same rate.

There is no frame-rate variable to clamp, which is exactly why thirteen libraries, the
kernel and 123 modules contain no comparison against 15.

## Corroborating data

`.rodata` holds an unreferenced byte run at `0x39b1b5f`:

```
0f 0a 05 14 0f     =  15, 10, 5, 20, 15
```

Read as `{LIMITED_HI, LIMITED_MID, LIMITED_LOW}` = 15/10/5 followed by
`{HI_PLUS(mech), HI}` = 20/15. It is not referenced by any `adrp`/`add` pair in `.text`,
so it is either dead data or reached through a pointer table — **suggestive, not proof** of
the rate assignment. The enum asymmetry above does not depend on it.

## What is still not found

The **selection point**: which function decides that this lens/state combination goes to
`0xb9`. Searches performed:

| Search | Result |
|---|---|
| `cmp #0xb5` (Hi+) sites | 7, all generic "is mode in this set" UI dispatch |
| `mov #0xb5` near `mov #0xb9` | 233 co-occurrences, all the enum registration block |
| `cmp #0xb6/b7/b8` within 40 instructions of `mov #0xb9/ba/bb` | 1 site (`0x1e3e9bc`), a switch dispatch, not a converter |
| byte tables `b5 b6 b7` / `b9 ba bb` | none — the +3 relation is arithmetic, not tabulated |

The converter is therefore *not* a small local mapping. It is either folded into the
restriction evaluator's output (the `order_for_drive_mode_limit_*` parameters) or computed
in a jump-table dispatch like the one at `0x1e3e9bc`. Those jump tables are the next place
to look.

## Why this is the answer to "are we looking for a gate?"

No. A gate implies one comparison that clamps a value. What exists instead is a *mode
substitution* driven by a state machine, with the limited variants pre-encoded as distinct
enum values. Searching for `cmp #15` was never going to find it; the number 15 is not in the
code path at all — it is in the rate assigned to `0xb9`.

## Reproducing the enum dump

```bash
# the registration function: value + name pairs
python3 scripts/disas_arm64.py appFw.so --start 0x13d1c00 --end 0x13d2800 --resolve-strings

# where Hi+ is referenced
python3 scripts/find_cmp.py appFw.so 0xb5
python3 scripts/xref.py appFw.so --target 0x30a63e5     # "DRIVE_MODE_CONT_SHOOTING_HI_PLUS"
```
