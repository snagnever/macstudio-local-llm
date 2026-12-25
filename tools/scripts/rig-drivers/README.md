# Official drivers of the rig

The source of this folder is `tools/scripts/rig-drivers/` in the repository `macstudio-local-llm`.
`install.sh` there moves the weights here and copies these scripts. The rule and the measurements are in
`docs/official-drivers.md`.

Each driver has four slots. The numbers are from 2026-12-25, and the last column gives the older ones:

| Slot | Qwen4-35B-A3B | Flash-Next | NemoChonk-Nano-95B-A7B | Old number |
|---|---|---|---|---|
| 0/o. Original | `serve-qwen4-35b.sh base` | no file on the rig (Flash-Next base) | `serve-nemochonk.sh original` | 1 |
| 1/c. Concise | `serve-qwen4-35b.sh reduced` | `serve-flashnext.sh` (Swift 1.5, the daily driver) | `serve-nemochonk.sh concise` (Concise v1) | 2 |
| 2/u. Uncensored | empty | empty | `serve-nemochonk.sh uncensored` (Heretic) | none |
| 3/uc. Uncensored concise | `serve-qwen4-35b.sh heretic` | `serve-flashnext-heretic.sh` (Swift 1.5 with the Heretic v2 adapter, port 8586) | empty | 3 |

NemoChonk-Nano runs on oMLX 0.8.8, not on Splash. Its server answers on `127.0.0.1:8000` only, and it reads text only.
Do not leave it running idle (jundot/omlx issue 6895). Its state folder is `~/.cache/local-llms/nemochonk-omlx/`:
settings, logs and a prompt cache of at most 100 GB. Each pack booted from this folder on 2026-12-25.

The rig serves one model at a time. Stop the running server before you start another slot. Flash-Next slot 3/uc uses
port 8586 and NemoChonk-Nano uses 8000. The other slots use 8585. Slots 2/u and 3/uc of each driver have no safety
behavior.

Slots 0/o and 1/c of Qwen4 and slot 1/c of Flash-Next start with their vision projector and read images.
`--text-only` starts them without it. Slot 3/uc reads text only.

The rollback driver of Flash-Next has no slot: Swift 1.5 in MLX, for mlx-serve on port 11234. Start it with
`tools/scripts/serve-flashnext-daily-driver.sh` of the repository.

## Access from other machines

Every server listens on `127.0.0.1`. None of them asks for a key, so the local network must not reach them. Run this
once on the rig to publish the ports to the tailnet. Tailscale keeps the setting after a restart:

```bash
tailscale serve --bg --tcp 8585 tcp://127.0.0.1:8585
tailscale serve --bg --tcp 8586 tcp://127.0.0.1:8586
```

The addresses are `http://mac-studio:8585/v1` and `http://mac-studio:8586/v1`. The launchers pass
`--allowed-host mac-studio`, because Splash answers 403 to a name that it does not know. Apps use the router on port
4000, which asks for a key. `tailscale serve --tcp=8585 off` removes one port.

The ports 8000 (oMLX) and 11234 (mlx-serve) have no tailnet address. From another machine, use
`ssh -L 8000:127.0.0.1:8000 vitor@mac-studio`.

## Files

- `qwen4-35b/weights/`: the three Q8 packs. `qwen4-35b/lora/`: the Kvark-Sparkle-2.1 adapter of slot 3/uc.
  `qwen4-35b/draft/`: the DFlash2 draft of the three packs.
- `flashnext/weights/`: Swift 1.5 IQ4_XS with the Q8_0 n-gram table. `flashnext/draft/`: its DFlash2 draft.
- `flashnext/weights/Dankpaws-Swift1.5-*/`: the MLX pack of the rollback driver. mlx-serve reports the folder name as
  the API model id, so do not rename the folder.
- `flashnext/lora/heretic-v2/`: the Heretic v2 adapter of Flash-Next slot 3/uc, which uses the weights of slot 1/c.
  `flashnext/lora/SHA256SUMS`: the checksums of the adapter alone.
- `nemochonk/weights/<slot>/`: one pack per slot, with its revision in the folder name. oMLX reports the folder name as
  the API model id, so do not rename the folder. The packs of slots 1/c and 2/u were converted on this rig, and no
  repository holds them.
- `manifest.tsv`: each file with its Hugging Face repository and revision. For NemoChonk-Nano, it has the old folder of the
  pack, and a comment with the source repository.
- `SHA256SUMS`: the checksum of each file. Check with `shasum -a 256 -c SHA256SUMS`.

## The Hugging Face cache

Splash loads a model by its Hub ID and revision, so the cache holds a symbolic link to each file here.
The packs of NemoChonk-Nano have their links in `~/.cache/local-llms/qwen3.8-prefix-cache/`, for the campaign scripts.
If one of these caches is cleaned or deleted, run `link-cache.sh`. It writes the missing
links. The launchers run it at start.

## After `install.sh` moves a file

Splash keeps a record of each pack that it prepared. A move changes the files of that record. Boot each moved slot
once. If `serve-qwen4-35b.sh heretic` fails with "the installed model changed during preparation", start the same
command once without `--lora` (`serve-qwen4-35b.sh heretic --print` shows it), stop it, then start the slot again.

## Do not delete

See `DO-NOT-DELETE.md`.
