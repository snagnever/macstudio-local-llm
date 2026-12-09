# Sessões paralelas no Splash 1.7.8 — runbook da campanha (2026-12-09)

**Status:** concluída em 2026-12-09. Resultados em [`results/summary.md`](results/summary.md).

> **Para agentes:** REQUIRED SUB-SKILL: use superpowers:executing-plans. Execute as tasks em ordem, sem pedir confirmação entre elas. Marque cada step (`- [ ]` → `- [x]`). Pare só nas condições de parada de "Execução autônoma".

**Objetivo:** instalar o Splash 1.7.8 no rig, medir as sessões paralelas contra a 1.7.7, a 1.5.0 e o mlx-serve, e atualizar a seção 9 ("Parallel sessions", `id="concurrency"`) do [rig card](../../reports/qwen38-flashnext-rig-card.html).

**Arquitetura:** uma fila única roda no rig com `nohup` e não depende do agente nem do MacBook. A fila reusa os braços `k2c*`, `rc*` e `rm*` do `run-candidate.sh`. Um script junta os resumos em `results/section9.json`, e a seção 9 usa só os números desse arquivo e os números antigos que este plano lista.

**Stack:** bash 3.2 e Python 3.9 stdlib no rig; pytest via `uv run --no-project --with pytest`.

**Spec:** o pedido do usuário de 08/12: "instale a 1.7.8 e rode todos os testes necessarios para comparar e atualizar a sessao 9.parallels sesssions; crie um plano para isso, que devera ser executado de forma autonoma" no Mac Studio. O usuário deu esse pedido em resposta à pergunta "Posso preparar a campanha e iniciar a fila no rig, com a porta 8585 fora do ar enquanto ela roda?".

## O que a seção 9 mostra e o que a campanha mede

| parte da seção 9 | hoje | células novas |
|---|---|---|
| cards "1 session", "2 sessions", "2 sessions + subagents"; gráficos `g-ctps`, `g-cmin`, `g-cttft`, `g-cwall` | Splash 1.5.0 e mlx-serve 26.10.3, Claude Code 2.1.292, 30/10 | `rc1`, `rc2`, `rc2s` na 1.7.8 e na 1.5.0; `rm1`, `rm2`, `rm2s` no mlx-serve 26.10.3; `rc2` e `rc2s` na 1.7.7 |
| card "3 or 4 sessions"; gráfico `g-cn` (128K) | Splash 1.5.0, 29/10; mlx-serve | `k2c1`, `k2c2a`, `k2c3a`, `k2c4a` na 1.7.8 a 32K e a 128K, e na 1.5.0 a 128K |
| gráfico `g-c256` | 1.5.0 a 1.7.7 e mlx-serve | `k2c2LL` a 256K, 1.7.8 contra 1.7.7 no mesmo dia |
| dica do limite de 4 requests | só o padrão da 1.7.7 | `rc2s` e `k2c4a` na 1.7.8 com `--max-concurrent-requests 8` |
| dicas de chamada curta (aux p95) e de needles | 1.5.0 | saem dos braços `k2c*a` |

**Por que repetir a 1.5.0 e o mlx-serve:** o Claude Code do rig mudou de 2.1.292 para 2.1.337, e a splash16 mediu variação de até 2× entre dias. Sem controle do mesmo dia, a comparação não vale. A sonda sintética do mlx-serve não usa o Claude Code, então ela fica com os números antigos.

**Fora do escopo:** `--strict-thinking`, bateria de qualidade, Terminal-Bench, carga de 4 h, 512K e 1M, outros pesos, troca do launcher diário e as outras seções da página.

## Restrições globais

- **Rig:** Mac Studio M4 Max 128 GB. Um modelo por vez.
- **Splash 1.7.8:** asset `splash-1.7.8-arm64-macos26.tar.gz`, SHA-256 `6d92a0fdf7b4347e19290519750496b11f365ee4033ed5fdb457a72dc63fa1c2`, em `~/.local/opt/qwen38/splash-v1.7.8/`. Não usar `brew upgrade`. Não instalar outra versão durante a campanha.
- **Peso do Splash:** `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS` @ `0142554c963a8653912c0c8283f05f13f63653f3`. **Peso do mlx-serve:** Dankpaws MLX 4.7bpw @ `13839b7191e0973ff9fea58232267c395b76c6c0`.
- **Claude Code das sessões medidas:** `CLAUDE_BIN=$HOME/.local/opt/harness/claude-2.1.337/claude`, o mesmo em todas as células. Contexto 131072, esforço `xhigh`, tarefas c e d.
- **Células:** cada uma grava em `results/<célula>/` e `logs/<célula>/`.

  | célula | runtime | ambiente |
  |---|---|---|
  | `v178` | Splash 1.7.8 | `FLASHNEXT_SPLASH_TAG=1.7.8` |
  | `v178c8` | Splash 1.7.8, até 8 requests | idem, `FLASHNEXT_SPLASH_XARGS="--max-concurrent-requests 8"`, `FLASHNEXT_SPLASH_REVX=-mc8` |
  | `v177` | Splash 1.7.7 | `FLASHNEXT_SPLASH_TAG=1.7.7` |
  | `v150` | Splash 1.5.0 | `FLASHNEXT_SPLASH_TAG=1.5.0` |
  | `mlx` | mlx-serve 26.10.3 | nenhum |

- **Protocolo térmico:** `idle-gate.sh --minutes 10` antes de cada fase; 120 s entre braços.
- **Idioma e git:** prosa dos `.md` de `bench/` em pt-BR; página, código e git em inglês. Commits `bench(splash178-parallel): ...`, com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` no fim.
- **Saídas:** `results/` rastreado, com os JSONL por request e por sessão. `logs/` ignorado. Nenhum texto de sessão no git.

## Regras de decisão

| veredito | regra |
|---|---|
| **Card "2 sessions"** | `works` se o par termina antes da soma dos solos e todas as tarefas são cumpridas; senão `not worth it` |
| **Card "2 sessions + subagents"** | `works` se o wall do par ≤ soma dos solos da mesma célula; senão `not worth it` |
| **Card "3 or 4 sessions"** | `works` se o pior stream ≤ 2.0 × o `k2c1` da mesma célula a 32K e a 128K; senão `no`. Se 3 e 4 derem vereditos diferentes, separar em dois cards |
| **Limite de 8** | recomendar só se o wall do `rc2s` cair ≥ 10% contra o limite de 4, sem erro HTTP e com contexto servido de 131072 |
| **Launcher (recomendação)** | 1.7.8 ÷ 1.7.7: `k2c1` a 128K ≤ 1.03; pior stream do `k2c2LL` ≤ 1.10; wall de `rc2` e `rc2s` ≤ 1.10; `claim_wait` ≤ 5 s; zero erros HTTP |

A troca do launcher fica com o usuário. O servidor do usuário volta na 1.7.7.

## Review Focus

1. **A 1.7.8 apaga o snapshot do peso.** As notas dizem que updates e remoções recuperam snapshots sem uso do Hub, e a 1.6.1 já apagou um. Esperado: o snapshot fica em 96 278 696 KiB. Guarda: clone APFS na Task 1 e conferência do tamanho antes de cada braço.
2. **O servidor do usuário não volta.** Isso aconteceu em 07/12. Esperado: qualquer saída da fila, com erro ou com `STOP`, religa a porta 8585. Teste: `test_exit_restores_user_server`.
3. **Tráfego de fora na porta 8585.** O Hermes roda no rig e pode mandar requests ao servidor de teste. Esperado: o total de linhas `Done` de cada boot `rc*` fica igual ao do proxy. Uma rep com diferença sai da média e roda de novo.
4. **O Claude Code 2.1.337 não funciona com a 1.5.0 ou com o mlx-serve 26.10.3.** Esperado: o smoke da tarefa `a` passa nas duas células. Se uma falhar, as fases `cc*` pulam essa célula, e a página mantém os números de 30/10 com a data.
5. **Um restart do rig ou um `STOP` perde o progresso.** Esperado: a fila recomeça do primeiro braço sem marcador. Teste: `test_resume_skips_done`.

## Execução autônoma

- **Onde:** uma sessão do Claude Code no Mac Studio, num worktree desta branch. Não arquivar a sessão antes do fim, porque o worktree guarda `logs/`.
- **Fila:** `nohup caffeinate -i bash scripts/queue.sh > logs/queue.log 2>&1 < /dev/null &`. Ela continua se a sessão ou o MacBook parar.
- **Espera:** depois de iniciar a fila, deixe em segundo plano `until grep -q "^QUEUE: done" logs/queue.log; do sleep 60; done`. O fim desse comando acorda a sessão. Se a sessão for retomada antes, leia `logs/queue.log` e continue.
- **Devolver o servidor no meio da campanha:** `touch logs/STOP`. A fila termina o braço atual, religa a 8585 e sai. Para retomar, apague `logs/STOP` e rode o mesmo comando.
- **Falha:** um braço que falha não para a fila.
- **Pare e espere o usuário se:**
  1. a 1.7.8 não subir com o `k2`;
  2. o snapshot mudar de tamanho;
  3. disco livre < 150 GB, swap Δ > 2 GB ou kernel panic;
  4. o servidor do usuário não voltar.
- **Publicação:** commit só na branch local do rig. Sem push, PR, merge ou comentário no GitHub sem pedido do usuário.

## Tempo estimado no rig

| fase | conteúdo | horas |
|---|---|---:|
| smoke | 6 boots curtos | 0.5 |
| `cc1` | 1 sessão, c e d, 2 reps, 3 células | 1.4 |
| `cc2` | par, 3 reps, 4 células | 2.0 |
| `cc2s` | par com subagents, 3 reps, 5 células | 4.0 |
| `syn` | 1 a 4 streams | 8.7 |
| `long` | `k2c2LL` a 256K, 4 boots | 2.2 |
|  | **total** | **~19** |

As durações vêm das filas de 29/10 e de 07/12. A porta 8585 fica fora do ar nesse período.

## Mapa de arquivos

| arquivo | ação | responsabilidade |
|---|---|---|
| `bench/qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh` | Modify | `FLASHNEXT_SPLASH_TAG` aceita `1.7.8` |
| `bench/splash178-parallel-2026-12/scripts/run-arm.sh` | Create | cópia da stack-updates-2026-12, com a célula no caminho das saídas |
| `bench/splash178-parallel-2026-12/scripts/queue.txt` | Create | os braços, um por linha |
| `bench/splash178-parallel-2026-12/scripts/queue.sh` | Create | fila com marcadores, `STOP` e retorno do servidor |
| `bench/splash178-parallel-2026-12/scripts/section9.py` | Create | resumos → `results/section9.json` |
| `bench/splash178-parallel-2026-12/tests/` | Create | testes dos itens acima |
| `reports/qwen38-flashnext-rig-card.html` | Modify | só `<section id="concurrency">` e o bloco JS `/* parallel sessions */` |

Comando de teste: `uv run --no-project --with pytest python -m pytest bench/splash178-parallel-2026-12/tests bench/stack-updates-2026-12/tests -q`.

---

### Task 1: Instalação, fila e smoke

**Interfaces produzidas:**

- `CELL=<célula> bash scripts/run-arm.sh <braço> <ctx> [opções do run-candidate.sh]`. Sem `CELL`, ou com célula desconhecida: exit 64. O `run-arm.sh` aplica o ambiente da tabela de células.
- `queue.txt`: `fase célula braço ctx reps tag [tarefa]`, separados por espaço; `#` inicia comentário. `tarefa` vira `FLASHNEXT_CC_TASK`.
- `queue.sh [--dry-run] [fase ...]`: sem fase, roda todas na ordem do arquivo. `QUEUE_FILE`, `LOGS_DIR`, `RUN_ARM`, `GATE`, `STOP_USER`, `START_USER` e `GAP_S` trocam as partes nos testes. Marcador: `$LOGS_DIR/done/<fase>-<célula>-<braço>-<ctx>-<tag>[-<tarefa>]`, com o exit code dentro, gravado também quando o braço falha. Última linha: `QUEUE: done` ou `QUEUE: stopped`.

**Steps:**

- [x] **Step 1: Pré-voo.** Gravar em `results/preflight.md`: macOS, disco livre, `pgrep -f chain-`, versão do `CLAUDE_BIN`, tamanho do snapshot (`du -skL`) e existência do pack do mlx-serve. Esperado: ≥ 150 GB livres e nenhuma fila ativa.
- [x] **Step 2: Clone de segurança.** `mkdir -p ~/.cache/hf-keep && cp -cR ~/.cache/huggingface/hub/models--ukisai--Swift-1.5-Qwen3.8-Flash-Next-GGUF ~/.cache/hf-keep/`. O clone APFS não ocupa espaço novo. Não apagar no fim; citar o caminho no resumo.
- [x] **Step 3: Testes que falham.**

  ```python
  def test_tag_178_moves_k2c_and_rc():      # k2c4a 131072 e rc2s 131072, CELL=v178 --print: splash-v1.7.8/bin/splash, revisão 0142554...
  def test_cap8_cell_adds_flag():           # CELL=v178c8 rc2s --print: "--max-concurrent-requests 8"; CELL=v178: sem a flag
  def test_cells_write_apart():             # CELL=v177 e CELL=v178 --print: a linha "saida:" tem results/v177/ e results/v178/
  def test_unknown_cell_exits_64():
  def test_queue_dry_run_covers_plan():     # contagem de braços por fase: cc1 12, cc2 12, cc2s 15, syn 15, long 4
  def test_resume_skips_done():             # RUN_ARM falso; segunda execução não chama nenhum braço com marcador
  def test_stop_file_ends_after_current_arm():  # RUN_ARM falso cria STOP no 1º braço: 1 chamada, última linha "QUEUE: stopped"
  def test_exit_restores_user_server():     # RUN_ARM falso com exit 1, e SIGTERM na fila: START_USER é chamado nos dois casos
  ```

- [x] **Step 4: Implementar até passarem**, com a suíte da stack-updates-2026-12 também verde. Partir de `stop_user` e `back_up` em `~/LocalProjects/macstudio-local-llm-stackupd/bench/stack-updates-2026-12/logs/lib.sh` e `chain-t9.sh`. O launcher do servidor do usuário é o `tools/scripts/serve-flashnext-splash.sh 256k` desta branch, que usa a 1.7.7. Antes de cada braço, a fila confere o snapshot e para se o tamanho mudou. Entre células de runtimes diferentes, ela espera as portas 8585 e 11234 ficarem livres.

  Conteúdo de `queue.txt`, na ordem:

  | fase | braços |
  |---|---|
  | `cc1` | para `r1` e depois `r2`: tarefas `c` e `d` em `v178 rc1`, `v150 rc1`, `mlx rm1`; a `r2` inverte a ordem das células |
  | `cc2` | `r1`: `v178 v177 v150 mlx`; `r2`: ordem inversa; `r3`: ordem da `r1`. Braço `rc2`, ou `rm2` no `mlx` |
  | `cc2s` | `r1`: `v178 v178c8 v177 v150 mlx`; `r2`: ordem inversa; `r3`: ordem da `r1`. Braço `rc2s`, ou `rm2s` no `mlx` |
  | `syn` | 3 reps, tag `p1`. A 32768: `v178` com `k2c1 k2c2a k2c3a k2c4a`. A 131072: `v178 k2c1`, `v177 k2c1`, `v150 k2c1`, `v150 k2c2a`, `v177 k2c2a`, `v178 k2c2a`, `v178 k2c3a`, `v150 k2c3a`, `v150 k2c4a`, `v178 k2c4a`, `v178c8 k2c4a` |
  | `long` | `k2c2LL` a 262144, 1 rep: `v177` `p1`, `v178` `p2`, `v178` `p3`, `v177` `p4` |

  Todos os braços `cc*` usam 131072 e 1 rep por boot, com a tag `r1`, `r2` ou `r3`.

- [x] **Step 5: Instalar.** `SPLASH_TAG=1.7.8 INSTALL_EXPECTED_SHA256=6d92a0fdf7b4347e19290519750496b11f365ee4033ed5fdb457a72dc63fa1c2 bash bench/flashnext-next-steps-2026-10/scripts/install-runtime.sh splash`. Esperado: `splash --version` mostra `Splash 1.7.8`. Gravar o `serve --help` em `results/splash-178-help.txt` e as diferenças contra o `splash-177-help.txt` no pré-voo.
- [x] **Step 6: Smoke.** Parar o servidor do usuário. Rodar `rc1` com a tarefa `a`, tag `smoke`, em `v178`, `v178c8`, `v177` e `v150`, e `rm1` em `mlx`. Repetir `v178` no fim, porque ela roda depois das versões antigas. Conferir em cada boot: `task_done`, zero erros HTTP, snapshot igual e contexto servido de 131072 no `/status` (na `v178c8`, também `memory_plan.budget.concurrent_requests`). Gravar em `results/smoke.md`.
- [x] **Step 7: Commit.**

### Task 2: Fila

- [x] **Step 1: Iniciar a fila** com o comando de "Execução autônoma". Conferir nos primeiros 15 min que o primeiro braço terminou com marcador 0.
- [x] **Step 2: Conferir no fim.** Última linha `QUEUE: done`; `/health` e `/v1/models` da porta 8585 respondem; snapshot igual.
- [x] **Step 3: Reps inválidas.** Uma rep `rc*` ou `rm*` é inválida com tráfego de fora (Review Focus 3) ou com erro HTTP. Uma tarefa não cumprida conta como resultado, mas não tem tempo de tarefa. Para cada célula e perfil `cc2` ou `cc2s` com menos de 3 pares com tempo, rodar uma rep extra `r4`, uma vez só. Para um braço `syn` ou `long` com exit diferente de 0, repetir uma vez.
- [x] **Step 4: Commit** dos `results/`.

### Task 3: Resumo

**Interfaces produzidas:** `section9.py --results results --logs logs --out results/section9.json` grava:

```
{"claude": {<célula>: {"alone"|"pair"|"subagents": {"tps_p50", "tps_min", "ttft_p50", "ttft_p90", "first_ttft",
                        "max_concurrent", "requests", "http_errors", "tasks_done", "tasks"},
                       "serial_sum_s", "pair_wall_s", "sub_wall_s", "time_saved"}},
 "streams": {<célula>: {"32768"|"131072": {"1"|"2"|"3"|"4": {"worst_s", "ratio", "aux_p95", "needles_ok", "needles"}}}},
 "long256": {"v177"|"v178": {"worst_s", "reps", "wired_gb", "claim_wait_max_s"}}}
```

- [x] **Step 1: Teste que falha.** `test_section9_matches_published`: `section9.py` sobre os resultados rastreados da claude-code-concurrency-2026-11, montados em `tmp_path/v150`, dá `tps_p50` 126.1 / 89.2 / 82.8, `tps_min` 78.9 / 39.0 / 20.1, `ttft_p90` 1.6 / 4.8 / 8.4, `serial_sum_s` 416.0, `pair_wall_s` 390.8 e `sub_wall_s` 860.9, com tolerância de 0.1. Nas células sem `rc1` (`v177` e `v178c8`), `alone`, `serial_sum_s` e `time_saved` ficam `null`.
- [x] **Step 2: Implementar.** Importar `summarize_claude.py`, `summarize_parallel.py` (`--ref-arm k2c1`) e `summarize_claims.py`; não refazer as contas deles. Os blocos `alone` e `pair` usam só as tarefas c e d.
- [x] **Step 3: `results/summary.md`.** Primeiro a conclusão. Depois: uma tabela 1.7.8 × 1.7.7 × 1.5.0 × mlx-serve por cenário, a tabela de 1 a 4 streams, o `k2c2LL`, o limite de 8, o veredito de cada regra, os desvios e o que não rodou.
- [x] **Step 4: Commit.**

### Task 4: Seção 9 da página

- [x] **Step 1: Teste que falha.** `test_section9_numbers_in_page`: cada valor de `section9.json` usado nos cards e nos gráficos aparece na seção `#concurrency` ou no bloco `/* parallel sessions */`, com 1 casa decimal. `test_only_section9_changed`: o `git diff` da página contra `origin/main` só toca esses dois trechos.
- [x] **Step 2: Editar.**
  - **Cards:** números da `v178` e a pill das regras de decisão.
  - **`g-ctps`, `g-cmin`, `g-cttft`, `g-cwall`:** três séries, `Splash 1.7.8` (classe vazia), `Splash 1.5.0` (`o4`) e `mlx-serve 26.10.3` (`b2`). Ajustar a legenda e os `max`.
  - **`g-cn`:** `v178`, `v150` do dia e os valores atuais do mlx-serve (9.0, 15.6, 20.3 e 33.1 s), com a nota de que eles são de outubro.
  - **`g-c256`:** somar a linha `Splash 1.7.8`. Manter `Splash 1.7.7` em 15.0 s e citar o controle do dia no texto.
  - **Textos:** reescrever `s-note`, cada `p-interp`, o `foot-note` (Claude Code 2.1.337, datas, total de sessões, erros HTTP) e as dicas. Cada frase precisa de um número do `section9.json`. A dica do limite diz o resultado com 4 e com 8. Não afirmar causa que a campanha não mediu.
- [x] **Step 3: Conferir no navegador,** em 1280 px e em 375 px: os seis gráficos aparecem, nenhum rótulo é cortado e o console não tem erro.
- [x] **Step 4: Documentos.** Atualizar a data do card da página em `reports/index.html` e o trecho de concorrência de `docs/models/qwen3.8-flash-next.md`, com link para o `summary.md`.
- [x] **Step 5: Commit** `docs(reports): parallel sessions on Splash 1.7.8 in the Flash-Next rig card`. Pôr o status "concluída" no topo deste plano.
- [x] **Step 6: Relato final ao usuário,** em português: os cards antes e depois, a recomendação do launcher, o estado da porta 8585, a branch e o caminho do clone de segurança. Perguntar se pode fazer push e abrir o PR, porque a página pública só muda depois do merge.
