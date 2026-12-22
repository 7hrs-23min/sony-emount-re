# Memo to the Open Gate project — our findings versus the brief, and next steps

*From an independent A1 v4.00 / SEL200600G v4.00 analysis. Repo:
<https://github.com/7hrs-23min/sony-emount-re>. We are not competing with the brief; we were
chasing the same cap from the other side, and we would like to hand over our data and a few
discrepancies.*

## Where we agree

- **No numeric frame-rate constant in the application layer.** Our search found no
  comparison against 15 in 297 userspace objects, the kernel or any kernel module. The
  number is selected, not stored.
- **15 is a first-class tier.** We found the 30/s and 15/s rungs, the limited/unlimited
  drive-mode enum and the order-value family before seeing the brief. Its ladder confirms
  what the enum implied.
- **No third-party flag.** The lens classification is a capability grid — we found the 12
  cells (`TYPE_{MOUNT,NONE}_AF_{SUPPORTED,NOT_SUPPORTED}` ×
  `DETECTION_AF_{SUPPORTED,NOT_SUPPORTED,NA}`) and the parameter rows `0xb7`/`0xb8`
  independently.
- **No per-lens frame-rate table.** Our extraction of `lensfile.bin` shows 57 lens codes and
  no rate-like field.
- **The coprocessor has no lens vocabulary.** Nothing in `nflasha8` names a lens or GPMA.

## What we verified in your brief

Your addresses land in our copies of the firmware, exactly:

| Claim | Check |
|---|---|
| Ladder at `0x4dd7700`, 16-byte records, 30/s ordinal 3, 15/s ordinal 5 | verified |
| 15/s pointer in a different `.rodata` region | verified — `0x45fcae2` vs `0x3093xxx` |
| Option ids 848–855 at `0x1374ee8` | verified; 848 = `DRIVE_MODE_LIMIT_DRO_BRACKET`, 855 = 5/s |
| Twelve-cell lens-capability grid | verified, all 12 value strings present |
| Order-value family | verified, including `…HI_PLUS_LIMITED_CONT_SHOOTING_HI_NON_LIMITED` |
| Coprocessor `ParamCheckErr` at `0x203610`, `frate_req` at `0x20362d` | verified in `nflasha8/CPAPP-B.BIN` |

Two labels are off, though the addresses are right:

- **`0x4d2e900` is not the "lens-capability parameter slot".** It is a parameter
  *name-pointer* table, and `0x4d2e950` is the pointer to
  `PRM_setting_drive_mode_limit_cont_shooting_hi_plus` — the user-facing limit setting, not
  lens capability. Lens capability lives at rows `0xb7`/`0xb8`.
- **`0x4d4a9e0` holds name pointers, not values.** It is the value-*name* table for the
  order family; a live diff of that table alone would show nothing. The resolved value is
  what matters.

## Where our findings differ

**We measured ~10 fps, not 15.** With a third-party lens, AF-C, electronic shutter:

| Condition | Result |
|---|---|
| Hi+ | 9.8 fps (51 frames / 5.09 s) |
| Hi | 10.0 fps (51 frames / 5.00 s) |
| AF-S | faster |
| subject motion | no effect |

Three readings, in order of cheapness to test:

1. **A confounder from your own list.** *Aperture Drive in AF = Focus Priority*, RAW
   compression, flash sync-speed priority, temperature, or the "Cont. Shooting Speed" menu
   not at maximum can each shave the top before the lens rule applies. If one of those was
   active, the 10 was a setting, not the lens.
2. **The rule selects 10/s (option 854) rather than 15/s.** Your brief notes the specific
   rule record is not identified, so "limited → ordinal 5" is itself still an inference.
3. **10 is the real third-party tier** in this configuration, and "15" comes from a
   different body, lens or settings state.

**AF mode matters in our data**, which the brief does not mention. AF-C was slow and AF-S was
fast with the same lens. That suggests the capability rule is consulted only when AF-C is
active — consistent with Sony's "in AF-C the rate varies with the lens" note — rather than
being a pure drive-mode tier selection.

## What we can bring

- The extracted firmware: partitions mapped, 297 shared objects, kernel, 123 modules, and
  `nflasha5`'s 184 imaging ELFs; parameter table (5,322 rows, index = id), caution tables,
  the `BO_*` state bus, the drive-mode enum, the `0x1db68e0` restriction evaluator.
- Working tools: `xref.py`, `caution_map.py`, `param_ids.py`, `param_refs.py`, ARM64 pattern
  searchers — all stdlib except capstone.
- Our measurements and negative results, including six claims from our earlier write-up that
  were wrong.

## Next steps — cheapest first

1. **Re-measure with the confounders neutralised.** A1 owner, five minutes: Aperture Drive in
   AF = Standard, RAW compression off, Cont. Shooting Speed at max; 5 s bursts at Hi+ and Hi;
   report frames and settings. If 10 becomes 15, the discrepancy was a setting.
2. **Settings-backup diff** (your §4). Read-only, and decisive either way: if the
   `BKID_APP_SETTING_DRIVE_MODE_LIMIT_*` properties differ between a Sony lens and a limited
   lens, the persistence layer is in the diff.
3. **Live reads with both lenses** (your test 3). Read the ladder entries and the order block
   with the Sony lens, then the limited lens, from the same addresses. Two reads and the
   downgrade is observable rather than inferred.
4. **Identify the rule record** — the one whose condition list contains the capability
   parameter and whose result is the order value. We can help statically from the
   `PRM_`/`VAL_` tables; it is the last missing link.
5. **Ladder swap** (30/s ↔ 15/s pointers), then check the coprocessor log for
   `ParamCheckErr[frate_req]`. That line tells you whether the app moved while the
   coprocessor held the old value.
6. **Cross-body**: test the "byte-identical across bodies and versions" claim on a second
   body.
7. **AF-C vs AF-S** on the same lens, to confirm whether the rule is AF-mode-scoped.

## What we would like from you

We do not have service-mode access or the session you describe. If you can run steps 2–3 and
share the two-lens readings and the settings diff, we will fold them into
[`findings/brief-crosscheck.md`](../findings/brief-crosscheck.md) and the measurements above,
with credit. If there is a specific read you want interpreted, send the addresses and the
values.

No firmware, no serials, no dumps in public — just the numbers.
