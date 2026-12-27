# Model router of the rig

One address for every app that uses a model: `http://mac-studio:4000/v1`. The router is
[LiteLLM](https://github.com/BerriAI/litellm) 1.114.2. It reads the model name of a request and sends the request to
Splash, oMLX or llama-server on the rig, or to ChatGPT through the subscription. It starts and stops no model: the
[model panel](../rig-panel/README.md) does. The model of `embed` runs all the time
([embedding service](../rig-drivers/README.md#embedding-service)).

| Name | Order |
| --- | --- |
| `any` | Flash-Next, Qwen4 `concise`, GPT-6.1 Terra |
| `any-fast` | the same; when 4 of its requests are running, the next one goes to Terra |
| `light` | Flash-Next, Qwen4 `concise`, GPT-6 Luna |
| `local`, `vision-local` | Flash-Next, Qwen4 `concise`, then an error; never the cloud |
| `uncensored` | the uncensored variant that runs (Flash-Next on 8586, Qwen4 on 8587), then an error; never the cloud |
| `vision` | Terra |
| `embed` | EmbeddingGemma 2 on 8589, then an error. The app writes a [prefix](../../../docs/models/embeddinggemma-2.md#use) before each text |
| `qwen3.8-flash-next-concise`, `qwen4-35b-a3b-original`, `qwen4-35b-a3b-concise`, `nemochonk-nano-95b-a7b-original`, `nemochonk-nano-95b-a7b-concise` | only that local model |
| `qwen3.8-flash-next-uncensored-concise`, `qwen4-35b-a3b-uncensored-concise`, `nemochonk-nano-95b-a7b-uncensored` | only that local model, with no safety behavior |
| `terra`, `sol`, `astra`, `luna` | only that ChatGPT model |

A name of one local model has the model and its version, the size (total and active parameters) and the
[slot](../../../docs/official-drivers.md). Flash-Next has no size in its name. The names before 2026-12-26 still work, but no
list shows them: `qwen-flash-next`, `qwen4`, `nemochonk`, `qwen4-original`, `nemochonk-original` and the three `-heretic` names.

`qwen4-max4` is internal: the second model of `any-fast`, with the same limit. The 4 of `any-fast` counts only the
requests to `any-fast`. `any` waits in the queue of Splash.

**Which model answered:** the header `x-litellm-model-id` has its name, for example `qwen3.8-flash-next-uncensored-concise`.
A name per use adds itself: `qwen3.8-flash-next-concise@local`. The `model` field of the answer has the ID of the base
weights, so it is the same text for the concise and the uncensored Flash-Next. The header
`x-litellm-attempted-fallbacks` is `0` when the first model answered.

**API formats:** OpenAI (`/v1/chat/completions`, `/v1/embeddings`) and Anthropic (`/v1/messages`). For Claude Code, set
`ANTHROPIC_BASE_URL=http://mac-studio:4000` (without `/v1`), put the client key in `ANTHROPIC_AUTH_TOKEN`, and set each
model variable to a name of the table, for example `local`. A `claude-*` name gives 400. `/v1/messages/count_tokens`
gives 404 with a local model, because Splash does not have it. LiteLLM sends a `/v1/messages` request to `/v1/responses`
of Splash. A request without `thinking` then thinks at the default effort of the launcher. Set `CLAUDE_CODE_EFFORT_LEVEL`
in Claude Code ([efforts of each driver](../rig-drivers/README.md#effort)).

**Context of a model:** `/v1/models` has it in `max_input_tokens`, also for a model that is not loaded. It is the value of
`config.yaml`, and it wins over the context that Splash reports. After `--context 512k` in a launcher, the list still has
262144. A ChatGPT model has the context of the subscription, which is lower than the one of the paid API. LiteLLM has no field for
the image support or for the life of the prompt cache in this list. The part of a prompt that came from the cache is in each
answer: `usage.prompt_tokens_details.cached_tokens`.

A benchmark does not use the router: it calls port 8585.

## Install

On the rig, from a copy of this directory. Each `sudo` command needs the password of the owner.

1. `brew upgrade uv`. `install.sh` runs only uv 0.14.0 of Homebrew, from a copy that root owns, after a check of its
   SHA-256. For another version, check the new file against its bottle and change `UV_SHA256`. A fast update
   ([Update](#update)) does not use uv.
2. `bash install.sh --print` shows each action and changes nothing. It also shows if the installation is a full one or a
   fast update, and why.
3. `sudo bash install.sh`
4. Sign in to ChatGPT. The command shows an address and a code to open in a browser:
   `cd / && sudo -u _llmrouter /opt/llm-router/current/run-router.sh login`
5. Publish to the tailnet (the command is in `/Applications/Tailscale.app/Contents/MacOS/Tailscale`):

   ```bash
   for p in chat/completions messages embeddings models; do tailscale serve --bg --http=4000 --set-path=/v1/$p http://127.0.0.1:4000/v1/$p; done
   ```

   Do not publish all of `/v1`: LiteLLM has other routes there, such as `/v1/model/info` and `/v1/mcp/server`. An app that needs another path, such as `/v1/responses`, needs one
   more command. Use the name `mac-studio`: the IP address gives 404. If the name does not resolve on a Mac with
   AdGuard, read [docs/tailnet-dns.md](../../../docs/tailnet-dns.md).
6. `sudo cat /var/llm-router/client.key` shows the key for the apps. Put it in the key store of each app, not in a
   repository.

Then run `tools/scripts/rig-drivers/install.sh` of a version that has this directory, so the launchers on the rig start with images.

## Web panel

The panel of LiteLLM shows the requests (time, model, duration, tokens, error), the use of each key, and the models. It
also makes and removes keys. Sign in as `admin`. The password is on the rig: `sudo cat /var/llm-router/ui.password`.

- On the rig: <http://127.0.0.1:4000/ui/>.
- In the tailnet: `https://mac-studio.<tailnet>.ts.net:4001/ui/`, after this command on the rig:

  ```bash
  tailscale serve --bg --https=4001 http://127.0.0.1:4000
  ```

  `tailscale serve --https=4001 off` closes it, and the apps on port 4000 continue. HTTPS is necessary: a browser blocks
  the copy buttons of the panel on an HTTP address. The certificate puts the name of the rig and of the tailnet in a
  public list of certificates.

The models and their order stay in `config.yaml`; the panel shows them and cannot change them. The request log keeps
30 days, without the text of the messages. Both rules are in `config.yaml`, because the panel can change a setting
that the file does not have. LiteLLM needs a database for the panel: a PostgreSQL that listens on a socket of the
service account, with no network port. Without the database the router does not start. If the database stops later,
the apps get 503 until launchd starts it again, after about 15 seconds.

To change the password, write the new one to `ui.password` and restart the service. A session that is open stays valid
for up to 24 hours: delete its key in the panel. To give an app its own key, make it in the panel with the type "LLM
API". A key of another type can open administration routes.

## Apps

Each app reads the key from a file of mode 600, `~/.config/llm-router/client.key`. No configuration holds the key.

| App | File | Provider | Key |
| --- | --- | --- | --- |
| OpenCode | `~/.config/opencode/opencode.jsonc` | `router` | `"apiKey": "{file:~/.config/llm-router/client.key}"` |
| Pi | `~/.pi/agent/models.json` | `router` | `"apiKey": "!cat ~/.config/llm-router/client.key"` |
| Hermes | `~/.hermes/config.yaml` | `rig-router`, `rig-router-exact` | `key_cmd: cat ~/.config/llm-router/client.key` |

- Pi: `"api": "openai-completions"` and `"compat": {"supportsDeveloperRole": false, "supportsStore": false}`. Start it
  with `pi --model router/any`.
- Hermes runs on the rig, so its `base_url` is `http://127.0.0.1:4000/v1`, with `api_mode: chat_completions`. Do not name
  the provider `router`: Hermes has a provider of another company with that name. Start it with
  `hermes chat --provider rig-router -m any`, or with the alias `rig-any` or `rig-local`.
- Hermes has two groups in its model list: `rig-router` has the names per use, and `rig-router-exact` has the names of one
  local model. Hermes joins two providers with the same address, key and `api_mode`, so the second one has
  `extra_headers: {X-Hermes-Group: exact}`. The router ignores that header. Both lists are fixed (`discover_models: false`).
- **After a change of a name, a context or `supports_vision` in `config.yaml`,** compare the lists of Hermes. The second command
  prints the lists to copy:

  ```bash
  ssh vitor@mac-studio 'cat ~/.hermes/config.yaml' | uv run tools/scripts/rig-router/hermes_models.py --check -
  ```

  ```bash
  uv run tools/scripts/rig-router/hermes_models.py
  ```
- Hermes reads the model from `x-litellm-model-id`. The field `served_model` of its `runtime_footer` shows it below each
  answer, for example `local → qwen3.8-flash-next-concise@local`.
- The warning "could not reach this custom endpoint's model listing" is a [defect of Hermes](https://github.com/NousResearch/hermes-agent/issues/154004)
  with `key_cmd`. The model works.

## Protection

| Risk | Limit |
| --- | --- |
| A malicious release | exact versions and hashes; `audit.py` compares each file with the source on GitHub |
| Code that a package runs during the installation | ready packages only (`--only-binary`) |
| A program of the owner that replaces `uv` before the installation | root runs its own copy of `uv`, with a known hash |
| A compromised package | own account without login, outside the group `staff`; code owned by root; a sandbox that hides `/Users` and lets the network reach only this Mac and port 443 |
| Another device on the network | the router listens on `127.0.0.1`; port 4000 of the tailnet has four paths of `/v1`; a key is necessary |
| An app that uses its key for administration | the client key opens only the routes of models, and its own request log |
| A file of the panel or of the database that is not the published one | `artifacts.tsv` has the SHA-256 of each file; root installs no other |
| A compromised database | the router uses a role that is not a superuser; the sandbox of the database blocks the keys, the ChatGPT login, `/Users`, other programs and every connection |
| A client that sends the ChatGPT login to its own server | LiteLLM refuses `api_base` in a request; a test covers five forms of it |
| Private text in the log | the log has the route and the status, not the messages |

What stays open:

- `sudo bash install.sh` trusts this directory. A program that runs as the owner can change it before that command.
- `_rust.abi3.so` (60 MB) is compiled. It cannot be compared with its source.
- A compromised router can read the prompts, the client key and the ChatGPT login, and can send them out on port 443.
  If that happens: `sudo bash install.sh stop`, then end the session in the ChatGPT security settings.
- **A program on the rig can reach the database without a password.** LiteLLM uses the Prisma query engine, which
  listens on a random port of `127.0.0.1` and asks for no credential. Any account of this Mac can send SQL to it and
  make an administrator key. It cannot read a file through it. LiteLLM has no setting for this. The tailnet cannot
  reach that port.
- Port 4001 gives the tailnet all routes of LiteLLM: the login page, the administration, and every route that the
  client key opens. A few answer without a key: health, the list of routes, and the display settings of the panel. The
  limit is the random password (96 bits) or the master key, which never leaves the rig. A person who signs in controls
  the router, and can make a route to another address: treat the password as the ChatGPT login.
- The panel pages, the Prisma client and PostgreSQL are ready files. The LiteLLM image and PostgreSQL have a signature
  of their build; the query engine of Prisma has only a published SHA-256.
- Splash (8585, 8586, 8587) and LM Studio (1234) listen on every interface with no key, as before the router. The
  embedding server (8589) listens on `127.0.0.1` only.

## Update

There is no automatic update. A new version waits 7 days, except for a security fix.

- **Configuration or scripts:** copy the directory to the rig and run `sudo bash install.sh` again. When the packages are
  the same, this is a **fast update**: it copies the packages of the active version and writes the new files. It downloads
  and compiles nothing. The copy is an APFS clone, so it uses almost no space.
- **Full installation:** the script installs every package again when one of these is different from the active version:
  `requirements.lock`, `artifacts.tsv`, the Python version, or `BUILD` in `install.sh`. It does the same when the active
  version has no `build` file (an older `install.sh` made it), is not complete, or can be changed by an account other than
  root. `sudo bash install.sh --full` always does it.
- **Exit 67, "another account can change":** the script changed nothing. It refuses to install or to go back when an
  account other than root can change `/opt/llm-router`, its `releases` or its `python`, and it refuses to go back to such a
  version. First find out who changed it. For a version, install again with `--full`. For `python`, remove that directory,
  then install again. For the other two, correct the owner and the mode (`root:wheel`, `755`, no ACL).
- **After a change of `build_packages` in `install.sh`:** increase `BUILD`. A test fails if you forget it.
- **Every week:** `python3 -I audit.py --advisories`. Exit 1 means that a known vulnerability affects the installed
  versions; exit 2 means that the check could not run.
- **New version:** change `requirements.in`, then run `./update-lock.sh` and `python3 -I audit.py`. For a new LiteLLM
  version, change `artifacts.tsv` too (below). Install in a temporary directory, without root, and run the tests:

  ```bash
  export ROUTER_INSTALL_TEST=1 ROUTER_ROOT="$TMPDIR/router/opt" ROUTER_STATE="$TMPDIR/router/var" ROUTER_PLIST="$TMPDIR/router/s.plist" ROUTER_HOME="$TMPDIR/router/home"
  mkdir -p "$TMPDIR/router" && bash install.sh
  ROUTER_TEST_RELEASE="$ROUTER_ROOT/current" uvx --with pytest --with pyyaml pytest ../../tests/test_rig_router_live.py ../../tests/test_rig_router.py
  ```

  Then copy the directory to the rig and run `sudo bash install.sh` again.
- **`artifacts.tsv`:** check the signature of the new image. The digest in the output is the `image` line. The two layers
  are the ones that hold `/var/lib/litellm/ui` and `site-packages/prisma`. The version of the query engine is in
  `prisma/_config.py` of the second layer. `audit.py` then checks the lines.

  ```bash
  cosign verify --certificate-oidc-issuer https://token.actions.githubusercontent.com --certificate-identity https://github.com/BerriAI/project-releaser/.github/workflows/release.yml@refs/heads/main ghcr.io/berriai/litellm:v<version>
  ```

- **PostgreSQL:** `audit.py` reports a newer minor version. Check the file with
  `gh attestation verify <file> --repo theseus-rs/postgresql-binaries`. Stay on version 17: another major version cannot
  read the files in `/var/llm-router/db`.
- **Go back:** `sudo bash install.sh rollback`. The code and the configuration go back together. The version without the
  panel uses the client key as the administrator key. For that version, first run `tailscale serve --https=4001 off`, then
  `sudo bash install.sh rollback --port-4001-closed`.

## Files

- `config.yaml`: names, models and order. `run-router.sh`: start and sign-in. `sandbox.sb`: the sandbox.
- `run-db.sh`, `sandbox-db.sb`: the database. `migrate.py`: its tables and the client key, at each start of the router.
- `artifacts.tsv`: the files that PyPI does not have.
- `hermes_models.py`: the model lists of Hermes, from `config.yaml`. It runs on any machine and is not installed.
- `install.sh`: installation, rollback, stop. `audit.py`: the checks of a release. `update-lock.sh`: a new lock.
- `requirements.in`, `overrides.txt`, `requirements.lock`: 145 packages for Python 3.13. `litellm-proxy`, an optional compiled server, is
  left out.
- On the rig: `/opt/llm-router/releases/<version>-<hash>/` (its `build` file has the Python version and the build number),
  `/var/llm-router/` and
  `/Library/LaunchDaemons/local.llm-router.plist` and `local.llm-router-db.plist`. The logs are `router.log` and `db.log`
  in `/var/llm-router/logs/`.

## Tested on the rig (2026-12-25)

This section has the names of that day.

LiteLLM 1.114.2, Splash 1.8.2, Flash-Next with images, the real ChatGPT login:

- every name of the table above answered with the expected model, except the `heretic` names, whose server was off: they gave
  an error and did not use the cloud;
- images, tool calls and streaming, in both API formats;
- Claude Code with the model `local`: it read a file with its tool and answered;
- 5 requests to `any-fast` at the same time: 4 on Flash-Next, 1 on Terra;
- with Flash-Next stopped, `any` went to Terra and `light` to Luna; `local`, `vision-local` and `qwen-flash-next` gave an
  error;
- with Qwen4 `concise` in place of Flash-Next: `any`, `local`, `light` and `qwen4` answered with Qwen4, `any` made a tool
  call, `any` and `vision-local` named the color of two images, and the Anthropic format worked. `qwen-flash-next` gave
  an error. Of 6 requests to `any-fast` at the same time, 4 went to Qwen4 and 2 to Terra;
- Pi and Hermes: a file read with a tool, an image, and Terra;
- wired memory with the projector: 45 GB for Qwen4 `concise`, 77 GB for Flash-Next. The swap did not grow.

LiteLLM puts the prompt of the Codex CLI ("You are Codex...") before the system prompt of the app in each request for
ChatGPT: about 1,600 input tokens. Three simple answers were correct. The router keeps this default (decision of
2026-12-23). `CHATGPT_DEFAULT_INSTRUCTIONS` in `run-router.sh` can replace it later.

To change the model, stop the server and wait until its process ends. The port closes first, and Splash refuses to start
("Splash is already serving") while the old process exists.

Not tested yet: the names `qwen4-original` and `nemochonk*`, a restart of the Mac, the renewal of the ChatGPT login, the
content of the log on the rig, large images and PDF files.
