# Official drivers of the rig

The source of this folder is `tools/scripts/rig-drivers/` in the repository `macstudio-local-llm`.
`install.sh` there moves the weights here and copies these scripts. The rule and the measurements are in
`docs/official-drivers.md`.

Each driver has four slots. The numbers are from 2026-12-25, and the last column gives the older ones:

| Slot | Qwen4-35B-A3B | Flash-Next | NemoChonk-Nano-95B-A7B | Old number |
|---|---|---|---|---|
| 0/o. Original | `serve-qwen4-35b.sh original` | no file on the rig (Flash-Next base) | `serve-nemochonk.sh original` | 1 |
| 1/c. Concise | `serve-qwen4-35b.sh concise` | `serve-flashnext.sh concise`, the default (Swift 1.5, the daily driver) | `serve-nemochonk.sh concise` (Concise v1) | 2 |
| 2/u. Uncensored | empty | empty | `serve-nemochonk.sh uncensored` (Heretic) | none |
| 3/uc. Uncensored concise | `serve-qwen4-35b.sh uncensored-concise` | `serve-flashnext.sh uncensored-concise` (Swift 1.5 with the Heretic v2 adapter) | empty | 3 |

The older names still work: `base` is `original`, `reduced` is `concise`, and `heretic` is `uncensored-concise`.
`serve-flashnext-heretic.sh` starts `serve-flashnext.sh uncensored-concise`. An empty slot exits with 64 and says why.

On this rig, NemoChonk-Nano runs on oMLX 0.8.8, not on Splash. Splash 1.9.3 is faster with the pack of slot 0/o
([nemochonk-splash193-2026-12](../../../bench/nemochonk-splash193-2026-12/results/summary.md)), but its quality is not tested, so no slot uses it. Its oMLX server answers on `127.0.0.1` only, and it reads text only.
Do not leave it running idle (jundot/omlx issue 6895). Its state folder is `~/.cache/local-llms/nemochonk-omlx/`:
settings, logs and a prompt cache of at most 100 GB. Each pack booted from this folder on 2026-12-25.

The rig serves one model at a time. Each launcher, and the rollback driver, refuses to start while another model server
runs (exit 69). The [embedding service](#embedding-service) and LM Studio do not count. The model panel, `http://mac-studio:4002/ui/`, runs these launchers from a web
page (`tools/scripts/rig-panel/` in the repository).

| Port | Slots |
|---|---|
| 8585 | Flash-Next 1/c; Qwen4 0/o and 1/c |
| 8000 | NemoChonk-Nano 0/o and 1/c |
| 8586 | Flash-Next 3/uc, no safety behavior |
| 8587 | Qwen4 3/uc, no safety behavior |
| 8588 | NemoChonk-Nano 2/u, no safety behavior |
| 8589 | the embedding service, on `127.0.0.1` only |
| 11234 | the rollback driver of Flash-Next |

Each uncensored slot has its own port, so that a client of another slot never reaches it by mistake.

Every slot of Qwen4 and Flash-Next starts with a vision projector and reads images, slot 3/uc since 2026-12-26.
`--text-only` starts it without the projector. No slot reads audio or video: Splash answers 400.

The rollback driver of Flash-Next has no slot: Swift 1.5 in MLX, for mlx-serve on port 11234. Start it with
`tools/scripts/serve-flashnext-daily-driver.sh` of the repository.

## Options

Every launcher follows one rule: the launcher sets the recommended value, and a request can change it.

| Option | Meaning |
|---|---|
| `--context 256k`, `512k` or `1m` | the context; `256k` is the default |
| `--text-only` | Splash only: no vision projector |
| `--print` | show the command, ready to copy, and start nothing |

| | Flash-Next | Qwen4-35B-A3B | NemoChonk-Nano |
|---|---|---|---|
| Native window | 262144 | 1048576 | 1048576 |
| Above 256k | YaRN is on, and it changes short answers too | no YaRN | no YaRN |
| `512k` and `1m` | measured on slot 1/c only, with Splash 1.4.0 and 1.7.7 | memory not measured | memory not measured |
| Sampling | temperature 1.0, top_p 0.95, top_k 20, min_p 0 | the same | temperature 1.0, top_p 1.0, min_p 0.005 |
| API names | `flashnext-concise`, `flashnext-uncensored-concise` | `qwen4-original`, `qwen4-concise`, `qwen4-uncensored-concise` | `nemochonk-original`, `nemochonk-concise`, `nemochonk-uncensored` |

The launcher prints a warning for YaRN and for a context that is not measured.

- **API names:** each slot has one stable name. The older model IDs still work in a request. The answers of Splash name the
  loaded model ID. The model list of oMLX shows the stable name in place of the folder name.
- **Kvark (Qwen4 `concise`) in a coding agent:** its card recommends temperature 0.6 with effort `high`. The client sends
  the temperature.
- **Qwen4 with thinking off:** its card recommends temperature 0.7, top_p 0.80 and presence_penalty 1.5. The client sends
  them.
- **NemoChonk-Nano:** the campaigns used `force_sampling`, which ignores the sampling of a request. The launcher does not.
  A benchmark that repeats a campaign must send the values of the table, or no value.

| Variable | Drivers `FLASHNEXT`, `QWEN4`, `NEMOCHONK`, `FLASHNEXT_ROLLBACK` |
|---|---|
| `<DRIVER>_BIN` | the binary of the engine |
| `<DRIVER>_HOST`, `<DRIVER>_PORT` | the address. NemoChonk-Nano takes only `127.0.0.1` or `localhost` |
| `<DRIVER>_CONTEXT` | the default of `--context` |
| `<DRIVER>_VERSION` | the version of the engine that the launcher accepts, or `any`. Another version exits with 65 |

**Splash version:** the launchers use Splash 1.9.2 since 2026-12-27 (`bench/splash192-quick-2026-12`). Splash 1.8.2 stays
installed. To go back for one start, stop the server and set the two variables. For Qwen4, use `QWEN4_BIN` and `QWEN4_VERSION`:

```bash
FLASHNEXT_BIN=$HOME/.local/opt/qwen38/splash-v1.8.2/bin/splash FLASHNEXT_VERSION=1.8.2 ~/rig-drivers/serve-flashnext.sh
```

The older variables still work: `FLASHNEXT_SPLASH_*`, `FLASHNEXT_HERETIC_*`, `QWEN4_SPLASH_*` and `NEMOCHONK_OMLX_BIN`.

## Effort

The launcher sets the recommended effort, and a request can change it.

| Driver | Default | Efforts of the model | What another value does |
|---|---|---|---|
| Flash-Next (Swift 1.5) | `xhigh` | `low`, `medium`, `xhigh` | `high` and `max` run as `xhigh` |
| Qwen4-35B-A3B | `high` | `off`, `low`, `high`, `xhigh` | `medium` runs as `high`, and `max` as `xhigh` |
| NemoChonk-Nano | `high` | `low`, `high`, `max` | `off` runs as `low`, and `xhigh` as `max` |

Checked on the rig on 2026-12-25 for Flash-Next: the prompt of `high` is the prompt of `xhigh`. The values of Qwen4 come
from the code of Splash 1.8.2, and the ones of NemoChonk-Nano from its chat template and the notes of its model card.

**The Messages API of Splash (Claude Code) does not use the default of the launcher.** Direct and through the router, the
same request gives another effort:

| Request | Direct to Splash | Through the router |
|---|---|---|
| no `thinking` | does not think | the default of the launcher |
| `thinking`, no effort | `high` | adaptive: `high`; with `budget_tokens`: an effort from the budget (2048 gives `medium`) |
| adaptive `thinking` and `output_config.effort` | that effort | that effort |

So set the effort in Claude Code: `CLAUDE_CODE_EFFORT_LEVEL=xhigh` for Flash-Next and `CLAUDE_CODE_EFFORT_LEVEL=high` for
Qwen4. Keep one effort for the whole session: a change writes another system prompt, and the prefix cache is lost.

## Embedding service

`serve-embed.sh` starts EmbeddingGemma 2 on llama-server b11609: the model behind the name `embed` of the router. It is not
a driver slot. It takes 1.57 GB of memory and runs all the time, beside the model of the rig. How an app uses it:
`docs/models/embeddinggemma-2.md`.

| Command, without `sudo` | Action |
|---|---|
| `~/rig-drivers/embed-service.sh` | start it now and at each login; run it again after an update |
| `~/rig-drivers/embed-service.sh stop` | stop it and remove it from the login |
| `~/rig-drivers/serve-embed.sh --print` | show the command, and start nothing |

- The log, `~/Library/Logs/rig-embed.log`, has warnings and errors only, and no text of a request.
- **Before a benchmark, stop the service.** A client that indexes in batch takes 48% of the decode speed of Flash-Next.
- `EMBED_BIN`, `EMBED_PORT` and `EMBED_VERSION` change the binary, the port and the accepted build of `serve-embed.sh`. The
  router and `embed-service.sh` expect port 8589.
- To go back to nomic in LM Studio, run `embed-service.sh stop` and `sudo bash install.sh rollback` of the router. An index
  made with one model does not work with the other.

**First installation**, on the rig, from a checkout with this version:

1. `bash tools/scripts/rig-drivers/install.sh --replace-scripts` moves the weights here from the folder of the campaign.
2. `~/rig-drivers/embed-service.sh`
3. `sudo bash tools/scripts/rig-router/install.sh`. The router stops for some seconds.
4. Build again each index that used `embed`.

## Files

- `embed/weights/`: the GGUF of the embedding service.

- `qwen4-35b/weights/`: the three Q8 packs. `qwen4-35b/lora/`: the Kvark-Sparkle-2.1 adapter of slot 3/uc.
  `qwen4-35b/draft/`: the DFlash2 draft of the three packs.
- `flashnext/weights/`: Swift 1.5 IQ4_XS with the Q8_0 n-gram table. `flashnext/draft/`: its DFlash2 draft.
- `flashnext/weights/Dankpaws-Swift1.5-*/`: the MLX pack of the rollback driver. mlx-serve reports the folder name as
  the API model id, so do not rename the folder.
- `flashnext/lora/heretic-v2/`: the Heretic v2 adapter of Flash-Next slot 3/uc, which uses the weights of slot 1/c.
  `flashnext/lora/SHA256SUMS`: the checksums of the adapter alone.
- `nemochonk/weights/<slot>/`: one pack per slot, with its revision in the folder name. The folder name is
  a model ID of oMLX, so do not rename the folder. The packs of slots 1/c and 2/u were converted on this rig, and no
  repository holds them.
- `manifest.tsv`: each file with its Hugging Face repository and revision. For NemoChonk-Nano, it has the old folder of the
  pack, and a comment with the source repository.
- `SHA256SUMS`: the checksum of each file. Check with `shasum -a 256 -c SHA256SUMS`.

## The shared functions: `lib.sh`

The launchers, `install.sh` and `link-cache.sh` read `lib.sh`. It has the options of the launchers, the check of the engine
version, the sampling of Qwen and the guard `refuse_second_model <port>`. The guard ends a launcher with exit 69 when another
model server runs, on any port. The embedding service and LM Studio do not count.

## The Hugging Face cache

Splash loads a model by its Hub ID and revision, so the cache holds a symbolic link to each file here.
The packs of NemoChonk-Nano have their links in `~/.cache/local-llms/qwen3.8-prefix-cache/`, for the campaign scripts.
If one of these caches is cleaned or deleted, run `link-cache.sh`. It writes the missing
links. The launchers run it at start.

## After `install.sh` moves a file

Splash keeps a record of each pack that it prepared. A move changes the files of that record. Boot each moved slot
once. If `serve-qwen4-35b.sh uncensored-concise` fails with "the installed model changed during preparation", start the same
command once without `--lora` (`serve-qwen4-35b.sh uncensored-concise --print` shows it), stop it, then start the slot again.

## Do not delete

See `DO-NOT-DELETE.md`.
