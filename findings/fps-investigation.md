# FPS Gate Investigation — What Was Checked

## The problem

On the A1, third-party lenses are capped at 15 fps burst — reported as applying in
continuous AF (AF-C) — so Hi+ silently becomes Hi. The camera decides full burst rate from
lens identity. The lens identity arrives over the
E-mount protocol, which weiziqian's
[E-mount-protocol-RE](https://github.com/weiziqian/E-mount-protocol-RE) already documents:
the lens carries a 16-bit ID at `0x07 pl[9..10]`, `0x8000–0xBFFF` is Sony,
`0xC000–0xFFFF` is third-party, and the body overwrites several init-data fields when a
third-party ID appears. Their README stops at: *"What the main processor then does with
the data is not visible."*

This investigation is about that next step: what the body does with the ID.

## Two FPS subsystems, and why the distinction matters

| | Video | Stills burst |
|---|---|---|
| Rates | 24, 25, 30, 50, 60, 100, 120, 240, 960 | 5, 10, 15, 20, 30 |
| Driver | sensor readout + encoder | mechanical shutter + DSP |
| Gated by lens ID | no | yes |
| Location | video dispatch tables in `appFw.so` | not found — see below |

An early search for `cmp #15` / `cmp #30` pairs in `appFw.so` found exactly two, both in
video framerate dispatch:

```
0x206400c / 0x2064020   video dispatch (24, 25, 30, 50, 60, 100, 120, 200, 240, 250,
                        400, 500, 960, 1000 fps constants nearby)
0x2ad3594 / 0x2ad35b8   video dispatch (10, 15, 30, 0xFFFF)
```

Both are video. Neither touches stills burst. That ruled out the video subsystem, which
was never the gate.

## Where the burst FPS value lives

`dataflowInfraFramework.so` (310,600 bytes):

```
C_DataflowInfra_Entry_CaptureInfo::SetData_burstFps(uint8_t)   @ 0x3a1d4
    strb w1, [x0, #0x1d]
    ret

C_DataflowInfra_Entry_CaptureInfo::GetData_burstFps(uint8_t *) @ 0x3a1dc
    ldrb w0, [x0, #0x1d]
    strb w0, [x1]
    ret
```

The setter is 8 bytes and inlined at every call site; the getter is 12 bytes and inlined.

### How the field is exported

In `appFw.so` at `0x2f56d28` — this is MWF message construction, not a parameter registry.
`AddParam` packs the field into an outgoing `ObjMsg`, wrapped as a `bool`:

```
ldrb w1, [x22, #0x1d]     ; burstFps field
mov  x0, x19              ; target ParamStd object
bl   #0x13637c0           ; ParamStd_Template<bool>::ctor(bool)
mov  w1, #0x170e          ; field id in the CaptureInfo message schema
bl   #0x1362010           ; MWF::ObjMsg::AddParam(id, param)
```

The field is exported as **MWF parameter `0x170e`**.

### Consumer search

| File | `mov w?, #0x170e` | Result |
|---|---:|---|
| `appFw.so` | 2 | both registration (`0x2f56d3c`, `0x2f57358`) |
| `libmpr.so` | 2 | byte-alignment coincidences (`0xa547d`, `0xce325`) — not instructions |
| `libInfraRemote.so` | 5 | remocon message relay, see below |
| `libInfraRemoteShooting.so` | 0 | — |
| `libInfraLensCommunicator.so` | 0 | — |
| `libInfraPtpControl.so` | 0 | — |

No consumer compares `0x170e` against 15 or 30, branches on it, or clamps it.

### The five `0x170e` sites in `libInfraRemote.so`

```
0x7f680  InfraRemoteUsb::actionStartRemocon
0x8a7e4  InfraRemote::GetStartRemoconAndMakeMsg
0x8a820  InfraRemote::GetStartRemoconAndMakeMsg
0x8a848  InfraRemote::GetStartRemoconAndMakeMsg
0x9d184  InfraRemoteIP::saveStartRemoconParam
```

All five are in the remote-control (tethering) message path. The clearest one:

```
0x8a7e4  mov  w1, #0x170e
0x8a7e8  bl   MWF::ObjMsg::GetParam(uint)
...
0x8a848  mov  w1, #0x170e
0x8a84c  bl   MWF::ObjMsg::AddParam(uint, MWF::Param const&)
```

`GetStartRemoconAndMakeMsg` walks a block of consecutive parameter IDs (`0x1706`, `0x1707`,
`0x1708`, `0x170e`, …), reads each from the incoming message and copies it into the
outgoing one. It is a relay, not a decision. Note also that MWF parameter IDs are
namespaced per message type, so a numeric collision with the capture-info field is
expected and proves nothing on its own. Either way: read, copy, forward — no comparison
against 15, no clamp, no branch.

## `libInfraLensCommunicator.so` — fully disassembled

14,544 bytes, 923 instructions, 16 exported functions. The two that sound relevant:

| Function | Address | Size | Behaviour |
|---|---|---:|---|
| `LensCommunicator::GetMountedLensInfo` | `0x1c68` | 700 B | All IPC error handling. Copies cached fields into the output struct. No classification. |
| `LensCommunicator::GetSuopportedCommandIds` (Sony's spelling) | `0x1bac` | 188 B | Returns a fixed command-ID array. No conditionals. |

The rest is message plumbing: `InitCmd`, `FinalizeCmd`, `StartEvt`, `SndSyncMsg`,
`ReqTranserCmp`, `ReadBackup`, `SetInvalidCmd`, `OsalSyncRcvMsgCb`.

This library is a message-passing wrapper to the lens controller. There is no E-mount state
machine and no lens-class test in it — no `movz #0x8000` and no `movz #0xC000` anywhere in
the file, so the ID-range test documented by E-mount-protocol-RE is not performed here.

## `libInfraRemoteShooting.so` (151,672 bytes)

Zero hits for `mov #0x170e`, `mov #0x7FFF`, `mov #0xC000`, `cmp #15`, `cmp #30`. Not
involved.

## `libInfraPtpControl.so` (165,352 bytes)

Not fully disassembled; it contains seven `0xC000` literals, which are PTP opcode
constants rather than a lens-ID range test. Low priority, no burst-rate logic.

## The two `0x7FFF` constants in `libInfraRemote.so`

```
0xb01a4  MrpwDeviceManager::GetConnectDIBOX
0xb01c4  MrpwDeviceManager::GetConnectDIBOX
```

`0xb0178` reads two configuration values and defaults to `0x7FFF` — "no upper bound" —
when a lookup fails. This is a config fallback, not a lens range check.

## The seven `cmp w?, #15` sites in `libInfraRemote.so` — the last candidates

This was the final open item. All seven are now decoded, each in its own function, each
with its surrounding context. `scripts/find_cmp.py <file> 15` reproduces the list;
`scripts/disas_arm64.py <file> --around 0xADDR --context 12 --resolve-strings` shows the
context.

| # | Address | Function | What the 15 is |
|---|---|---|---|
| 1 | `0xba924` | `MrpwObjectManager::GetFileDataWithObjInfo` | PTP data-phase length: must be > 15, then 16 is subtracted as the header size |
| 2 | `0xc7338` | `MrpwBaseLookManager::RequestBaseLookImport` | `u16` count, 1–16 valid (base-look slots) |
| 3 | `0xd1a1c` | `MrpwOSDImageManager::GetOSDImage` | same shape as #1 — data-phase length, subtract 16 |
| 4 | `0xd3004` | `MrpwSceneFileManager::RequestSceneLoad` | scene index, 1–16 valid |
| 5 | `0xd35c8` | `MrpwSceneFileManager::RequestDownloadSceneFile` | scene index, 1–16 valid |
| 6 | `0xee420` | `MrpwSDIOOpenSession::ResponseFunction` | PTP session state → response code |
| 7 | `0xee528` | `MrpwOpenSession::ResponseFunction` | PTP session state → response code |

Sites 1, 3, 4, 5 and 2 are the same four-instruction shape:

```
sub  wN, wN, #1        ; or the length form
cmp  wN, #0xf
b.ls <valid>           ; value in 1..16 (or > 16 for the length form)
```

Sites 6 and 7 are PTP session open, and the "15" is an internal session state:

```
0xee418  cmp  w20, #4          ; status 4
0xee41c  b.eq 0xee434          ;   -> w20 = 0x201D  PTP SessionAlreadyOpened
0xee420  cmp  w20, #0xf        ; status 15
0xee424  b.eq 0xee48c          ;   -> w20 = 0x201E  PTP SessionNotOpen
0xee428  mov  w21, #0
0xee42c  mov  w20, #0x2001     ; default 0x2001   PTP OK
0xee43c  bl   MrpwProtocolManager::openSession
```

The surrounding function calls `MrpwDebugManager::Print`, `MrpwSessionManager::OpenSession`
and `MrpwProtocolManager::openSession` — it is the PTP/IP session handshake, nothing to do
with frame rates. There is also **no `cmp #30` anywhere in the library**.

**None of the seven is burst-related.** The userspace hypothesis is closed.

## The kernel and its modules

Because `nflasha5` turned out to contain a kernel image rather than only a device tree
(see [`../docs/partition-map.md`](../docs/partition-map.md#nflasha5-is-not-just-a-device-tree)),
the same searches were run one layer down.

### Kernel `Image` (7,078,400 bytes at `nflasha5+0x11200`)

| Search | Result |
|---|---|
| printable strings containing `lens` | 0 |
| printable strings containing `sensor` | 0 |
| printable strings containing `burst` | 5 — all `printk_ratelimit_burst`, `message_burst`, `error_burst`, networking counters |
| printable strings containing `fps` | 6 — all `fpsimd` (floating-point/SIMD), plus `snps,...lfps_quirk` |
| `15fps` | 0 |

This is a stock Sony CE Linux 4.9 arm64 kernel. It has no lens-identity logic.

(An earlier note pointed at `IMX30`, `IMX40`, `IMX50` strings elsewhere in `nflasha5` as
sensor drivers. They are not: they sit next to `CameraUnitMetadataSet` and
`CaptureGammaEquation` and are XDCAM recording-format labels.)

### Kernel modules (`nflasha15:/kmod`, 123 files)

| Search | Result |
|---|---|
| `lens` | only `upm.ko` (470,528 bytes): `UPM_TSK_LENS_PWR_EXC_FACTOR`, `BF_KEY_LENS_APO`, `k_upm_init_lens_power_exclusion` — lens **power** management |
| `accy` | only `usb_portMonitor.ko`: `usb_typec_accy_init` — USB Type-C accessory detect |
| `burst` | `g_webcam.ko`, `usb_f_uvc.ko`, `wlan.ko` — USB video bulk-transfer bursts and WiFi, not stills |
| `E-mount` / `emount` | 0 |

No module contains a lens-class test or a burst-rate decision.

## What the pattern scan of `libInfraRemote.so` found

```
mov w?, #0x170e (burstFps param):  5 hits — 0x7f680 0x8a7e4 0x8a820 0x8a848 0x9d184
mov w?, #0x7FFF (below Sony range): 2 hits — 0xb01a4 0xb01c4
cmp w?, #15:                        7 hits — 0xba924 0xc7338 0xd1a1c 0xd3004 0xd35c8
                                            0xee420 0xee528
cmp w?, #30:                        0 hits
```

All accounted for above.

## Reopened: the gate framing was probably wrong

A second pass with an xref engine found that parameter and caution IDs are *table indices*,
that `SetData_burstFps` is never called at all, and that the behaviour is modelled as
drive-mode `LIMITED`/`NON_LIMITED` variants rather than a numeric cap. Read
[`restriction-model.md`](restriction-model.md) before treating the conclusion below as
final: the searches are correct, but "the gate is downstream" should be restated as "the
removal of the Hi+ mode happens where we have not yet looked".

## Conclusion

**The Linux userspace of the A1 does not enforce the stills burst 15 fps cap.** Parameter
`0x170e` is written once, at capture-info construction, and read only to be copied into
messages or logged. No code compares it, branches on it, or caps it. The kernel and all
123 modules are likewise free of any lens-ID or burst-rate decision.

The gate is therefore downstream of everything in `BODYDATA.DAT`: in the CXD90057's
factory-flashed boot firmware, or on the sensor MCU that the body talks to over SPI. That
firmware is not part of the user-updatable package and cannot be reached by patching a
`.dat`.

## What's left

Three paths, all hardware-level:

1. **JTAG/SWD on the CXD90057** — set a breakpoint on the SPI transmit register, trigger a
   burst, capture what the body sends the sensor and what the sensor answers.
2. **Logic analyzer on the SPI bus** — compare the exchange with a whitelisted lens
   attached versus a third-party one. The difference is the enforcement signal.
3. **Collaboration with [ArcaneLantern](https://github.com/ArcaneLantern)** — they have a
   RAM-write execution framework for 12 bodies and no A1 hardware. This userspace map is
   exactly what they lack.

A fourth, cheaper path: `nflasha5` contains 280+ MB of payload beyond the kernel image
(including an ELF at `0x618B200`) that has not been disassembled. It is the only
substantial unexamined code in the package and should be looked at before concluding the
boundary is reachable only through JTAG.
