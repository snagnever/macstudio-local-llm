# Etapa 0 — pré-voo, instalações e downloads (06/12/2026)

Rig: Mac Studio M4 Max, 128 GB, `macstudio`. Horas do relógio do rig.

## Step 1: estado do rig (12:06)

| Item | Valor |
|---|---|
| macOS | 26.6.2 |
| Uptime | 84 dias |
| Disco livre | 517 GB antes dos downloads |
| Servidor do usuário | Splash 1.6.1 (`splash-v1.6.1`, porta 8585), no ar |
| `pgrep -f chain-` | dois processos antigos da splash-longctx-2026-10 (ver abaixo) |
| Runtimes em `~/.local/opt/qwen38` | `splash-v1.3.1` a `splash-v1.6.1`, `splash-main-3135ab4`, `strata-v0.2.13`, llama, mlx-serve, omlx, mtplx, ds4 |
| Snapshot `0142554` do `k2` | 92 GB (com `du -L`) |

Os dois processos com `chain-` no nome são da splash-longctx-2026-10, de 24/10 e 25/10:
um `tail -F chain-t0.log` e um laço `until grep ... chain-t3d.log; do sleep 60; done`. Os dois só
leem logs. Nenhum inicia carga no rig. O classificador de permissões recusou o `kill`, então os dois
ficam no ar. A campanha procura só os próprios `chain-tN` em `bench/stack-updates-2026-12/logs/`.

## Step 2: Splash 1.7.7

Instalação, num shell de login (o `gh` do rig só tem login válido no shell de login):

```bash
SPLASH_TAG=1.7.7 INSTALL_EXPECTED_SHA256=22a2dd6e6be1d083ef8f7f3638a2b995109f7291e731ef553ad88020a720c69b \
  bash bench/flashnext-next-steps-2026-10/scripts/install-runtime.sh splash
```

O SHA-256 do download confere. `splash --version` mostra `Splash 1.7.7`. O help está em
[`splash-177-help.txt`](splash-177-help.txt).

Flags novos em relação à 1.6.1 (nenhum flag foi removido):

| Flag | O que faz (pelo help) |
|---|---|
| `--max-concurrent-requests N` | pedidos que o engine roda ao mesmo tempo, 1 a 8; **padrão 4** |
| `--reasoning-effort EFFORT` | força o esforço de todo pedido Chat, Responses e Messages |
| `--sampling-default NAME=VALUE` | valor de amostragem para pedidos que não mandam nenhum |
| `--cached-states {int8,exact}` | formato dos estados recorrentes no cache (padrão `int8`) |
| `--cache-history-spacing TOKENS` | distância entre os pontos de cache dos turnos antigos |
| `--chat-template-file FILE` | template Jinja no lugar do template do modelo |
| `--draft-revision REVISION` | revisão do repositório do draft |
| `--weights {original,auto}` | como os pesos carregam (padrão `original`) |
| `--shutdown-timeout DURATION` | tempo para pedidos em curso terminarem num stop |
| `--loop-adapter DIRECTORY`, `--recalibrate-ane` | adaptador de loop; recalibração do ANE |

A 1.6.1 não tinha limite de concorrência: ela juntava todo pedido admitido. A 1.7.7 roda até 4 por
padrão. Duas sessões (`k2c2LL`) ficam abaixo do limite, então o braço não muda. `--default-reasoning-effort`
continua na 1.7.7.

## Step 3: downloads

Feitos com o `snapshot_download` do Python do Splash 1.7.7, direto no cache do HF (o rig não tem a CLI
`hf`). Script em `~/.local/opt/qwen38/stack-updates-download.sh`, log em
`~/.local/opt/qwen38/stack-updates-download-20261206.log`.

| Pack | Repositório @ revisão | Arquivos |
|---|---|---|
| `q4` | `unsloth/Qwen4-35B-A3B-GGUF` @ `85a51187` | `UD-Q4_K_M/*.gguf` (2 partes, 35.2 GB), `README.md` |
| `i2s` | `ukisai/Swift-Inkling-2-Mini-GGUF` @ `9200a6d7` | `Swift-Inkling-2-Mini-Q4_K_M.gguf` (18.7 GB), `README.md` |
| draft do `q4` | `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b21` | `config.json`, `model.safetensors` (0.79 GB), `README.md` |
| draft do `i2s` | `incoai/Inkling-2-Mini-DFlash2` @ `4f9088ea` | `config.json`, `model.safetensors` (0.99 GB), `README.md` |

Início 12:08:34, fim 12:18:30. Cada repositório tem só o snapshot da revisão fixa. Blobs no disco:
33 GB (`q4`), 17 GB (`i2s`), 754 MB e 944 MB (drafts), em GiB do `du -h`. Disco livre depois: 462 GB
(≥ 150 GB).

## Step 4: harnesses

| Harness | Método da instalação | Antes | Depois | Cópia da versão antiga |
|---|---|---|---|---|
| Claude Code | `brew` cask `claude-code@latest` | 2.1.292 | 2.1.337 | `~/.local/opt/harness/claude-2.1.292/claude` (cópia do Caskroom) |
| OpenCode | `brew` fórmula `opencode` | 2.3.0 | 2.4.5 | `~/.local/opt/harness/opencode-2.3.0/bin/opencode` (cópia do Cellar) |
| Pi | `npm i -g --prefix ~/.local` | 0.85.1 | 1.8.0 | `~/.local/opt/harness/pi-0.85.1/node_modules/.bin/pi` (reinstalado com `npm i --prefix`) |
| `dsh` | `npm i -g --prefix ~/.local` | 0.1.0-rc.6 | 0.2.2-rc.5 | `~/.local/opt/harness/dsh-0.1.0-rc.6/node_modules/.bin/dsh` (reinstalado com `npm i --prefix`) |

O `brew upgrade` rodou com `HOMEBREW_NO_AUTO_UPDATE=1` e `HOMEBREW_NO_INSTALL_CLEANUP=1`. As quatro
cópias antigas respondem `--version` com a versão antiga. O Pi e o `dsh` ficam em `~/.local/bin`, fora
do `PATH` do shell de login; a matriz chama os dois pelo caminho completo (`HARNESS_BIN_PI`,
`HARNESS_BIN_DSH`), como na harness-delivery.

O `dsh` 0.2.2-rc.5 sobe sem o erro de HMR do Cordis da harness-delivery: no perfil `headless`, o `hmr`
vem com `disabled: true`. A 0.1.0-rc.6 reinstalada pelo `npm` pode ter o erro de HMR de novo; por isso uma
cópia da árvore do MacBook, que rodou a harness-delivery, fica em
`~/.local/opt/harness/dsh-0.1.0-rc.6-macbook/dsh/lib/bin.js` para refazer baselines antigos.

O binário do cask do Claude Code 2.1.337 travava no exec por causa da quarentena; a correção está em
[etapa1-smoke.md](etapa1-smoke.md#claude-code-21337-step-6).

## Step 5: dados para os adaptadores

Coletados com `HOME` e `DSH_HOME` temporários, sem sessão.

**Pi 1.8.0.** O argv da harness-delivery continua válido: `-p`, `--provider`, `--model`,
`--thinking xhigh`, `--no-extensions`, `--no-skills`, `--no-prompt-templates`, `--no-context-files` e
`--offline` existem. A config continua em `~/.pi/agent/models.json` (`PI_CODING_AGENT_DIR`), com as
mesmas chaves (`baseUrl`, `api`, `apiKey`, `models[].id/name/reasoning/input/contextWindow/maxTokens`).
A 1.x traz MCP embutido; o flag `--no-mcp` desliga. O adaptador da 1.x acrescenta `--no-mcp`.

**`dsh` 0.2.2-rc.5.** O `dsh` agora sobe perfis. O comando é o mesmo
(`dsh --profile headless "<tarefa>"`), mas a config mudou: o `settings.yaml` da 0.1.x não vale mais.
A config é uma lista de patches YAML (`id` + `config` ou `disabled`), passada com `--patch <arquivo>`
ou gravada em `$DSH_HOME/profiles/headless/cordis.patch.yml`. Um patch troca o `config` inteiro da
entrada (não junta). Entradas usadas:

- `llm-pi-ai`: `providers.<nome>` com `displayName`, `api: openai-completions`, `baseURL`, `apiKeyEnv`
  e `models[]` (`id`, `input`, `reasoningEfforts`) — as mesmas chaves da 0.1.x;
- `agent-default-model`: `provider`, `model`, `reasoningEffort` — sem isso o padrão é
  `deepseek-official`/`deepseek-flash`;
- **DeepSeek Search:** `tool-web` com `config: {search: false, fetch: true}` tira a ferramenta de busca,
  e `web-search-deepseek` com `disabled: true` desliga o provedor de busca. O `--dump-config` com o patch
  confirma as duas mudanças.

No perfil `headless`, `authorization`, `deepseek-account` e `credentials` vêm com `disabled: true`.
Nenhum dos dois harnesses novos pediu login no `--help` nem no `--dump-config` (condição de parada 5
não ocorreu). O Pi mostra só o aviso "No models available" sem `models.json`.
