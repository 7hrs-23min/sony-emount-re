# Model-Match Gate — Lens Firmware

`libupdaterbody.so` in the SEL200600G update package refuses to flash firmware whose model
code does not match the lens that is currently attached. It does this correctly, with one
comparison and one exception.

## The function

`Updater::NewFirmwareBackupFile::BackupCmpModel(const char*)` at `0x12544`:

```
0x12544  push  {r4, lr}
0x12548  mov   r4, r1
0x1254c  bl    GetBackupModelCode_FromFirm      ; -> M_fw  from the firmware file
0x12550  ldr   r1, [pc, ...]
0x12554  ldr   r0, [sp, #0x14]                  ; M_fw
0x12558  ldr   r1, [r1]                         ; M_lens of the attached lens
0x1255c  cmp   r0, r1
0x12560  beq   0x125f4                          ; equal -> return 1
0x12564  bl    file_exists
0x12568  cmp   r0, #0
0x1256c  beq   0x125f4                          ; no firmware file -> return 1 (blank lens)
0x12570  bl    __cxa_allocate_exception
0x12574  bl    (init)
0x12578  bl    (build)
0x1257c  bl    __cxa_throw                      ; mismatch -> abort the update
0x125f4  mov   r0, #1
0x125f8  pop   {r4, pc}
```

## Semantics

| Case | Result |
|---|---|
| `M_fw == M_lens` | return 1, proceed |
| `M_fw != M_lens` and firmware file exists | throw, abort |
| firmware file missing | return 1 — the "blank lens" special case |

`M_fw` is the model code from the FDAT header at `0x24`. `M_lens` is read from the
currently-attached lens's flash flag region.

## The writer

`Updater::FlagFirmwareInformationHandler::setModelAndRegion(uint32_t, uint32_t)` at
`0x170b0`:

```
0x170b0  push  {r4, r5, r6, lr}
0x170b4  sub   sp, sp, #40
0x170b8  mov   r6, r1                  ; model
0x170bc  mov   r5, r2                  ; region
0x170c4  bl    StringHandler::ctor
0x170c8  bl    SetString(M_fw)
0x170d0  bl    StringHandler::ctor
0x170d4  bl    SetString(R_fw)
0x170dc  bl    WriteAll                ; to flash
0x170e0  bl    StringHandler::dtor
0x170e4  pop   {r4, r5, r6, pc}
```

Zero conditional branches. It writes whatever it is given.

## Why this is correct design

The check and the write are separated:

- *"Should I write this model code?"* — `BackupCmpModel`
- *"Write this model code"* — `setModelAndRegion`

The writer is never reached unless the check passes, so patching the writer does not help;
you have to patch the check, which means repacking the package.

## Attack surface

To flash a different lens's firmware through the normal update path:

| Attempt | Outcome |
|---|---|
| Modify `M_fw` in the FDAT header | caught: `M_fw` still ≠ `M_lens` |
| Modify `M_lens` in the lens flash | needs JTAG/ISP on the lens, not reachable from firmware |
| Patch `libupdaterbody.so` to skip `BackupCmpModel` | requires repacking cramfs + tar + FDAT + UFU and recomputing all CRC32s |

The third is technically feasible — there are no signatures, only CRC32s — but it produces
a modified *updater*, not a modified lens: the updater runs on the body, and the lens is
what gets written. To get the write itself you still need a valid `M_lens`.

## Why it matters for the FPS question

It does not, directly — this gate protects lens firmware, not burst rate. It is documented
here because it is the one real enforcement mechanism found in either package, and because
its shape (a single `cmp`, an exception on mismatch, all safety upstream of the writer) is
what a burst-rate gate in the body *would* look like. No such comparison exists for FPS:
`0x170e` is never compared against 15.
