# Model panel of the rig

A web page that shows the model that runs on the rig, and starts, stops and changes it: <http://mac-studio:4002/ui/>. It is
[llama-swap](https://github.com/mostlygeek/llama-swap) v286. Each entry is one slot of
[docs/official-drivers.md](../../../docs/official-drivers.md), and its button runs the launcher of that slot in
`~/rig-drivers/`.

| Page | Address | Use |
| --- | --- | --- |
| Model panel (this directory) | `http://mac-studio:4002/ui/` | start, stop and change the model; the output of its server |
| [Router panel](../rig-router/README.md#web-panel) | `https://mac-studio.<tailnet>.ts.net:4001/ui/` | requests, use and keys of the apps |

**The apps do not use this address.** They stay on the router, `http://mac-studio:4000/v1`, which calls the ports of the
model servers itself. The router uses the model that the panel started. Its names for each slot are in the description of
the model in the panel.

## Use

Open the page on a device of the tailnet and sign in with the key. This command, on a Mac with SSH to the rig, copies it:

```bash
ssh vitor@mac-studio 'cat ~/.config/rig-panel/panel.key' | pbcopy
```

- **Load** starts a model. When there is no room beside the models that run, the panel stops one or more of them first and
  waits for their end.
- **Unload** stops the model.
- **Lock** refuses each load until Unlock, for example during a benchmark. A restart of the panel removes the lock.
- **Playground** sends a test message to a model. It loads that model first, so it can stop the one that runs.
- **Open model server** (the arrow beside each model) loads the model too, and then shows an empty or "not found" page. No
  slot has a page of its own.

## Two models at the same time

The panel uses the `capacity` router of llama-swap. Each model declares its memory in `config.yaml`, and the panel keeps
together what fits in 96 GiB. llama-swap adds these numbers and measures nothing.

| Entry | Declared memory | Runs beside |
| --- | ---: | --- |
| Each slot | 96 GiB | no other text model |
| Qwen4 original or concise, "shared memory" | 48 GiB | Qwen4 uncensored concise, "shared memory" |

- **A shared entry is the same slot with `--max-memory 48G` in Splash.** Without that limit the Splash cache takes the free
  memory: Qwen4 Q8 reached 108.6 GB of wired memory in `bench/qwen4-kvark-tbench-2026-12`. The limit leaves less room for the
  prompt cache. Its effect on the speed is not measured. For one model only, use the normal entry.
- **Original and concise cannot run together:** they use the same port, 8585.
- **NemoChonk beside Qwen4 is not allowed.** NemoChonk reached 71.4 GB of wired memory at 256K, and with the 48 GiB (51.5 GB)
  of Qwen4 the sum is about 123 GB. The campaigns accept 110 GB. **Flash-Next** alone reached 108.5 GB.
- Both models use the same GPU, so each one is slower while the two answer.

To allow another pair, give both launchers a `--shared` limit, measure the memory of the pair, and then change `capacities`.
`tools/tests/test_rig_panel.py` fails when a declared number is not the limit of the engine.

## Limits

- **A change of model cuts the work of the apps.** The panel sees no request of the router, so it does not wait for them.
  Splash gives a running request 5 s to end.
- **While slot 0/o or an uncensored slot runs, `any` goes to ChatGPT and `local` gives an error.** Ask for the slot by its
  router name.
- **The panel shows only the models that it started.** A model that was started from a shell stays "stopped" in the panel, and
  its port is in use: Load fails with "stop the running server first" in the log of the model. Stop that server in its
  shell, then use the panel.
- **A restart of the panel stops the model that it started.** `install.sh` refuses to restart it then (exit 75).
- **After a restart of the Mac no model runs** until a person loads one. The panel starts when the owner logs in.
- **A benchmark** starts its own server. Unload the model first, and lock the panel.
- **NemoChonk-Nano:** the panel shows "ready" before the weights are in memory. The first request loads them. Do not leave
  it idle (jundot/omlx issue 6895).

## Install

On the rig, from a copy of this directory, without `sudo`. The launchers must be in `~/rig-drivers/`
([rig-drivers](../rig-drivers/README.md)).

1. `bash install.sh --print` shows each action and changes nothing.
2. `bash install.sh`
3. Publish to the tailnet (the command is in `/Applications/Tailscale.app/Contents/MacOS/Tailscale`):

   ```bash
   tailscale serve --bg --http=4002 http://127.0.0.1:4002
   ```

   Use HTTP and the name `mac-studio`. The panel sends the name in the address to Splash, and Splash answers 403 to the full
   name of an HTTPS certificate: the Playground then fails. The tailnet encrypts the traffic. The IP address gives 404.

`bash install.sh stop` stops the panel and removes it from the login. `tailscale serve --http=4002 off` closes the address.

## Protection

- The panel listens on `127.0.0.1`, and only the tailnet reaches it. Each action needs the key.
- The key is random (256 bits), in a file of mode 600. `auth.yaml` holds only its hash. The model servers do not get it.
- A person with the key can start and stop the models of `config.yaml` and send them messages. The panel cannot change
  `config.yaml`.
- The panel runs as the owner of the rig, not in a sandbox, because the launchers and the weights are in that home folder.
  A malicious release of llama-swap can read the files of the owner. So the version is fixed, and `install.sh` accepts one
  SHA-256 only.
- It keeps no text of a request or an answer. The log, `~/Library/Logs/rig-panel.log`, has the starts, the stops and the
  refused sign-ins.

To change the key: `bash install.sh new-key`. The panel and its model continue, and the old key and its open sessions stop
working in some seconds.

## Update

There is no automatic update. A new version waits 7 days, except for a security fix. v286 was two days old on 2026-12-25: it
fixes a model answer that could run a script in the session of the panel
([#1539](https://github.com/mostlygeek/llama-swap/pull/1539)).

1. Read the release notes. In `install.sh`, change `VERSION`, and `SHA256` to the line `darwin_arm64` of the checksum file of
   the release. The project publishes no signature of its builds, so this SHA-256 proves only that the file did not change later.
2. Run the tests. They start llama-swap with small servers in place of the models:

   ```bash
   PANEL_TEST_BIN=<path of the new llama-swap> uvx --with pytest --with pyyaml pytest tools/tests/test_rig_panel_live.py tools/tests/test_rig_panel.py
   ```

3. Unload the model in the panel, and run `bash install.sh` on the rig. The old program stays in `~/.local/opt/rig-panel/`.

**A new slot or a new port:** change `config.yaml` here in the same pull request as the launcher.
`tools/tests/test_rig_panel.py` fails when they differ.

## Files

- `config.yaml`: the models. `run-panel.sh`: the start. `install.sh`: installation and stop.
- On the rig: `~/.local/opt/rig-panel/`, `~/.config/rig-panel/` and `~/Library/LaunchAgents/local.rig-panel.plist`.

## Tested on the rig (2026-12-25)

- From the MacBook, the page opens and an address without the key gives 401. The local network cannot connect.
- With Flash-Next started from a shell: Load of Qwen4 failed with the message above, the panel showed no model, and
  Flash-Next continued.
- Real change of model, with the same request that the Load button sends. Each model answered a short question on port 8585.
  At no time did two engines run together (one sample per second).

  | Step | Time | Wired memory of the Mac |
  | --- | ---: | ---: |
  | Flash-Next from a shell, before the test | | 104.5 GB |
  | Stop that server (SIGTERM) | 1 s | 3.4 GB |
  | Load Qwen4 (concise) | 11 s | 44.7 GB |
  | Change to Flash-Next (concise), stop of Qwen4 included | 20 s | 75.9 GB |

  Each time is one measurement. The Mac had run Flash-Next just before, so a load after a restart can take longer.
- Not tested with real models: two shared slots together (only with small servers in their place), NemoChonk, the uncensored slots, Unload, and a change while an app waits for an answer.
