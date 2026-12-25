# Model router of the rig

One address for every app that uses a model: `http://mac-studio:4000/v1`. The router is
[LiteLLM](https://github.com/BerriAI/litellm) 1.114.2. It reads the model name of a request and sends the request to
Splash or LM Studio on the rig, or to ChatGPT through the subscription. It starts and stops no model.

| Name | Order |
| --- | --- |
| `any` | Flash-Next, Qwen4 `reduced`, GPT-6.1 Terra |
| `any-fast` | the same; when 4 of its requests are running, the next one goes to Terra |
| `light` | Flash-Next, Qwen4 `reduced`, GPT-6 Luna |
| `local`, `vision-local` | Flash-Next, Qwen4 `reduced`, then an error; never the cloud |
| `uncensored` | the `heretic` variant that runs, then an error; never the cloud |
| `vision` | Terra |
| `embed` | nomic in LM Studio, then an error |
| `qwen-flash-next`, `qwen4`, `qwen-flash-next-heretic`, `qwen4-heretic` | only that local model |
| `terra`, `sol`, `astra`, `luna` | only that ChatGPT model |

`qwen4-max4` is internal: the second model of `any-fast`, with the same limit. The 4 of `any-fast` counts only the
requests to `any-fast`. `any` waits in the queue of Splash.

**Which model answered:** the `model` field of the answer has the real ID. The header
`x-litellm-attempted-fallbacks` is `0` when the first model answered.

**API formats:** OpenAI (`/v1/chat/completions`, `/v1/embeddings`) and Anthropic (`/v1/messages`). For Claude Code, set
`ANTHROPIC_BASE_URL=http://mac-studio:4000` (without `/v1`), put the client key in `ANTHROPIC_AUTH_TOKEN`, and set each
model variable to a name of the table, for example `local`. A `claude-*` name gives 400. `/v1/messages/count_tokens`
gives 404 with a local model, because Splash does not have it. LiteLLM sends a `/v1/messages` request to `/v1/responses`
of Splash.

A benchmark does not use the router: it calls port 8585.

## Install

On the rig, from a copy of this directory. Each `sudo` command needs the password of the owner.

1. `brew upgrade uv`. `install.sh` runs only uv 0.14.0 of Homebrew, from a copy that root owns, after a check of its
   SHA-256. For another version, check the new file against its bottle and change `UV_SHA256`.
2. `bash install.sh --print` shows each action and changes nothing.
3. `sudo bash install.sh`
4. Sign in to ChatGPT. The command shows an address and a code to open in a browser:
   `cd / && sudo -u _llmrouter /opt/llm-router/current/run-router.sh login`
5. Publish to the tailnet (the command is in `/Applications/Tailscale.app/Contents/MacOS/Tailscale`):

   ```bash
   for p in chat/completions messages embeddings models; do tailscale serve --bg --http=4000 --set-path=/v1/$p http://127.0.0.1:4000/v1/$p; done
   ```

   Do not publish all of `/v1`. LiteLLM also has administration routes there, such as `/v1/model/info` and
   `/v1/mcp/server`, and the client key opens them. An app that needs another path, such as `/v1/responses`, needs one
   more command. Use the name `mac-studio`: the IP address gives 404. If the name does not resolve on a Mac with
   AdGuard, read [docs/tailnet-dns.md](../../../docs/tailnet-dns.md).
6. `sudo cat /var/llm-router/client.key` shows the key for the apps. Put it in the key store of each app, not in a
   repository.

Then run `tools/scripts/rig-drivers/install.sh` of a version that has this directory, so the launchers on the rig start with images.

## Protection

| Risk | Limit |
| --- | --- |
| A malicious release | exact versions and hashes; `audit.py` compares each file with the source on GitHub |
| Code that a package runs during the installation | ready packages only (`--only-binary`) |
| A program of the owner that replaces `uv` before the installation | root runs its own copy of `uv`, with a known hash |
| A compromised package | own account without login, outside the group `staff`; code owned by root; a sandbox that hides `/Users` and lets the network reach only this Mac and port 443 |
| Another device on the network | the router listens on `127.0.0.1`; Tailscale publishes four paths of `/v1`, no administration route; a key is necessary |
| A client that sends the ChatGPT login to its own server | LiteLLM refuses `api_base` in a request; a test covers five forms of it |
| Private text in the log | the log has the route and the status, not the messages |

What stays open:

- `sudo bash install.sh` trusts this directory. A program that runs as the owner can change it before that command.
- `_rust.abi3.so` (60 MB) is compiled. It cannot be compared with its source.
- A compromised router can read the prompts, the client key and the ChatGPT login, and can send them out on port 443.
  If that happens: `sudo bash install.sh stop`, then end the session in the ChatGPT security settings.
- The key is the LiteLLM administrator key, because separate keys need a database. A program on the rig that has the key
  can use the administration routes on `127.0.0.1:4000`.
- Splash (8585, 8586) and LM Studio (1234) listen on every interface with no key, as before the router.

## Update

There is no automatic update. A new version waits 7 days, except for a security fix.

- **Every week:** `python3 -I audit.py --advisories`. Exit 1 means that a known vulnerability affects the installed
  versions; exit 2 means that the check could not run.
- **New version:** change `requirements.in`, then run `./update-lock.sh` and `python3 -I audit.py`. Make a venv from the
  lock in a temporary directory and run the live test:

  ```bash
  uv venv --python 3.14.7 "$TMPDIR/router-venv" && uv pip sync --python "$TMPDIR/router-venv/bin/python" --require-hashes --only-binary :all: requirements.lock && ROUTER_TEST_VENV="$TMPDIR/router-venv" uvx --with pytest --with pyyaml pytest ../../tests/test_rig_router_live.py ../../tests/test_rig_router.py
  ```

  Then copy the directory to the rig and run `sudo bash install.sh` again.
- **Go back:** `sudo bash install.sh rollback`. The code and the configuration go back together.

## Files

- `config.yaml`: names, models and order. `run-router.sh`: start and sign-in. `sandbox.sb`: the sandbox.
- `install.sh`: installation, rollback, stop. `audit.py`: the checks of a release. `update-lock.sh`: a new lock.
- `requirements.in`, `overrides.txt`, `requirements.lock`: 144 packages. `litellm-proxy`, an optional compiled server, is
  left out.
- On the rig: `/opt/llm-router/releases/<version>-<hash>/`, `/var/llm-router/` and
  `/Library/LaunchDaemons/local.llm-router.plist`. The log is `/var/llm-router/logs/router.log`.

## Tested on the rig (2026-12-25)

LiteLLM 1.114.2, Splash 1.8.2, Flash-Next with images, the real ChatGPT login:

- every name of the table above answered with the expected model, except `qwen4` and the `heretic` names, whose server was
  off: they gave an error and did not use the cloud;
- images, tool calls and streaming, in both API formats;
- Claude Code with the model `local`: it read a file with its tool and answered;
- 5 requests to `any-fast` at the same time: 4 on Flash-Next, 1 on Terra;
- with Flash-Next stopped, `any` went to Terra and `light` to Luna; `local`, `vision-local` and `qwen-flash-next` gave an
  error;
- Qwen4 `reduced` with the projector of the base model, called directly on port 8585;
- wired memory with the projector: 45 GB for Qwen4 `reduced`, 77 GB for Flash-Next. The swap did not grow.

LiteLLM puts the prompt of the Codex CLI ("You are Codex...") before the system prompt of the app in each request for
ChatGPT: about 1,600 input tokens. Three simple answers were correct. The router keeps this default (decision of
2026-12-23). `CHATGPT_DEFAULT_INSTRUCTIONS` in `run-router.sh` can replace it later.

Not tested yet: `any` with Qwen4 in place of Flash-Next, a restart of the Mac, the renewal of the ChatGPT login, the
content of the log on the rig, large images and PDF files.
