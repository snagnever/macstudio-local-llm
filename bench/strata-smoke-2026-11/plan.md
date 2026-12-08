# Strata 0.2.13 contra Splash 1.6.1 no M4 Max — runbook do smoke (2026-11-14)

> **Status (2026-11-14): concluído. O Strata fica fora.** Ver o [resumo](results/summary.md). Branch `bench/strata-smoke-2026-11`, a partir da `bench/swift-uncensored-2026-11`. Worktree do rig: `~/LocalProjects/macstudio-local-llm-strata`.

**Objetivo:** responder se o Strata merece uma campanha no rig. A [nota de stack de 14/11](../../research/rig-stack-updates-20261114.md) não achou nenhuma medida do Strata num M4 Max. A única comparação direta vem do README do Splash, num M5 Pro.

| # | pergunta | teste |
|---|---|---|
| 1 | O Strata instala e serve o Flash-Next no M4 Max? | `setup.sh` do código-fonte, boot, `/v1/models` |
| 2 | Com o mesmo GGUF, o decode e o prefill frio do Strata passam o Splash? | ABBA a 32K e 128K com o `cache_probe.py` |
| 3 | O Strata reusa o prefixo de uma conversa? | warm TTFT do `identical`, `append` e `tool_turn` |

**Fora do escopo:** qualidade, concorrência, Claude Code, 256K, imagens e o app para Mac.

## Braços

| braço | engine | pack | drafting |
|---|---|---|---|
| `k6h` | Splash 1.6.1, PLE `auto`, `--verify-rows auto` | Unsloth `UD-IQ4_XS` V3.1 `084c631` | DFlash2 que o Splash escolhe |
| `s6` | Strata 0.2.13 (`d2f0964`), engine Metal do código-fonte | o mesmo GGUF, como `UD-IQ4_XS-v31` | o padrão do setup para esse pack |

**Mesmo GGUF.** Os quatro shards do `084c631` têm os mesmos SHA-256 que o Strata fixa para o `UD-IQ4_XS-v31` (`setup.py`, revisão `d9620119`). O Strata lê os blobs do cache do HF por symlinks em `~/.local/share/strata-gguf/UD-IQ4_XS-v31/`. Nenhum peso foi baixado.

**O Strata reescreve o pack.** No Mac, o setup grava os experts e os pesos densos num GGUF próprio de ~65 GB (`metal_repack.py --verify`) e lê a tabela de n-gram do shard 4. O Strata marca o `UD-IQ4_XS-v31` como "not measured on a Mac".

## Protocolo

- **Rig:** Mac Studio M4 Max 128 GB, macOS 26.6.2. Um engine por vez. O servidor do usuário na porta 8585 fica parado durante o setup e a fila, e volta no fim com o `serve-flashnext-splash.sh`.
- **Probe:** `cache_probe.py` pelo `run-candidate.sh`, com `temperature 1.0`, `top_p 0.95`, `top_k 20`, `reasoning_effort xhigh`, `--repeat 1`.
- **Ordem ABBA por banda:** `s6 k6h k6h s6 s6 k6h`, 3 reps por braço. O primeiro boot de cada braço roda os 5 cenários. Os outros pulam o `middle_mutation`.
- **Bandas:** 32768 e 131072. O Strata recebe `--context` igual à banda. A proposta da nota citava 4K. A fila usa 128K no lugar, porque o rig trabalha com contexto longo e o decode já sai de cada cenário.
- **Térmico:** `idle-gate.sh --minutes 10` entre bandas; 120 s entre braços.

## Regras de decisão

| veredito | regra |
|---|---|
| **Gates** | zero HTTP 4xx/5xx e needles corretas nos dois braços |
| **Strata ganha uma campanha** | gates passam, decode ou cold TTFT do `s6` ≥ 10% melhor que o `k6h` numa banda, e warm TTFT do `tool_turn` do `s6` < 2 s |
| **Strata fica fora** | qualquer outro resultado |

## Tasks

- [x] **Task 0: setup.** `./setup.sh --setup --yes --no-start --model UD-IQ4_XS-v31 --gguf-dir … --vision no --context 131072 --port 8080 --host 0.0.0.0 --no-browser --data-dir ~/.local/share/strata`. Gravar a versão, o tempo do build e do repack, e o config gerado.
  - 11:41 a 11:53 (relógio do rig), exit 0. Build do engine Metal com ggml `3cf0325`. As SHA-256 dos 4 shards conferem. O repack grava `unsloth-ud-iq4_xs-v31-metal.gguf` (60.4 GiB). O setup baixa a camada MTP (0.889 GB de tensores) e o drafter DFlash2 (0.34 GB).
  - O config gerado traz `--spec 2 --mtp …`, mas o servidor escreve no boot `drafting: DFlash2 alone (--draft dflash2, --draft-conf 0.7)`. O braço `s6` usa então o DFlash2, como o `k6h`.
- [x] **Task 1: braço `s6`.** Um launcher `run-strata.sh` e o braço `s6` no `run-candidate.sh`. `--print` e um boot a 32K com o `cold` e o `identical`.
  - O Strata não tem o endpoint `/tokenize`. O `s6` conta os tokens da fixture com o tokenizer HF do pack `IQDIR`, no venv do oMLX 0.7.2. O hash da fixture (`490c4d83…`, 27 302 tokens) é igual ao do `k2h` da splash161 e ao do `k6f` da campanha de pesos.
  - Smoke (`results/s6-32768-t1.0-smoke.jsonl`): cold TTFT 40.1 s (681 tok/s), decode 60.6 tok/s, `identical` com TTFT 82 ms e hit 0.9998. Needles corretas, RAM de pico 73.9 GB, swap Δ 0.
- [x] **Task 2: fila ABBA.** `scripts/run-queue.sh`, com `stop_user` no início e `start_user` no fim.
  - 12:07 a 13:51 (relógio do rig). Os 12 runs terminam com rc=0. O Splash do usuário volta à porta 8585 às 14:03.
- [x] **Task 3: resumo.** `decide.py` por banda, `results/summary.md`, e o resultado na nota de 14/11.
  - Decode do `s6` / `k6h`: 0.58 a 32K e 0.56 a 128K. Cold TTFT: 1.19 e 1.20. `tool_turn` do `s6`: 1.87 s e 2.17 s. Gates passam. Veredito: fora.
