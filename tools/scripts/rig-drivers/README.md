# Official drivers of the rig

The source of this folder is `tools/scripts/rig-drivers/` in the repository `macstudio-local-llm`.
`install.sh` there moves the weights here and copies these scripts. The rule and the measurements are in
`docs/official-drivers.md`.

Each main driver has three slots:

| Slot | Qwen4-35B-A3B | Flash-Next |
|---|---|---|
| 1. Base | `serve-qwen4-35b.sh base` | no file on the rig (Flash-Next base) |
| 2. Reduced thinking | `serve-qwen4-35b.sh reduced` | `serve-flashnext.sh` (Swift 1.5, the daily driver) |
| 3. Heretic + reduced thinking | `serve-qwen4-35b.sh heretic` | `serve-flashnext-heretic.sh` (Swift 1.5 with the Heretic v2 adapter, port 8586) |

The rig serves one model at a time. Stop the running server before you start another slot. Flash-Next slot 3 uses port
8586, the other slots use 8585. Slot 3 of each driver has no safety behavior.

Slots 1 and 2 start with their vision projector and read images. `--text-only` starts them without it. Slot 3 reads text
only.

The rollback driver of Flash-Next has no slot: Swift 1.5 in MLX, for mlx-serve on port 11234. Start it with
`tools/scripts/serve-flashnext-daily-driver.sh` of the repository.

## Files

- `qwen4-35b/weights/`: the three Q8 packs. `qwen4-35b/lora/`: the Kvark-Sparkle-2.1 adapter of slot 3.
  `qwen4-35b/draft/`: the DFlash2 draft of the three slots.
- `flashnext/weights/`: Swift 1.5 IQ4_XS with the Q8_0 n-gram table. `flashnext/draft/`: its DFlash2 draft.
- `flashnext/weights/Dankpaws-Swift1.5-*/`: the MLX pack of the rollback driver. mlx-serve reports the folder name as
  the API model id, so do not rename the folder.
- `flashnext/lora/heretic-v2/`: the Heretic v2 adapter of Flash-Next slot 3, which uses the weights of slot 2.
  `flashnext/lora/SHA256SUMS`: the checksums of the adapter alone.
- `manifest.tsv`: each file with its Hugging Face repository and revision.
- `SHA256SUMS`: the checksum of each file. Check with `shasum -a 256 -c SHA256SUMS`.

## The Hugging Face cache

Splash loads a model by its Hub ID and revision, so the cache holds a symbolic link to each file here.
If the cache is cleaned or deleted, run `link-cache.sh`. It writes the missing links. The launchers run it at start.

## After `install.sh` moves a file

Splash keeps a record of each pack that it prepared. A move changes the files of that record. Boot each moved slot
once. If `serve-qwen4-35b.sh heretic` fails with "the installed model changed during preparation", start the same
command once without `--lora` (`serve-qwen4-35b.sh heretic --print` shows it), stop it, then start the slot again.

## Do not delete

See `DO-NOT-DELETE.md`.
