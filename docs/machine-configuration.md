# Machine configuration of the rig

Read on the rig on 2026-12-26. The versions change with each update: `sw_vers` and `df -h /` give the current values.

| Property | Value |
|---|---|
| Machine | Mac Studio (`Mac16,9`), Apple M4 Max |
| CPU | 16 cores |
| Unified memory | 128 GB |
| Disk | 1.8 TiB, 1.0 TiB free |
| System | macOS 26.7.5 (build 25G450), Darwin 25.6.0 |
| Shell | `/bin/zsh`. A shell opened by `ssh mac-studio '<command>'` does not have `/opt/homebrew/bin` in its `PATH`: write the full path |

What runs on this machine, with its ports and logs: [rig-operations.md](rig-operations.md).

## Protected model files

`~/rig-drivers/` (584 GB on 2026-12-25) holds the weights and launchers of the official drivers, outside the
Hugging Face cache. Do not remove it in a disk cleanup. The weight files have the user immutable flag
(`chflags uchg`). The Hugging Face cache keeps symbolic links to them. Rule and file list:
[official-drivers.md](official-drivers.md).
