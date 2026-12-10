# Community Context

Two projects are directly relevant to this work, and one of them is the reason it is
worth publishing at all.

## ArcaneLantern

**Repository:** <https://github.com/ArcaneLantern>

**What they have done**

- Open Gate (full sensor readout) working on 12 bodies: FX3, FX30, A7S III, A7 IV, ZV-E1,
  A7C II and others
- Confirmed sensor readout speed is a hard limit for video framerate (FX3 open gate is
  capped at 30p regardless of software)
- A diagnosis kit for the A1 II, not yet working

**What they have not done**

- Removing the 15 fps limit for stills burst with third-party lenses is an open goal; no
  public patch for the A1 exists
- The maintainer states plainly, on the project page:

  > "Can you remove the 15 fps limit with non Sony lenses? Probably, yes. I do not have a
  > Sony A1 or A9 series to develop on/for however."

- As of late 2026 the 15 fps work is described in coverage as still research-stage: lens and
  autofocus behaviour being reverse engineered, no released patch

**How this work complements theirs**

- The partition map, decryption tooling and container format documentation are reusable for
  any CXD90057 body
- The negative results save them from duplicating the userspace, kernel and module
  investigation
- Their Open Gate patches write to camera RAM through USB service mode. This analysis
  suggests the stills cap is decided downstream of the body's Linux (on the sensor MCU), so
  patching body memory is unlikely to unlock it. That is a hypothesis worth testing with
  their framework, not a conclusion

## weiziqian/E-mount-protocol-RE

**Repository:** <https://github.com/weiziqian/E-mount-protocol-RE>

**What they documented**

- The E-mount protocol structure (CCB-based, commands `0x00`–`0x3E`)
- Lens ID at `0x07 pl[9..10]`, `u16` little-endian
- Three classes: `0x8000–0xBFFF` Sony, `0xC000–0xFFFF` third-party, everything else neither
- When a third-party ID is present the body overwrites several init-data fields (`0x07`,
  `0x08`, `0x09`, `0x3D`) and masks parts of `0x05` and `0x06`

**What they explicitly did not document**

> "What the main processor then does with the data is not visible."

That is exactly the layer investigated here, and it is empty at the userspace, kernel and
module level. The range test they document is real; the downstream enforcement is not in
Linux.

## Where the two meet

| Question | Who has the answer |
|---|---|
| What does the lens send, and how is the ID encoded? | E-mount-protocol-RE |
| What does the body's Linux do with it? | this repository — nothing |
| What does the body do below Linux? | nobody, publicly |
| Who can reach below Linux? | ArcaneLantern, on 12 bodies, not the A1 |

The gap is hardware access plus an A1. That is the whole collaboration case.

## Other prior art

- **fwtool.py** by ma1co — <https://github.com/ma1co/fwtool.py> — Sony firmware container
  handling, still the reference implementation for the outer layers
- **fx30_fw** by OlliV — <https://github.com/OlliV/fx30_fw> — CXD90057 decryption toolchain
  used here
- **fail0verflow** — published the PS3 LV0 key in 2011; it is the same key Sony still uses
  for these packages
- **chdk / Magic Lantern** — no direct overlap with E-mount, but the protocol documentation
  and the habit of publishing negative results come from there
