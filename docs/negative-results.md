# Negative Results — FPS Gate Investigation

Every location checked, what was found, and why it isn't the gate. If you are chasing the
same 15 fps stills burst cap, these are the places **not** to look — with the evidence, so
you don't have to take it on faith.

Method: every claim below is a pattern search over the executable section of an ARM64
binary, a full disassembly, or a string scan, reproducible with the scripts in
[`../scripts`](../scripts). Addresses are virtual addresses.

## `appFw.so` — 87,727,872 bytes

| Search | Result | Meaning |
|---|---|---|
| callers of `SetData_burstFps` | 0 | dead code in v4.00 |
| `strb #0x1d` writes | 4 | all unrelated: `AudioMetaInfo::SetData_Mute`, `SysndRequest::SetData_Reserve`, `YcStateInfo::SetData_Colorimetry`, `HdmiVideoInfo::SetData_VideoSourceInfo` |
| `cmp #15` / `cmp #30` pairs within 200 bytes | 2 | both video framerate dispatch (`0x206400c`/`0x2064020`, `0x2ad3594`/`0x2ad35b8`) |
| `mov w?, #0x170e` (strict encoding) | 2 | both registration (`0x2f56d3c`, `0x2f57358`) |
| `adrp+ldr` from parameter table `0x9c3080` | 0 | the table is only referenced by its own meta pointer |

### The parameter table at `0x9c3080`

24-byte entries: `[name_ptr(8)][meta_ptr(8)][type(4)][flags(4)]`.

`PRM_lens_iris_drive_high_speed_mode_support` is entry 0,
`PRM_lens_iris_drive_silent_mode_support` is entry 1. Their meta pointers lead to 72-byte
records containing aperture values (`F14`, `F16`, `F18`, `F19`). So this is not a boolean
capability flag — it is an aperture threshold. If a gate lived here it would read
`if (aperture_min >= F16) cap_fps()`, not `if (flag) cap_fps()`, and nothing reads it.

### The limited drive mode table at `0x4db7840`

16-byte stride:

```
[0x4db7840] = 0x4478aa2  -> "LIMITED_OPT_HI"
[0x4db7850] = 0x4478afc  -> "LIMITED_OPT_MID"
[0x4db7860] = 0x4478b55  -> "LIMITED_OPT_LOW"
[0x4db78d8] = 0x45fa3e8  -> 0x2c, 0x2d
[0x4db78f8] = 0x4478afc  -> 0x02, 0x33
[0x4db7918] = 0x30971f9  -> 0x01, 0x27
```

`0x2c`, `0x2d`, `0x33` are persistence IDs for
`BKID_APP_SETTING_DRIVE_MODE_CONT_SHOOTING_LIMITED` and related flash keys. This is the
UI/settings side of "limited" drive modes, not a rate calculation. The strings
`DRIVE_MODE_LIMIT_CONTINUOUS_SHOOTING_HI_PLUS` and friends live in `.rodata` and are
looked up by name, not by numeric FPS.

## `libmpr.so` — 3,524,776 bytes

| Search | Result | Meaning |
|---|---|---|
| `mov w?, #0x170e` | 2 | byte-alignment coincidences at `0xa547d`, `0xce325` — the bytes are not on an instruction boundary |
| symbol `s_burst_count` | 1 | burst **count**, not rate |

## `libInfraLensCommunicator.so` — 14,544 bytes, fully disassembled

923 instructions, 16 exported functions, all message plumbing.

| Function | Address | Size | Behaviour |
|---|---|---:|---|
| `LensCommunicator::GetMountedLensInfo` | `0x1c68` | 700 B | IPC error handling and struct copy; no classification |
| `LensCommunicator::GetSuopportedCommandIds` | `0x1bac` | 188 B | fixed command-ID array; no conditionals |

There is no `movz #0x8000` and no `movz #0xC000` in the file, so the lens-ID range test is
not performed here, and no rate decision is made here.

## `libInfraRemote.so` — 1,333,240 bytes

| Search | Result | Meaning |
|---|---|---|
| `mov w?, #0x170e` | 5 (`0x7f680`, `0x8a7e4`, `0x8a820`, `0x8a848`, `0x9d184`) | all in the remocon (tethering) message path; read from one `MWF::ObjMsg` and copied into another — see [`../findings/fps-investigation.md`](../findings/fps-investigation.md) |
| `mov w?, #0x7FFF` | 2 (`0xb01a4`, `0xb01c4`) | `MrpwDeviceManager::GetConnectDIBOX`, config fallback meaning "no upper bound" |
| `cmp w?, #15` | 7 | all PTP protocol-layer — see below |
| `cmp w?, #30` | 0 | — |

### The seven `cmp #15` sites, decoded

| Address | Function | What the 15 is |
|---|---|---|
| `0xba924` | `MrpwObjectManager::GetFileDataWithObjInfo` | PTP data-phase length, must exceed 15, then 16 is subtracted |
| `0xc7338` | `MrpwBaseLookManager::RequestBaseLookImport` | `u16` count, 1–16 valid |
| `0xd1a1c` | `MrpwOSDImageManager::GetOSDImage` | PTP data-phase length, as `0xba924` |
| `0xd3004` | `MrpwSceneFileManager::RequestSceneLoad` | scene index, 1–16 valid |
| `0xd35c8` | `MrpwSceneFileManager::RequestDownloadSceneFile` | scene index, 1–16 valid |
| `0xee420` | `MrpwSDIOOpenSession::ResponseFunction` | internal session state → PTP response code |
| `0xee528` | `MrpwOpenSession::ResponseFunction` | same |

Five are two-instruction range checks (`sub w?, w?, #1` / `cmp w?, #0xf` / `b.ls`) or a
16-byte header subtraction. The other two are the PTP/IP open-session handshake mapping
state `4` to `0x201D` (already opened), `15` to `0x201E` (not open), and everything else to
`0x2001` (OK). None of them reads a frame rate.

Reproduce:

```bash
python3 scripts/find_cmp.py libInfraRemote.so 15
python3 scripts/disas_arm64.py libInfraRemote.so --around 0xee420 --context 12 --resolve-strings
```

## `libInfraRemoteShooting.so` — 151,672 bytes

Zero hits for `mov #0x170e`, `mov #0x7FFF`, `mov #0xC000`, `cmp #15`, `cmp #30`.
Not involved.

## `libInfraPtpControl.so` — 165,352 bytes

Not fully disassembled. Seven `0xC000` literals, which are PTP opcodes rather than a
lens-ID range test. No burst-rate logic.

## The kernel image

`nflasha5+0x11200`, 7,078,400 bytes, Linux 4.9.337-scel.

| Search | Result |
|---|---|
| `lens` strings | 0 |
| `sensor` strings | 0 |
| `burst` strings | 5, all `printk_ratelimit_burst` / `message_burst` / `error_burst` / UDP counter names |
| `fps` strings | 6, all `fpsimd` (floating point/SIMD) and one `snps,...lfps_quirk` PHY quirk |
| `15fps` | 0 |

## The 123 kernel modules

| Search | Result |
|---|---|
| `lens` | `upm.ko` only — `UPM_TSK_LENS_PWR_EXC_FACTOR`, `BF_KEY_LENS_APO`, `BF_KEY_LENS_DISCONNECT_APO`, `k_upm_init_lens_power_exclusion`; lens **power** management |
| `accy` | `usb_portMonitor.ko` only — `usb_typec_accy_init` / `_fin`, USB Type-C accessory detection |
| `burst` | `g_webcam.ko`, `usb_f_uvc.ko`, `wlan.ko` — USB video bulk bursts and WiFi |
| `E-mount` / `emount` | 0 |

## What this means

No code in `BODYDATA.DAT` — userspace, kernel, or module — enforces the stills burst cap.
Parameter `0x170e` is a report, not a control. The decision is made downstream, on the
sensor MCU or in the CXD90057's factory-flashed boot firmware, neither of which is
user-updatable.

That converts an unsolved problem into a located boundary: the remaining work is hardware
access, not more static analysis of this package.

## Not yet examined

`nflasha5` holds roughly 280 MB of payload after the kernel image, including an ELF object
at `0x618B200`, which has not been disassembled. It is the only substantial unexamined
code in the package. Anyone with more time than hardware should start there.
