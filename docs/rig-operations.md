# Operate the rig

What runs on the Mac Studio (`mac-studio` on the tailnet), where to see it, and what to do after a restart or a merge.
The rules for agents, such as who may use the rig, are in [AGENTS.md](../AGENTS.md#share-the-rig).

## The two panels

| Page | Address | Use it to | Sign in with |
|---|---|---|---|
| [Model panel](../tools/scripts/rig-panel/README.md) (llama-swap) | <http://mac-studio:4002/ui/> | see, load, change or unload the model of the rig | the key in `~/.config/rig-panel/panel.key` on the rig |
| [Router panel](../tools/scripts/rig-router/README.md#web-panel) (LiteLLM) | `https://mac-studio.<tailnet>.ts.net:4001/ui/` | see the requests and the use of each key, make a key for an app | `admin` and the password in `/var/llm-router/ui.password` (needs `sudo`) |

Both open only on a device of the tailnet. An app uses neither: its address is the router, `http://mac-studio:4000/v1`
([how to connect an app](local-llm-reference.md)).

## The rig command

`tools/scripts/rig.py` does the work of the model panel from a terminal. On the MacBook it runs on the rig over SSH, from the
checkout `~/LocalProjects/local-llms` there.

| Command | Use |
|---|---|
| `tools/scripts/rig.py status` | the model that runs and who started it, the campaigns, the memory, the embedding service and the router |
| `tools/scripts/rig.py list` | the slots; `*` marks the one that runs |
| `tools/scripts/rig.py load <slot>` | start a slot, for example `flashnext-concise`. The panel stops its running model first |
| `tools/scripts/rig.py unload` | stop the model of the panel |

- `load` and `unload` ask before they stop a running model. `--yes` answers that question.
- They refuse to act, also with `--yes`, while a campaign runs or while a model server runs that the panel did not start.
- To call it `rig` from any folder, run this once in the main checkout, not in a worktree: `ln -s "$PWD/tools/scripts/rig.py" ~/.local/bin/rig`

## Services and ports

| Port | Service | Starts | Log | Start or stop |
|---|---|---|---|---|
| 4000, 4001 | router and its database | with the Mac | `/var/llm-router/logs/` (needs `sudo`) | `sudo bash install.sh`, `sudo bash install.sh stop` in `tools/scripts/rig-router/` |
| 4002 | model panel | at login | `~/Library/Logs/rig-panel.log` | `bash install.sh`, `bash install.sh stop` in `tools/scripts/rig-panel/` |
| 8589 | [embedding service](../tools/scripts/rig-drivers/README.md#embedding-service) | at login | `~/Library/Logs/rig-embed.log` | `~/rig-drivers/embed-service.sh`, `~/rig-drivers/embed-service.sh stop` |
| 8585 to 8588, 8000 | the model that runs ([port of each slot](../tools/scripts/rig-drivers/README.md)) | **never by itself** | the model panel | the model panel, or a launcher of `~/rig-drivers/` |

## See what runs

`tools/scripts/rig.py status` gives a summary. This command lists the models and the services of the owner, and the scripts of a
campaign, also when the checkout on the rig is old. Both change nothing:

```bash
ssh vitor@mac-studio "lsof -nP -iTCP -sTCP:LISTEN | grep -E ':(1234|4002|8000|8080|8484|858[5-9]|11234) '; pgrep -fl 'bench/|scripts/(run-|chain-|queue)|run_queue|with_server'"
```

- No line with a port from 8585 to 8588, 8000, 8080, 8484 or 11234: no model runs. Campaigns use 8080 for llama.cpp and Strata, and
  8484 for mlx-dspark.
- The router belongs to another account, so it is not in the list. `curl -s http://127.0.0.1:4000/health/liveliness`, on the
  rig, answers "I'm alive!".
- A campaign with another script name does not show. Look at the sessions of the Claude app and at the
  [campaign tracker](https://snagnever.github.io/macstudio-local-llm/campaigns.html) too.

## After a restart of the Mac

1. Log in on the Mac. The panel and the embedding service start then. The router does not need the login.
2. Load the model, normally `flashnext-concise`: in the model panel, or with `tools/scripts/rig.py load flashnext-concise`.

Until step 2, `any` and `light` go to ChatGPT, and `local` gives an error.

## After a merge

A merge changes nothing on the rig. Update the checkout first: `git -C ~/LocalProjects/local-llms pull --ff-only`. Then run,
in that checkout, only the installer of what changed. `--print` shows the actions of each one and changes nothing.

| The merge changed | Run on the rig | It stops |
|---|---|---|
| `tools/scripts/rig-drivers/` | `bash tools/scripts/rig-drivers/install.sh --replace-scripts`. For the embedding service, then `~/rig-drivers/embed-service.sh` | nothing; the embedding service for some seconds |
| `tools/scripts/rig-panel/` | unload the model in the panel, then `bash tools/scripts/rig-panel/install.sh` | the model that the panel started |
| `tools/scripts/rig-router/` | `sudo bash tools/scripts/rig-router/install.sh`, by the owner | the router, for some seconds |

## When something fails

| Problem | Cause and solution |
|---|---|
| The name `mac-studio` does not resolve | [tailnet-dns.md](tailnet-dns.md) |
| The IP address gives 404 | the pages answer only to the name `mac-studio` |
| Load fails with "stop the running server first" | a model that a shell started has the port. Stop it in its shell |
| Load fails with exit 69 | another model server runs, for example the one of a campaign. Do not stop it before you ask |
| An app gets ChatGPT and not the local model | no model runs, or a slot that `any` does not use ([order](../tools/scripts/rig-router/README.md)) |
| The router fails after an update | `sudo bash install.sh rollback` in `tools/scripts/rig-router/` |
