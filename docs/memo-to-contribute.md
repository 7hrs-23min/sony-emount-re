# Memo — how to help

The static work is as far as one person can take it. Three cheap, read-only tests would
settle the open question, and any of them can be run by someone else.

## What would actually help

**If you have an A1 and a third-party lens (5 minutes)**

1. Put the confounders where they belong: **Aperture Drive in AF = Standard**, **RAW
   compression off**, **Cont. Shooting Speed menu at max**, nothing warming the body.
2. Five-second burst in AF-C, electronic shutter, wide open, once on Hi+ and once on Hi.
   Count frames; rate = (frames − 1) / seconds.
3. Post the numbers and the settings you used.

The question this answers: is the third-party rate ~15 fps (the brief's prediction) or ~10
fps (what we measured), and did a confounder eat the difference?

**If you can run the service channel** (open-gate / ArcaneLantern)

- Dump the settings backup twice — Sony lens, then limited lens — and diff the
  `BKID_APP_SETTING_DRIVE_MODE_LIMIT_*` properties. Read-only, and either outcome is decisive.
- Read the ladder entries (`0x4dd7700`, live `+0x7f6274c000` base) and the order block with
  each lens attached. Two reads and you watch the downgrade happen.
- Try the ladder swap (30/s ↔ 15/s pointers) and check the coprocessor log for
  `ParamCheckErr[frate_req]`. That one line says whether the app layer moved while the
  coprocessor still held the old value.

**If you are a reverse engineer**

- Find the rule record: the one whose condition list contains the lens-capability parameter
  and whose result is the `order_for_drive_mode_limit_*` value. The brief did not identify it;
  it is the last missing link between the capability grid and the 15/s tier.
- Check another body: the structures are said to be byte-identical across bodies and versions
  (A1 1.35 → 4.0, A1 II, a7R V). A diff would confirm or break that.

## How to report

- **Not in the repo:** firmware, dumps, serials, anything extracted from a camera image.
- **In a reply:** numbers + settings + the exact firmware version; a table beats prose.
- **In an issue:** templates exist for a new candidate location, hardware collaboration and
  decryption failures.
- **In a PR:** corrections are welcome — especially corrections to this repo's own claims.
  Several of them have already been wrong once.

## What is already solid (so you don't repeat it)

No numeric FPS clamp exists in the firmware; the rate is a selected option, not a constant.
`Hi+` is present in the menu with a third-party lens. The rate is ~10 fps and AF-C specific.
The drive-mode enum, the parameter table, the caution tables and the `BO_*` state bus are
mapped — see [`map.md`](map.md).
