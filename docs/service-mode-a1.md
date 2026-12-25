# A1 service mode: Jiritsu read map and a read-only probe

*2026-12-25. The A1 no longer has to be present to get the service-mode side ready.*

The A1 kit already enters Sony's **Senser service mode** (USB `054C:0336`) and authenticates. It uses Jiritsu to
load helper code. The same session also supports a set of file commands; this note maps them and records a
read-only probe prepared for the camera.

## Jiritsu command table (A1 4.00 `libsencore.so`)

`libsencore.so` has 18 `@JIRITSU_*` records carrying group `0x1001`. Their wire opcodes are `0x4000 | id`:

| Opcode | Command |
|---:|---|
| `0x4001` | `JIRITSU_MODE` |
| `0x4002` | `JIRITSU_MOUNT` |
| `0x4003` | `JIRITSU_FORMAT` |
| `0x4004` | `JIRITSU_START` |
| `0x4005` | `JIRITSU_DEBUG` |
| `0x4006` | `JIRITSU_FIRMUP` |
| `0x4007` | `JIRITSU_SET_FILE` |
| `0x4008` | `JIRITSU_GET_FILE` |
| `0x4009` | `JIRITSU_FILE_DELETE` |
| `0x400a` | `JIRITSU_GET_FILELIST` |
| `0x400b` | `JIRITSU_GET_FILE_HASH` |
| `0x400c` | `JIRITSU_COMPARE_MEDIA` |
| `0x400d` | `JIRITSU_GET_VERSION` |
| `0x400e` | `JIRITSU_FACTORY` |
| `0x400f` | `JIRITSU_SET_FILE_PATH` |
| `0x4010` | `JIRITSU_SET_FILE2` |
| `0x4011` | `JIRITSU_GET_FILE2` |
| `0x4012` | `JIRITSU_FILE_DELETE2` |

The four file-path commands are the ones the A1 kit uses. The known-answer read of
`../../usr/share/pmbp/DeviceInfo.xml` proves that `SET_FILE_PATH`/`GET_FILE2` can leave `/tmp/jiritsu`
and reach at least `/usr/share`. Whether the same path reaches `/dev/nflasha*` is the first experiment.

`python3 scripts/a1_service_commands.py libsencore.so` extracts this table from the firmware.

Other Senser pFuncs (`0x10` ProductInfo, `0x20` FirmwareUpdate, `0x30` MiconAccess, `0x40` AdjustControl,
`0xff00` TestMode, `0xff01` FileControl, `0xff02` Sonar, `0xff03` MemoryDump) exist in the PMCA protocol.
The A1 4.00 `MiconAccessFunc` constructs a not-supported response and `FirmwareUpdateFunc` is an immediate return;
FileControl and MemoryDump support is untested. On an A7 III FileControl reads files and `/dev/nflasha*`; on an FX30
FileControl/MemoryDump return 128. That difference is why the probe tests FileControl independently.

## Read-only probe

`ArcaneLantern/a1-open-gate-test` (local branch `a1-3x3-mode-swap`) has
`windows/tools/camera_tests/CT7_service_read/a1_service_read.py` and a `SERVICE_MODE.md`:

- `--selftest` checks path mapping, the FileControl packet and the guard's refusals;
- `--dry-run` shows the plan for `--dump-missing`;
- `--go --firmware-shown 4.00 --dump-missing` enters service mode, authenticates, reads HASP and
  `JIRITSU_GET_VERSION`, tests `DeviceInfo.xml` through Jiritsu and FileControl, then reads `nflasha1`, `2`, `4`,
  `6`, `18` and, if present, `nflashaB0`/`B1`.

The guard allows only Jiritsu path reads and FileControl READ, plus HASP and `GET_VERSION`. It refuses writes,
deletes, format, firmware, mode/factory commands, and paths not named on the command line.

The A1 update package has no `nflasha1` (Updater), `nflasha2` (Setting), `nflasha4` (MPR backup), `nflasha6`
(Jiritsu) or `nflasha18` (LensData). A service-mode read would fill those gaps without a write. `nflasha2` and
`nflasha6` are the most interesting for hidden service/factory state; boot partitions would show whether the
sensor/CP loader has another home.

## Not yet known

- Whether Jiritsu's selected-path read reaches `/dev/nflasha*` on the A1.
- Whether FileControl is supported on the A1 (the probe answers this with a canary).
- Whether the A1 has `nflashaB0`/`B1` boot partitions.
- What `JIRITSU_FACTORY`, `MODE`, `DEBUG` and `START` do; they are state-affecting and stay out of the read-only
  guard.

No A1 was available. The tool and its offline checks are ready; the first live step is `--dump-missing` on hardware.
