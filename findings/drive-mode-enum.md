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

**Namespace warning:** the table above is the *value* registry. The *parameter* registry at
`.rodata:0x9c3080` numbers independently, so parameter `0xb9` is
`PRM_HAITA_exposure_mode_digital_zoom`, not a drive mode. `mov w1, #0xb9` against a param
accessor and `mov w0, #0xb9` stored next to `DRIVE_MODE_CONT_SHOOTING_LIMITED_HI` at
`0x13d22ec` are different things. See
[`../docs/methodology.md`](../docs/methodology.md#5b-two-id-spaces-that-look-identical--the-trap-that-wasted-the-most-time).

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

## The parameter space — the key that unlocked this

`appFw.so` keeps a parameter table in `.rodata` at **`0x9c3080`**, 24-byte records:

```
+0x00 char *name
+0x08 u32 *slot        pointer to the name-pointer cell (linked)
+0x10 u32  type        0x403 for most
+0x14 u32  flags
```

**The record index is the parameter id.** 5,322 entries (ids `0x0`–`0x14c9`). Use
`scripts/param_ids.py`:

```bash
python3 scripts/param_ids.py appFw.so --id 0x40f
#   0x040f (1039)  PRM_setting_drive_mode_limit_cont_shooting_hi_plus

python3 scripts/param_ids.py appFw.so --name order_for_drive_mode_limit
#   0x0412  PRM_HAITA_order_for_drive_mode_limit_cont_shooting_hi_plus
#   0x0413  PRM_HAITA_order_for_drive_mode_limit_cont_shooting_hi   ...
```

That is why every earlier "search for the id" failed: ids are row numbers into this table,
materialised by the compiler as bare `mov w1, #imm` with nothing nearby to anchor to.

The drive-mode limit family is contiguous, which is how the writer was found:

| id | parameter |
|---:|---|
| `0x40a` | `setting_drive_mode_limit_cont_self_timer` |
| `0x40b` | `setting_drive_mode_limit_self_timer` |
| `0x40c` | `setting_drive_mode_limit_cont_shooting_lo` |
| `0x40d` | `setting_drive_mode_limit_cont_shooting_mid` |
| `0x40e` | `setting_drive_mode_limit_cont_shooting_hi` |
| **`0x40f`** | **`setting_drive_mode_limit_cont_shooting_hi_plus`** |
| `0x410` | `setting_drive_mode_limit_1_image_shooting` |
| `0x411` | `order_for_drive_mode_limit_1_image_shooting` |
| **`0x412`** | **`order_for_drive_mode_limit_cont_shooting_hi_plus`** |

## Where `Hi+` is actually marked limited

`0x22abae8` inside `appFw.so` is the call that writes the Hi+ limit parameter:

```
0x22aba44  bl   0x2437c48          ; state getter A
0x22aba48  ldr  w0, [x0]
0x22aba4c  cbnz w0, 0x22abb28      ; if A != 0, skip
0x22aba50  bl   0x2439d38          ; state getter B
0x22aba54  ldr  w0, [x0]
0x22aba58  cbnz w0, 0x22abb28      ; if B != 0, skip
0x22aba5c  bl   0x214bfd8          ; predicate C
0x22aba60  tst  w0, #0xff
0x22aba64  b.ne 0x22abb28          ; if C != 0, skip
0x22aba6c  mov  w21, #1            ; value = 1
...
0x22abae8  mov  w1, w21
0x22abaec  mov  x0, x19
0x22abaf0  mov  x2, #0
0x22abaf4  bl   0x213f40c          ; set param 0x40f = 1
```

`0x213f40c` is a thin wrapper that builds a `(id=0x40f, value)` message via the factory at
`0x20f04d8` and dispatches it. The branch structure is a three-state gate:

```c
if (A == 0 && B == 0 && C() == 0)
        set_param(0x40f, 1);        // Hi+ marked limited
else if (state_a == 1)
        ...                          // separate path at 0x22abafc
else
        printf(...); usleep(0x186a0); // 100 ms, then retry-ish path
```

Two caveats, stated plainly:

- **The meaning of value `1` is not yet proven.** The names
  `…_DRIVE_MODE_LIMITED` / `…_DRIVE_MODE_NON_LIMITED` exist, but their numeric assignment
  is not registered as a bare string anywhere, so 0/1 could be either way.
- The default-value table at `0x20f49a0`–`0x20f49dc` initialises this family to **4**, so the
  field is a small enum with at least a "default/auto" member, not a bit.

What *is* established: this is the only site in `appFw.so` that writes `0x40f` individually,
it writes a constant, and it is gated on three state reads — not on any frame rate.

## What is still not found

The names of states A, B and C (`0x2437c48`, `0x2439d38`, `0x214bfd8`), and therefore the
lens property that opens the gate. Each is a one-line getter returning a pointer to a
cached value; naming them means following their writers, which is a smaller job now that
ids are resolvable.

Dead ends worth recording:

| Search | Result |
|---|---|
| `cmp #0xb5` (Hi+) sites | 7, all generic "is mode in this set" UI dispatch |
| `mov #0xb5` near `mov #0xb9` | 233 co-occurrences, all the enum registration block |
| `cmp #0xb6/b7/b8` within 40 instructions of `mov #0xb9/ba/bb` | 1 site (`0x1e3e9bc`), switch dispatch |
| byte tables `b5 b6 b7` / `b9 ba bb` | none — the +3 relation is arithmetic, not tabulated |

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
