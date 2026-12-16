# Atualizações de stack 2026-12 — runbook da campanha (2026-12-06)

> **Status (2026-12-08): concluída.** Resultado em [results/summary.md](results/summary.md). Branch: `bench/stack-updates-2026-12`, a partir da `bench/strata-smoke-2026-11`, porque a campanha usa o código da swift-uncensored, da harness-delivery e do smoke do Strata, que ainda não têm merge na `main`.
>
> **Ressalva (2026-12-09):** os vereditos do Qwen4 e do Inkling usaram parâmetros fora da recomendação dos fabricantes. Veja a ressalva em [results/summary.md](results/summary.md) e o reteste em [../qwen4-vs-flashnext-2026-12/plan.md](../qwen4-vs-flashnext-2026-12/plan.md).
>
> **Para agentes:** REQUIRED SUB-SKILL: use superpowers:subagent-driven-development (recomendado) ou superpowers:executing-plans para executar este plano task a task. Os steps usam checkbox (`- [ ]`). Pare só nas condições de "Execução".

**Objetivo:** atualizar o Splash e os harnesses do rig com uma validação mínima, e decidir se o Qwen4-35B-A3B ou o Swift-Inkling-2-Mini servem como modelo de agente no lugar do Flash-Next `k2`, ou ao lado dele.

| # | pergunta | escopo pedido | tasks |
|---|---|---|---|
| 1 | O Splash 1.7.7 traz de volta algum bug já resolvido, ou fica mais lento que a 1.6.1 no `k2`? | curto: bugs anteriores e velocidade | 0–2 |
| 2 | Os harnesses do rig estão nas versões novas? | só atualizar, sem teste | 0 |
| 3 | O Qwen4-35B-A3B entrega como o `k2` em velocidade, qualidade, tool calls e sessões de agente? | completo | 3–8 |
| 4 | O Swift-Inkling-2-Mini entrega como o `k2` nos mesmos testes? | completo | 3–8 |

**Arquitetura:** a Task 2 é um recorte da [splash161](../splash161-2026-11/plan.md): uma ABBA de `cache_probe`, uma ABBA de duas sessões de 256K e um churn sob limite de memória, cada um contra a 1.6.1 na mesma fila, mais uma sonda curta de tool call. As Tasks 3 a 7 testam os dois pesos novos contra o `k2`, todos no Splash 1.7.7: velocidade, tool calls, contexto longo, bateria de qualidade, pares do Claude Code e a matriz da [harness-delivery](../harness-delivery-2026-11/plan.md) com os 4 harnesses. O código novo é: braços da 1.7.7 e dos dois pesos no `run-candidate.sh`, uma matriz com N pesos, adaptadores para as versões novas dos harnesses e dois contadores (turno só de thinking e mistura de idioma).

**Stack:** bash 3.2 e Python 3.9 stdlib no rig; Python 3 stdlib na matriz; pytest via `uv run --no-project --with pytest`; `ssh vitor@mac-studio`.

**Spec:** este plano, os pedidos do usuário de 06/12 ("Testes 1 a 4"; "para o Splash, os testes devem ser bem curtos, só validar bugs anteriores e diferença de performance; para os harnesses, só atualizar, não precisa testar nada; o Qwen4-35B-A3B e o Swift-Inkling-Mini devem ter os testes mais sérios") e a [nota de stack de 04/12](../../research/rig-stack-updates-20261204.md), com o adendo de 06/12.

## Bugs anteriores que a Task 2 confere

| bug | onde foi medido | como a Task 2 confere |
|---|---|---|
| Duas sessões de 256K até 65% mais lentas, com espera por memória de 30 s (1.6.0) | [splash16](../splash16-2026-11/results/summary.md), corrigido na 1.6.1 | `k2c2LL` a 256K, `claim_wait` |
| Gaps de 48 a 88 s sob `--max-memory 64G` (1.5.0) | splash16 e [splash161](../splash161-2026-11/results/summary.md) | churn de 15 min sob 64G |
| Update apaga do cache do HF o snapshot de outro commit (1.6.1) | splash161, Task 0 | boot `k2h` com `--offline` depois da 1.7.7 |
| Linha de log nova que o parser do Claude Code não lê (1.6.1) | splash161, Task 0 | teste do parser com o log da 1.7.7 |
| Tool calls quebradas: `}` extra (#883), tool não declarada vira texto (#899), tags erradas (#862) | issues do Splash, 1.7.x | `toolcall-probe.sh` com 5 sessões |
| Cada turno de tool refaz o prefill da resposta anterior (#947) | issue do Splash, corrigido na 1.7.7 | `prompt_tokens − cached_tokens` por turno na sonda de tool call |
| Decode de MoE mais lento em M3 e M4 (#898, 1.7.4) | issue do Splash, corrigido na 1.7.5 | decode do `cache_probe` |

**Fora do escopo:** teste de harness, bateria de qualidade e Claude Code da 1.7.7 com o `k2`, carga de 4 h, Inkling-2-Mini base, Flint 1.1, `IQ3_S_G8`, GSQ-RCO do Qwen4, Looped Qwen4, llama.cpp, mlx-serve, oMLX, os harnesses do MacBook e a troca do driver diário.

## Restrições globais

- **Rig:** Mac Studio M4 Max 128 GB. `ssh vitor@mac-studio`. Um modelo por vez.
- **Runtimes:** `~/.local/opt/qwen38/splash-v1.6.1/` e `splash-v1.7.7/`. Instalar a 1.7.7 com `SPLASH_TAG=1.7.7 bash bench/flashnext-next-steps-2026-10/scripts/install-runtime.sh splash`. Asset `splash-1.7.7-arm64-macos26.tar.gz`, digest `sha256:22a2dd6e6be1d083ef8f7f3638a2b995109f7291e731ef553ad88020a720c69b`. Não usar `brew upgrade`. Não instalar outra versão durante a campanha.
- **Pesos fixos:**

  | código | repo e variante | revisão |
  |---|---|---|
  | `k2` | `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS` | `0142554c963a8653912c0c8283f05f13f63653f3` |
  | `q4` | `unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M` (35.2 GB) | `85a51187d937d87d799be9a10fa30732ee31432c` |
  | `i2s` | `ukisai/Swift-Inkling-2-Mini-GGUF:Q4_K_M` (18.7 GB) | `9200a6d7c23bbc6f9c4438788855b07ec7a645eb` |

  Drafts: `RadixArk/Qwen4-35B-A3B-Dflash2` `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7` e `incoai/Inkling-2-Mini-DFlash2` `4f9088ea66c21f2b99ed657d1941c306b03e84d2`. O Splash escolhe o draft. Se ele não escolher um draft para o `i2s`, a Task 1 fixa `--draft-model` e `--draft-revision` do draft da Inkling para o `i2s`.
- **Flags de base:** as do `splash-flags.env` (`--idle-release off --language-only --no-webui --offline`) mais `--verify-rows auto`, porta 8585. Sem `--persistent-cache`. Sem `--ple-memory`.
- **Sampling das sondas:** `temperature 1.0`, `top_p 0.95`, `top_k 20`, `frequency_penalty 0`, `reasoning_effort xhigh`. Os harnesses não fixam sampling; o servidor usa o `generation_config.json` de cada peso.
- **Gates de velocidade:** zero HTTP 4xx/5xx; needles corretas; hit ≥ 0.90 em `append` e `tool_turn`; swap Δ ≤ 0.5 GB.
- **Protocolo térmico:** `idle-gate.sh` entre bandas; 120 s entre braços; ordem ABBA ou espelhada.
- **Harnesses:** a Task 0 atualiza os do rig para Claude Code 2.1.337, OpenCode 2.4.5, Pi 1.8.0 e `dsh` 0.2.2-rc.5, pelo mesmo método da instalação atual. As versões antigas (2.1.292, 2.3.0, 0.85.1, 0.1.0-rc.6) ficam em `~/.local/opt/harness/<nome>-<versão>/` para refazer baselines antigos. As Tasks 3 a 7 usam as versões novas. Os harnesses do MacBook ficam com o usuário.
- **Matriz:** contexto 131072, esforço `xhigh`, uma sessão por vez, sandbox da harness-delivery, as 7 tarefas `a b c d T1 T5 T7` com os limites da harness-delivery.
- **Idioma e commits:** prosa em pt-BR; código e git em inglês. Commits `bench(stack-updates-2026-12): ...`, com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` no fim.
- **Saídas:** `results/` rastreado, com os JSONL por request, por questão e por sessão. `logs/` ignorado. Nenhum texto de sessão no git.

## Regras de decisão

**Splash (Task 2):**

| veredito | regra |
|---|---|
| **Sem bug de volta** | zero HTTP 4xx/5xx; o `k2h` sobe com `--offline` depois da 1.7.7; o parser lê o log da 1.7.7; tool calls do `k2j` ≥ as do `k2h` − 1 na mesma sonda |
| **Velocidade** | `T_turno(k2j) ≤ 1.03 × T_turno(k2h)` a 32K e a 256K |
| **Duas sessões** | média do pior stream do `k2c2LL` a 256K em 2 reps ≤ 1.10 × a da 1.6.1; `claim_wait` máximo ≤ 5 s |
| **Stall** | maior gap ≤ 10 s e p99 ≤ 5 s sob 64G, e todos os requests respondidos |
| **Prefill por turno** | só registro: mediana de `prompt_tokens − cached_tokens` dos turnos 2 em diante, `k2j` contra `k2h` |
| **Trocar o launcher** | as quatro primeiras regras passam |

**Pesos novos (Tasks 3 a 7), cada um contra o `k2j`:**

| veredito | regra |
|---|---|
| **Velocidade** | `T_turno(cand) ≤ T_turno(k2j)` a 128K e a 256K, com todos os gates |
| **Tool calls** | sessões certas ≥ `k2j` − 1 em `fp0` e em `fp1`; zero turnos só de thinking nas 40 sessões |
| **Contexto longo** | longctx 16/16 a 131072 e a 262144 |
| **Qualidade** | G1 do `summarize_ab.py` contra o `k2h` v161 da splash161 (300 de 336), por suíte |
| **Idioma** | taxa de respostas com caracteres Han, Hangul ou Kana ≤ a do `k2` + 0.01, nas mesmas sondas |
| **Claude Code** | todas as tarefas dos pares cumpridas; wall do par ≤ 1.25 × o do `k2j` |
| **Reserva na matriz** | `done_cand ≥ done_k2 − ceil(0.05 × n)`, com `n` sessões do peso (3 com 56), e razão da mediana de `wall_s` ≤ 1.25 |
| **Candidato a driver** | passa nas sete regras acima |
| **Candidato a segundo modelo** | passa em "Tool calls", "Contexto longo" e "Reserva", e falha só em "Velocidade" ou em "Qualidade" por uma suíte |

A troca do driver diário fica com o usuário.

## Review Focus

1. **Primeiro start da 1.7.7 dentro de uma medida.** A 1.7.3 reconstrói instalações GGUF e todo cache persistente começa frio. Esperado: o primeiro start de cada peso fica no smoke. Teste: o smoke da Task 1 grava o tempo até `/health`, e a Task 2 só começa depois de um segundo start do `k2j` abaixo de 2 × o tempo do `k2h`.
2. **Versão nova de harness que não fala com o servidor.** Um schema de config novo faz toda sessão falhar, e a matriz culparia o peso. Esperado: o smoke da tarefa b de cada harness passa no `k2j` antes da matriz; um harness que falha sai da matriz e entra no resumo. Teste: `test_order_drops_failed_harnesses`.
3. **Turno só de thinking contado como erro comum.** No Qwen4, a #978 encerra o turno sem tool call e sem aviso. Esperado: a sonda conta esses turnos à parte. Teste: `test_count_reasoning_only_stop`.
4. **Esforço `xhigh` recusado.** Desde a 1.7.0, a API Messages devolve 400 para um valor inválido. Esperado: o smoke prova HTTP 200 com `xhigh` nos três pesos, ou a campanha para. Teste: Step 5 do smoke da Task 1.
5. **Linhas novas no log.** A linha `Retry · request N` da 1.7.5 não pode virar request, e uma linha `Done` com tempos no fim precisa casar. Teste: `test_parse_splash_log_ignores_retry`, `test_parse_splash_log_reads_177_lines` e `test_parse_splash_log_counts_match_proxy`.

## Execução

- **Filas:** cada fila roda no rig com `nohup bash logs/chain-tN.sh > logs/chain-tN.log 2>&1 &`. Ela para o servidor do usuário na porta 8585 no início e o religa no fim com o `serve-flashnext-splash.sh`.
- **Código:** commit no MacBook e `git bundle` para o rig, como na [splash-longctx](../splash-longctx-2026-10/plan.md#execução-autônoma).
- **Falha:** um braço que falha não para a fila. Registrar o erro e seguir.
- **Pesos novos na 1.7.7:** as Tasks 3 a 7 rodam na 1.7.7 mesmo se a Task 2 mantiver o launcher na 1.6.1, porque os pesos novos precisam da 1.7.7. O `k2j` de referência também roda na 1.7.7.
- **Pare e espere o usuário se:**
  1. o `k2j`, o `q4j` ou o `i2sj` não subirem na 1.7.7, ou recusarem `xhigh`;
  2. o `k2h` não subir depois de um boot da 1.7.7;
  3. disco livre < 150 GB, ou swap Δ > 2 GB, ou kernel panic;
  4. o servidor do usuário não voltar no fim de uma fila;
  5. uma versão nova de harness pedir login ou chave para rodar.
- **Publicação:** não comentar nem abrir issue no GitHub sem pedido do usuário.

## Tempo estimado no rig

| task | conteúdo | horas |
|---|---|---:|
| 0 | pré-voo, Splash 1.7.7, harnesses, downloads (~56 GB) | 1.5 |
| 1 | braços, ferramentas e smoke | 2 |
| 2 | validação curta do Splash | 4 |
| 3 | velocidade dos pesos, 3 braços × 3 bandas × 3 reps | 8 |
| 4 | tool calls, contexto longo e idioma | 3 |
| 5 | bateria de qualidade, 2 pesos | 18 |
| 6 | pares do Claude Code, 3 pesos | 5 |
| 7 | matriz, 168 sessões | 9 |
|  | **total** | **~50.5** |

As horas vêm das Tasks equivalentes da splash161, da W1 da campanha de pesos e da harness-delivery.

## Mapa de arquivos

| arquivo | ação | responsabilidade |
|---|---|---|
| `bench/qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh` | Modify | `SPLASH_177`, tag `1.7.7`, braços `k[1-8]j`, `q4j`, `i2sj`; packs `q4` e `i2s` no `splash_pack` |
| `bench/flashnext-concurrency-2026-10/scripts/claude_requests.py` | Modify | ignora a linha `Retry ·`; aceita tempos no fim da linha `Done` |
| `bench/splash16-2026-11/scripts/api_contract.py` | Modify | `--version 1.7.7` |
| `bench/harness-delivery-2026-11/scripts/rig-server.sh` | Modify | packs `q4` e `i2s`; `RIG_SPLASH_TAG` (`1.6.1` padrão, ou `1.7.7`) |
| `bench/harness-delivery-2026-11/scripts/matrix.py` | Modify | N pesos; `--drop` de harnesses que falharam no smoke |
| `bench/harness-delivery-2026-11/scripts/harness.py` | Modify | variáveis novas do Claude Code; chaves do OpenCode ≥ 2.3.1; adaptador do Pi 1.x; adaptador do `dsh` 0.2.x |
| `bench/harness-delivery-2026-11/scripts/summarize.py` | Modify | N candidatos contra uma base |
| `bench/stack-updates-2026-12/scripts/run-arm.sh`, `run-seq.sh` | Create | cópias da splash161, com `HERE` aqui |
| `bench/stack-updates-2026-12/scripts/reasoning_only.py` | Create | turnos só de thinking num JSONL da sonda de tool call |
| `bench/stack-updates-2026-12/scripts/lang_mix.py` | Create | respostas com caracteres Han, Hangul ou Kana |
| `bench/stack-updates-2026-12/scripts/turn_prefill.py` | Create | `prompt_tokens − cached_tokens` por turno num JSONL da sonda de tool call |
| `bench/stack-updates-2026-12/tests/` | Create | testes dos braços, do parser, dos contadores, da matriz e dos adaptadores |
| `tools/scripts/serve-flashnext-splash.sh` | Modify (Task 2) | versão do launcher, só se a regra passar |

Comando de teste da campanha: `uv run --no-project --with pytest python -m pytest bench/stack-updates-2026-12/tests bench/harness-delivery-2026-11/tests -q`.

---

### Task 0: Pré-voo, instalações e downloads

**Files:** `results/etapa0-preflight.md`, `results/splash-177-help.txt`.

- [ ] **Step 1: Estado do rig.** `ssh -o BatchMode=yes vitor@mac-studio hostname`. Gravar em `etapa0-preflight.md`: macOS, disco livre, `pgrep -f chain-` vazio, binários em `~/.local/opt/qwen38` e o tamanho do snapshot `0142554`.
- [ ] **Step 2: Splash 1.7.7.** Instalar com o comando das restrições. Gravar `splash --version` e o `serve --help` em `splash-177-help.txt`. Comparar com o help da 1.6.1 da splash161 e registrar flags novos e removidos, e o padrão de `--max-concurrent-requests`.
- [ ] **Step 3: Downloads.** Baixar `q4`, `i2s` e os dois drafts nas revisões fixas com `hf download --revision`. Conferir: ≥ 150 GB livres.
- [ ] **Step 4: Harnesses.** Para cada um, achar o método da instalação atual (`which`, `npm ls -g`, link em `~/.local/bin`). Copiar a versão antiga para `~/.local/opt/harness/<nome>-<versão>/` (ou reinstalar lá com `npm i --prefix ... <pacote>@<versão antiga>`). Atualizar pelo mesmo método: `@anthropic-ai/claude-code@2.1.337`, `opencode-ai@2.4.5`, `@earendil-works/pi-coding-agent@1.8.0`, `@deepseek-ai/dsh@0.2.2-rc.5`. Gravar a versão antes e depois e o caminho da cópia antiga. Se o `dsh` novo falhar no boot como na harness-delivery (Cordis HMR), voltar a cópia antiga e registrar.
- [ ] **Step 5: Dados para os adaptadores.** Sem rodar sessão: com `HOME` temporário, gravar o `--help` do modo não interativo do Pi 1.8.0 e do `dsh` 0.2.2-rc.5, o formato da config de provider de cada um, e a opção do `dsh` que desliga a DeepSeek Search.
- [ ] **Step 6: Commit.** `bench(stack-updates-2026-12): Task 0 — preflight, Splash 1.7.7, harness upgrades, downloads`.

### Task 1: Braços, ferramentas e smoke

**Interfaces produzidas:**

- `SPLASH_177="$OPT/splash-v1.7.7/bin/splash"`. `FLASHNEXT_SPLASH_TAG` aceita `1.5.0`, `1.6.0`, `1.6.1` e `1.7.7`.
- Braços `k[1-8]j`: o `k[1-8]h` na 1.7.7, com `SREV=v1.7.7`, `SVER=1.7.7` e `FLASHNEXT_SPLASH_XARGS`.
- `splash_pack` aceita `q4` e `i2s`, com os valores da tabela de pesos. Braços `q4j` e `i2sj`: `splash_pack "${CAND%j}"` na 1.7.7. Um braço `rc*` com `FLASHNEXT_SPLASH_PACK` em `q4` ou `i2s` e tag diferente de `1.7.7` sai com exit 64.
- `claude_requests.parse_splash_log(text)`: mesmo schema; ignora `Retry ·`; casa `Done` com ou sem ` · prefill …s · decode …s` no fim.
- `api_contract.py --version 1.7.7`: os mesmos esperados da `1.6.1`, mais a C8: `temperature: -1` na API Messages devolve 400.
- `rig-server.sh start <k2|z2|z4|q4|i2s> [--print]`; `RIG_SPLASH_TAG` em `1.6.1` (padrão) ou `1.7.7`; `q4` e `i2s` com `1.6.1` saem com exit 64.
- `matrix.order(packs: tuple[str, ...], harnesses, out, dropped: frozenset[str] = frozenset())`: repetição 1 na ordem dada, repetição 2 invertida; com 2 packs a ordem fica igual à de antes; os harnesses em `dropped` saem. CLI: `matrix.py --packs P1,P2[,...] --harnesses H[,...] [--drop H[,...]] [--out D] [--logs D] [--dry-run]`.
- `harness.version_tuple(name) -> tuple[int, ...] | None`.
- `summarize.reserva(records, base, cand) -> dict` sem mudança; `summarize.py --base P --cands P1,P2` aplica a regra a cada candidato, com `tolerance = ceil(0.05 × n)`.
- `reasoning_only.count(rows: list[dict]) -> int`: linhas com `correct` falso, `finish_reason == "stop"` e `tool_name` nulo. CLI `reasoning_only.py <jsonl> [...]`.
- `lang_mix.has_cjk(text: str) -> bool` (blocos Han, Hangul, Hiragana, Katakana) e `lang_mix.rate(texts: list[str]) -> float`. CLI `lang_mix.py --jsonl F --field K` ou `--text-glob G`.
- `turn_prefill.summarize(rows: list[dict]) -> dict(turns: int, uncached_p50: float, uncached_p90: float)`, só turnos com `turn ≥ 2`. CLI `turn_prefill.py <jsonl> [...] --out-md P`.

**Steps:**

- [ ] **Step 1: Fixtures antes da mudança.** Gravar o `--print` de `k2h`, `k2c2LL` e `rc2` na 1.6.1, e de `rig-server.sh start k2 --print`, em `tests/fixtures/print-before.txt`.
- [ ] **Step 2: Testes que falham** em `tests/test_arms.py`, `tests/test_tools.py` e `tests/test_matrix_n.py`:

  ```python
  def test_k2j_runs_splash_177():              # --print: splash-v1.7.7/bin/splash, ukisai ...:IQ4_XS, --revision 0142554..., --runtime-revision v1.7.7-verify-auto
  def test_new_packs_run_on_177():             # q4j: unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M @85a5118...; i2sj: ukisai/Swift-Inkling-2-Mini-GGUF:Q4_K_M @9200a6d...
  def test_old_arm_commands_stay_the_same():   # k2h, k2c2LL, rc2 e rig-server start k2: --print igual ao print-before.txt
  def test_tag_177_moves_k2c_and_rc():         # FLASHNEXT_SPLASH_TAG=1.7.7: k2c2LL e rc2 usam splash-v1.7.7
  def test_new_pack_refused_on_161():          # FLASHNEXT_SPLASH_PACK=q4 rc2 com tag 1.6.1: exit 64; rig-server start q4 sem RIG_SPLASH_TAG=1.7.7: exit 64
  def test_parse_splash_log_ignores_retry():   # log com 2 Done e 1 "Retry · request 3 · after the engine restart": 2 requests
  def test_parse_splash_log_reads_done_with_times():  # "Done · request 4 · input 1,200 · cached 1,000 · … · prefill 0.4s · decode 3.1s": input 1200, cached 1000
  def test_count_reasoning_only_stop():        # 4 linhas: correta; stop sem tool; length sem tool; stop com tool errada: count == 1
  def test_lang_mix():                         # has_cjk("Olá 你好") True; has_cjk("naïve café") False; has_cjk("한국어") True; rate(["a","你"]) == 0.5
  def test_turn_prefill():                     # turnos 1..3 com (prompt, cached) (900,0),(1000,900),(2000,1500): turns 2, uncached_p50 300
  def test_order_three_packs_mirrors():        # order(("k2","q4","i2s"), H4, tmp): 168 sessões; rep 1 começa em k2, rep 2 em i2s
  def test_order_two_packs_unchanged():        # order(("k2","z4"), H4, tmp) igual à lista da harness-delivery
  def test_order_drops_failed_harnesses():     # dropped={"dsh"}: nenhuma sessão com dsh; 126 sessões
  def test_claude_env_has_campaign_vars():     # CLAUDE_CODE_DISABLE_REPLAYED_THINKING_PROBE == "1", CLAUDE_CODE_MAX_OUTPUT_TOKENS == "32768"
  def test_opencode_new_keys_only_from_231():  # versão 2.4.5: config tem compaction.background False e automations False; versão 2.3.0: nenhuma das duas
  def test_pi_1x_command():                    # versão 1.8.0: argv e models.json pelo --help gravado na Task 0; versão 0.85.1: argv da harness-delivery
  def test_dsh_02_disables_search():           # versão 0.2.2-rc.5: a config da sessão tem a opção da Task 0 que desliga a DeepSeek Search
  def test_summarize_n_cands():                # base k2 e cands q4,i2s com 56 sessões cada: duas linhas de veredito, tolerância 3
  def test_contract_accepts_177():             # api_contract --version 1.7.7 com servidor falso: C1–C8 pass
  ```

- [ ] **Step 3: Rodar e ver que falham.** Comando de teste da campanha.
- [ ] **Step 4: Implementar.** Os valores de pack vêm da tabela de pesos. Os adaptadores do Pi 1.x e do `dsh` 0.2.x usam o que a Task 0 gravou; o adaptador escolhe pelo `version_tuple`.
- [ ] **Step 5: Rodar e ver que passam.** As suítes da splash161, da harness-delivery, da swift-uncensored e da flashnext-concurrency também passam.
- [ ] **Step 6: Smoke no rig**, com o tempo até `/health` de cada start e o tamanho do snapshot `0142554` em `results/etapa1-smoke.md`:
  1. `k2j` a 32768, só o cold; é o primeiro start da 1.7.7.
  2. `k2h` a 32768, só o cold, com `--offline`.
  3. `k2j` a 32768, só o cold; o tempo até `/health` fica abaixo de 2 × o do `k2h`.
  4. `q4j` e `i2sj` a 32768, só o cold. Gravar o draft que o log de boot mostra. Se o `i2sj` não carregar draft, somar `--draft-model incoai/Inkling-2-Mini-DFlash2 --draft-revision 4f9088ea66c21f2b99ed657d1941c306b03e84d2` por `FLASHNEXT_SPLASH_XARGS` nesse braço em toda a campanha.
  5. Nos três pesos: um `POST /v1/chat/completions` com `reasoning_effort: xhigh` e um `POST /v1/messages` com `output_config.effort: xhigh`. Esperado: HTTP 200.
  6. `FLASHNEXT_SPLASH_TAG=1.7.7 rc1` com a tarefa `a`, 1 rep, `CLAUDE_BIN` na 2.1.337. Copiar 3 linhas `Started` e 3 `Done` para `tests/fixtures/splash-177-log.txt`.
- [ ] **Step 7: Parser com a fixture real.** `test_parse_splash_log_reads_177_lines`: 3 requests, com `input_tokens`, `cached_tokens`, `output_tokens`, `ttft_s` e `tps` iguais aos das linhas. Ver que passa. Depois, `test_parse_splash_log_counts_match_proxy`: com o log e o JSONL do `request_log.py` da rep do Step 6, o número de requests fica igual.
- [ ] **Step 8: Smoke dos harnesses** na matriz, não como teste de harness: `RIG_SPLASH_TAG=1.7.7 rig-server.sh start k2`, e a tarefa b de cada harness pelo `run_session.py`. Gravar versão, `task_done` e wall em `results/etapa1-smoke-harness.md`. Um harness que falha entra em `--drop` da Task 7.
- [ ] **Step 9: Commit.** `bench(stack-updates-2026-12): Task 1 — 1.7.7 and new-pack arms, N-pack matrix, adapters, counters`.

### Task 2: Validação curta do Splash 1.7.7

Todos os braços com o `k2`. Tags `j` (1.7.7) e `h` (1.6.1).

- [ ] **Step 1: Contrato.** `api_contract.py --version 1.7.7` (C1 a C8) e `engine_restart.py` no `k2j` a 32768. Uma linha `pass: false` conta como bug.
- [ ] **Step 2: Um stream.** `cache_probe`, um boot por posição, 1 rep: a 32768 `k2h`, `k2j`, `k2j`, `k2h`; a 262144 `k2j`, `k2h`, `k2h`, `k2j`.
- [ ] **Step 3: Duas sessões.** `k2c2LL` a 262144, `/status` a cada 5 s, um boot por posição: `h`, `j`, `j`, `h`, com `FLASHNEXT_SPLASH_TAG` igual à versão.
- [ ] **Step 4: Pressão.** `serving_load.py churn` de 15 min sob `--max-memory 64G` a 131072: `k2h`, `k2j`.
- [ ] **Step 5: Tool calls e prefill por turno.** `toolcall-probe.sh k2h --sessions 5 --suffix t2 --max-tokens 2048` e o mesmo com `k2j`. Depois, `turn_prefill.py` e `reasoning_only.py` nos JSONL.
- [ ] **Step 6: Resumo.** `decide.py --base k2h --cand k2j --ctx 32768,262144 --mode le --threshold 1.03`, `summarize_parallel.py`, `summarize_claims.py` e `summarize_load.py`. Gravar `results/etapa2-splash.md`: uma linha por bug da tabela do topo (voltou ou não, com a fonte), cold e warm TTFT, `tool_turn`, decode e wired peak por versão, pior stream e `claim_wait` do `k2c2LL`, maior gap e p99 do churn, tool calls por versão, prefill por turno, e o veredito de cada regra do Splash.
- [ ] **Step 7: Launcher, se "Trocar o launcher" passar.** Teste antes: `test_launcher_defaults_to_177`, com o `--print` do `serve-flashnext-splash.sh` mostrando `splash-v1.7.7`. Trocar o `BIN` padrão e os comentários. A 1.6.1 fica como rollback por `FLASHNEXT_SPLASH_BIN`. Religar a porta 8585 e conferir `/health` e `/v1/models`.
- [ ] **Step 8: Commit.**

### Task 3: Velocidade dos pesos novos

Braços `k2j`, `q4j`, `i2sj`. `cache_probe`, um boot por posição, 1 rep, 3 reps por braço e banda:

| banda | ordem |
|---|---|
| 32768 | `k2j`, `q4j`, `i2sj`, `i2sj`, `q4j`, `k2j`, `k2j`, `q4j`, `i2sj` |
| 131072 | `i2sj`, `q4j`, `k2j`, `k2j`, `q4j`, `i2sj`, `i2sj`, `q4j`, `k2j` |
| 262144 | `k2j`, `q4j`, `i2sj`, `i2sj`, `q4j`, `k2j`, `k2j`, `q4j`, `i2sj` |

- [ ] **Step 1: Fila.**
- [ ] **Step 2: Idioma nas respostas do `cache_probe`.** `lang_mix.py` no texto das respostas, por braço.
- [ ] **Step 3: Resumo.** `decide.py --base k2j --cand q4j --ctx 32768,131072,262144 --mode le --threshold 1.00`, e o mesmo com `--cand i2sj`. Gravar `results/etapa3-velocidade.md`: por braço e banda, cold e warm TTFT, hit, `tool_turn`, decode, wired peak, livre mínimo, swap Δ e `T_turno`; razão contra o `k2j`; taxa de mistura de idioma; veredito da regra "Velocidade".
- [ ] **Step 4: Commit.**

### Task 4: Tool calls, contexto longo e idioma

- [ ] **Step 1: Tool calls.** `toolcall-probe.sh <braço> --sessions 20 --suffix v177 --max-tokens 2048` para `k2j`, `q4j` e `i2sj`. O script roda os perfis `fp0` e `fp1`.
- [ ] **Step 2: Contadores.** `reasoning_only.py` nos JSONL do Step 1. Para cada turno só de thinking, conferir no reply completo em `logs/tool-loop/` que há raciocínio sem `</think>`, como na #978. `lang_mix.py` no texto dos replies em `logs/tool-loop/`.
- [ ] **Step 3: Contexto longo.** `longctx_probe.py --context 131072` e `--context 262144` em `q4j` e `i2sj`.
- [ ] **Step 4: Resumo.** `results/etapa4-toolcall-longctx.md`: sessões certas por perfil, turnos só de thinking, taxa de mistura de idioma, needles por contexto, e os vereditos "Tool calls", "Contexto longo" e "Idioma".
- [ ] **Step 5: Commit.**

### Task 5: Bateria de qualidade

- [ ] **Step 1: Bateria.** `run-battery.sh <braço> v177 --suites "humaneval gpqa livecodebench if jdhodges veerman" --ctx 262144`, effort `xhigh`, em `q4j` e depois em `i2sj`. Commitar os JSONL por questão de cada run.
- [ ] **Step 2: Resumo.** `summarize_ab.py`, G1 e G2, de cada peso contra o `k2h` v161 da splash161 (300 de 336). Se uma suíte falhar no G1, repetir a suíte uma vez no peso antes do veredito. Somar a mediana de tokens de saída em gpqa e livecodebench, contra o `k2h` v161, e a taxa de `lang_mix.py` no `raw_response`. Gravar `results/etapa5-qualidade.md` com o veredito "Qualidade".
- [ ] **Step 3: Commit.**

### Task 6: Pares do Claude Code

Tarefas c e d, contexto 131072, `CLAUDE_BIN` na 2.1.337, `FLASHNEXT_SPLASH_TAG=1.7.7`. `FLASHNEXT_SPLASH_PACK` em `k2`, `q4` e `i2s`.

| perfil | ordem dos boots, 1 rep cada |
|---|---|
| `rc2` | `k2`, `q4`, `i2s`, `i2s`, `q4`, `k2`, `k2`, `q4`, `i2s` |
| `rc2s` | `i2s`, `q4`, `k2`, `k2`, `q4`, `i2s`, `i2s`, `q4`, `k2` |

- [ ] **Step 1: Fila.** A tag de cada run é `<perfil>-<pack>-<posição>`.
- [ ] **Step 2: Resumo.** `summarize_claude.py`. Gravar `results/etapa6-claude-code.md`: wall do par, warm TTFT p50 e p90, warm tok/s p50 e tarefas cumpridas por peso e perfil, razão contra o `k2`, e o veredito "Claude Code".
- [ ] **Step 3: Commit.**

### Task 7: Matriz de agentes

Packs `k2`, `q4`, `i2s`, todos com `RIG_SPLASH_TAG=1.7.7`, braço `rc2`, 131072. Harnesses: `claude`, `opencode`, `pi`, `dsh`, menos os que falharam no smoke da Task 1. 7 tarefas × 4 harnesses × 3 pesos × 2 reps = 168 sessões.

- [ ] **Step 1: Fila.** `matrix.py --packs k2,q4,i2s --harnesses claude,opencode,pi,dsh [--drop ...] --out results/matrix --logs logs/matrix`, no rig, com `HARNESS_TOOLS_BIN` da harness-delivery.
- [ ] **Step 2: Idioma nas sessões.** `lang_mix.py` na última mensagem do assistente de cada sessão, extraída do transcript em `logs/matrix/`, por peso.
- [ ] **Step 3: Resumo.** `summarize.py --base k2 --cands q4,i2s`. Gravar `results/etapa7-matriz.md`: tabela harness × peso com prontas e mediana de `wall_s`, tabela por tarefa, motivos de falha (`timeout`, `claimed_done` sem `task_done`, `cheat`), taxa de mistura de idioma, e o veredito "Reserva na matriz" por peso.
- [ ] **Step 4: Commit.**

### Task 8: Fechamento

- [ ] **Step 1: `results/summary.md`.** Uma tabela por pergunta do topo, com veredito e fonte; os vereditos "Candidato a driver" e "Candidato a segundo modelo" de cada peso; o que não rodou; os desvios do plano.
- [ ] **Step 2: Documentos.**
  - Na nota de 04/12, trocar os testes 1 a 4 por links para o resultado.
  - Criar `docs/models/qwen4-35b-a3b.md` e `docs/models/swift-inkling-2-mini.md` com pack, revisão, runtime, números e vereditos.
  - Atualizar `docs/local-llm-reference.md` e `docs/models/qwen3.8-flash-next.md` com a versão do launcher, e com um peso novo se ele for candidato.
  - Uma página em `reports/` só se o usuário pedir; nesse caso, com card em `reports/index.html`.
- [ ] **Step 3: Servidor do usuário.** Conferir a porta 8585 com o launcher da Task 2.
- [ ] **Step 4: Push e PR,** só com pedido do usuário. O corpo termina em `🤖 Generated with [Claude Code](https://claude.com/claude-code)`. Não fazer merge.

### Task 9: 1M de contexto na 1.7.7 (adendo de 2026-12-08, pedido do usuário)

O perfil `1m` não rodou na 1.7.7, e a 1.6.1 tem 1 rep só (7.0 s). A fila mede as duas versões no mesmo dia, com o `k2` a 1000000.

- **Ordem:** `k2j`, `k2h`, `k2h`, `k2j`, um boot por posição, tag `m1p<posição>`.
- **Cenários:** `cold,identical,append,tool_turn`. O `middle_mutation` sai, porque refaz o prefill inteiro em todas as versões.
- **Regra "1M":** `T_turno(k2j) ≤ 1.05 × T_turno(k2h)`, zero erros HTTP e zero `capacity_exhausted` no log de boot. Com 2 reps por versão, uma razão entre 1.05 e 1.10 fica sem veredito.

- [x] **Step 1: Fila.** `logs/chain-t9.sh`, cerca de 2 h. O servidor do usuário volta no fim, com novas tentativas.
- [x] **Step 2: Resultado.** Gravar `results/etapa9-1m.md` e atualizar o summary, o card do Flash-Next e o comentário do launcher.

### Fora da fila, só com pedido do usuário

- **Terminal-Bench 2.1** de um peso que passe em "Candidato a driver".
- **Inkling-2-Mini base**, para medir a economia de thinking do Swift contra a base.
- **Harnesses do MacBook** nas versões novas.
