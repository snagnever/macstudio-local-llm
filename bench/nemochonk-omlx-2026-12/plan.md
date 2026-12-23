> Current status: see [campaign.yaml](campaign.yaml).

# NemoChonk-Nano 95B-A7B no oMLX 0.8.8 — runbook (2026-12-21)

> **Para agentes:** use superpowers:subagent-driven-development ou superpowers:executing-plans. Execute as tasks em ordem e marque cada step (`- [ ]` → `- [x]`). Pare só nas condições de "Execução".

**Objetivo:** medir se o NemoChonk-Nano `oQ4e-mtp` no oMLX 0.8.8 cabe no rig a 256K de contexto, e se ele entrega como o driver diário em velocidade, tool calls, contexto longo e qualidade.

**Arquitetura:** o oMLX 0.8.8 serve o pack `oQ4e-mtp` na porta 8000, com uma requisição por vez. A campanha reusa as sondas que já existem (`cache_probe`, `longctx_probe`, `toolcall-probe.sh`, a bateria, `ptbr_probe`, `run-claude-pair.sh`), porque elas falam com qualquer servidor compatível com a API da OpenAI. O código novo é o suporte à linha 0.8 do oMLX no `omlx_config.py`, um braço no `run-omlx.sh`, um candidato no `run-candidate.sh`, o pino de contexto pela API de admin e um timeout configurável no `cache_probe`. O controle é o driver `t8k`, já medido no Splash 1.8.2, e não roda de novo.

**Stack:** bash 3.2 e Python 3.9 stdlib no rig; Python 3.13 no venv do oMLX; pytest via `uv run --no-project --with pytest`; `ssh vitor@mac-studio`.

**Spec:** o pedido do usuário de 21/12 ("crie uma campanha numa nova branch para testar o nemochonk no omlx no rig") e a nota [`research/rig-stack-updates-20261221.md`](../../research/rig-stack-updates-20261221.md), que ainda não tem commit na `main`. Fontes externas: o [card da Mistral](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview), o [card do pack](https://huggingface.co/mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp) e as [notas do oMLX 0.8.8](https://github.com/jundot/omlx/releases/tag/v0.8.8).

## Braços

Todos no oMLX 0.8.8, com o pack `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp`, revisão `a4c320e9bbdc8185075ba58cf82cf51c6d71ca73` (58,47 GB), a requantização de 22/12 com o tronco arredondado para FP8 ([jundot/omlx#6837](https://github.com/jundot/omlx/pull/6837)); o plano de 21/12 fixava a `764746fa`, que o autor do pack substituiu, contexto de 262144 e uma requisição por vez.

| braço | effort | Lightning MTP | papel | o que roda |
|---|---|---|---|---|
| `ncx` | `max` (as sondas enviam `xhigh`) | ligado | **candidato** | tudo |
| `nch` | `high` (padrão do modelo) | ligado | custo do effort | bateria e tool calls, só se o `ncx` passar em "Carga" e "Memória" |
| `ncn` | `max` | desligado | diagnóstico | velocidade a 32K, só se o `ncx` falhar em "Tool calls" ou em "Contexto longo" |
| `t8k` | `xhigh` | — | controle, Splash 1.8.2 | nada; números da [flashnext-ngram-q8](../flashnext-ngram-q8-2026-12/plan.md) |

O `ncx` usa `max` porque as sondas e o controle usam `xhigh`, e o oMLX 0.8.7+ converte `xhigh` em `max`. Os benchmarks do card da Mistral também usam `max`.

## O que já se sabe

**Controle `t8k`** (Swift 1.5 `IQ4_XS` com tabela n-gram Q8_0, Splash 1.8.2, 16 e 17/12). Os números estão em [`results/summary.md`](../flashnext-ngram-q8-2026-12/results/summary.md) da flashnext-ngram-q8:

| medida | 128K | 256K |
|---|---:|---:|
| `T_turno` | 5,8 s | 5,6 s (5,9 s numa fila posterior) |
| cold TTFT | 158,1 s | 332,2 s |
| decode quente | 119,3 tok/s | 126,3 tok/s |

- **Bateria:** GPQA 43/50, LiveCodeBench 48/50, HumanEval 145/164, total 236/264, em 160 min.
- **Tool calls:** 20/20 em `fp0`. **Contexto longo:** 16/16 a 128K e 256K.
- **Memória wired no pico:** 81,2 GB na fila de velocidade e 108,5 GB na bateria.
- **Vazamento de idioma em pt-BR:** 0/30 no `k2k`, os mesmos pesos com a tabela IQ4_NL.

**NemoChonk-Nano, por terceiros.** Nenhum número é de M4 Max.

- **Decode com Lightning MTP, oMLX 0.8.8:** 50,0 tok/s num M2 Max, 96,3 num M3 Ultra, 107,2 num M5 Max ([notas da 0.8.8](https://github.com/jundot/omlx/releases/tag/v0.8.8)).
- **Prefill, oMLX 0.8.8, M3 Ultra 96 GB:** 1 253 a 1 273 tok/s de 8K a 32K, com pico de 58,45 GB no MLX ([PR #6729](https://github.com/jundot/omlx/pull/6729)).
- **Benchmarks do card da Mistral**, atribuídos à Artificial Analysis: Terminal-Bench 4.1 de 32,8 contra 24,2 do Flash-Next.
- **Memória:** a [#6613](https://github.com/jundot/omlx/issues/6613), aberta, relata um salto de 49 GB num M5 Max 128 GB com 2 requisições a 83K. O [PR #6617](https://github.com/jundot/omlx/pull/6617), aberto, relata um M4 Max 128 GB que recusa toda requisição com `prefill_priority: speed` e 2 sessões.
- **Tool calls em streaming:** a [#6638](https://github.com/jundot/omlx/issues/6638), aberta, relata que o Nano corta o texto antes de um marcador de tool call citado em prosa. A chamada sai certa. Ler as sessões de tool call que falharem com esse caso em vista.
- **Servidor parado:** a [#6895](https://github.com/jundot/omlx/issues/6895), aberta, relata que o servidor da 0.8.8 cresceu até 98,75 GB sem requisições e causou kernel panic num M5 Ultra de 96 GB. Não deixar o oMLX ligado depois de uma fila.
- **MTP:** a [#6611](https://github.com/jundot/omlx/issues/6611), aberta, relata que o Lightning MTP muda a saída greedy.
- **O repo nunca rodou o oMLX 0.8.x.** A última medida é do 0.7.2, não adotado: `T_turno` de 10,5 s contra 8,0 s do mlx-serve a 32K ([stack-updates-2026-10](../stack-updates-2026-10/results/etapa6-gsq-coder.md)).

## Regras de decisão (fixadas antes do run)

| regra | passa se |
|---|---|
| **Carga** | o oMLX sobe com o pack; `config.json` tem `model_type` `mistral_large5`; `/v1/models/status` mostra `max_context_window` 262144; a agulha a 32K sai certa; o log tem uma linha `MTP[` e o effort `max` |
| **Memória** | em toda fase: wired no pico ≤ 110 GB, swap Δ ≤ 0,5 GB e zero requisições recusadas por memória |
| **Velocidade** | `T_turno(ncx) ≤ T_turno(t8k)` a 128K (5,8 s) e a 256K (5,9 s), com os gates do `summarize_driver.py` |
| **Tool calls** | ≥ 19 de 20 sessões certas em `fp0` e zero turnos só de thinking |
| **Contexto longo** | 16/16 a 131072 e a 262144 |
| **Qualidade** | contra o `t8k` (236/264): no máximo 5 acertos a menos no total e 3 por suíte |
| **Idioma** | no máximo 1 resposta de 30 com vazamento na sonda pt-BR |
| **Claude Code** | as tarefas `a` e `b` cumpridas numa sessão; o tempo fica só como registro |

- **Passa em tudo:** candidato a driver. A troca do driver fica com o usuário.
- **Falha só em "Velocidade":** candidato a segundo modelo. O resumo traz a razão de `T_turno` e de cold TTFT contra o `t8k`.
- **Falha em "Carga" ou em "Memória":** a campanha para na fase em que falhou. O resumo registra a fase e o erro.
- **Falha em "Tool calls" ou em "Contexto longo":** rodar o `ncn` a 32K e repetir a sonda que falhou sem MTP. Se passar sem MTP, a causa é o Lightning MTP.
- A qualidade usa uma resposta por questão. A regra detecta só uma perda grande; um ganho abaixo de 6 acertos não é conclusão.
- A velocidade do controle é de outro dia. Uma diferença de `T_turno` abaixo de 5% não é conclusão.

## Restrições globais

- **Rig:** Mac Studio M4 Max 128 GB, macOS 26.6.2, `ssh vitor@mac-studio`. Um modelo por vez. Parar o Docker antes de cada fila.
- **Servidor do usuário:** a porta 8585 sai do ar durante a fila. O `queue.sh` religa o driver no fim com `USER_LAUNCHER=$HOME/rig-drivers/serve-flashnext.sh`. Nunca apagar nem mover nada em `~/rig-drivers/`.
- **Runtime:** oMLX `v0.8.8`, commit `9e7ef0703f902d0bbcdd5e61f707aef590cc9359`, em `~/.local/opt/qwen38/omlx-v0.8.8/`. Instalar pela wheel `omlx-0.8.8-cp313-cp313-macosx_15_0_universal2.whl`, SHA-256 `17c319bcf6a4c91a31ef36e4799a61bca11b00fb467c45bc8fe9bafe8dbeb939`. Usar pip 26.0 ou mais novo; o pip 24.1 a 25.3 falha com `Invalid version: 'music'`. Não tocar no `~/.local/bin/omlx` (0.6.4) nem no `~/.omlx`.
- **Pack:** só o `oQ4e-mtp` da `mlx-community`. Um pack com `model_type` `nemochonk` não carrega no oMLX.
- **Servidor:** `omlx serve --host 127.0.0.1 --port 8000 --headless --no-hf-cache --max-concurrent-requests 1 --memory-guard balanced --paged-ssd-cache-max-size 100GB`, com `--base-path` novo a cada boot em `logs/omlx/<run>/`. Sem `--memory-guard-gb`. Sem `--hot-cache-max-size`.
- **Ajustes do modelo** (em `model_settings.json`): `mtp_enabled: true` (`false` no `ncn`), `skip_vision_encoder: true`, `max_context_window: 262144`, `temperature 1.0`, `top_p 1.0`, `min_p 0.005`, `force_sampling: true`. O `prefill_priority` fica no padrão, `context`.
- **Sampling:** o do card da Mistral. O `force_sampling` do oMLX 0.8.8 força só `temperature`, `top_p` e `top_k`; para `min_p` e penalidades, a requisição vence ([schema](results/etapa0-omlx-08-schema.md)). Por isso o `run-arm.sh` faz toda sonda enviar `min_p 0.005`. O smoke confere `temperature`, `top_p` e `top_k` com `seed` fixo.
- **Effort:** o modelo aceita `low`, `high` e `max`. O thinking não desliga.
- **Timeouts:** o `cache_probe` e o `tool_loop.py` param em 900 s. Um prefill frio de 256K abaixo de 290 tok/s passa disso. A Task 1 cria `QWEN38_PROBE_TIMEOUT_S`, e esta campanha usa 3600.
- **Idioma e commits:** prosa em pt-BR; código e git em inglês. Commits `bench(nemochonk-omlx-2026-12): ...`, com `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>` no fim.
- **Registros:** todo registro tem `wall_start` e `wall_end`, e chamada de modelo tem `prompt_tokens` e `completion_tokens`. `results/` é rastreado, com as respostas por questão. `logs/` é ignorado.

## Review Focus

1. **Sampling da Qwen em vez do da Mistral.** As sondas fixam `top_p 0.95` e `top_k 20`. Esperado: o servidor usa `top_p 1.0` e `min_p 0.005` em toda requisição. Teste: `test_arm_settings_force_mistral_sampling` (Task 1) e o Step 4 do smoke (Task 3).
2. **Thinking fora do campo que a sonda lê.** O `cache_probe` lê só `delta.reasoning_content`. Se o oMLX enviar `reasoning`, o thinking some das contas e o TTFT visível fica errado. Teste: `test_stream_reads_both_reasoning_fields` (Task 1).
3. **Contexto que não chega ao servidor.** O `run-omlx.sh` ignora `QWEN38_CTX_SIZE`, e o padrão global do oMLX é 32768. Esperado: toda fase confere `max_context_window` em `/v1/models/status` antes de medir. Teste: `test_print_shows_context_pin` (Task 1) e a regra "Carga".
4. **Salto de memória no prefill longo.** A #6613 mostra +49 GB além do guard. Esperado: o `mem-sampler.sh` roda em toda fase, e a fila para se o wired passa de 118 GB. Teste: `test_guard_stops_on_wired` (Task 2).
5. **`tool_choice: "required"` ignorado.** O template da Mistral não tem IDs de tool call, e o servidor pode responder com texto. Isso reprovaria o modelo por causa do servidor. Esperado: o smoke separa "sem tool call" de "tool call com JSON inválido". Teste: Step 5 do smoke (Task 3).

## Execução

- **Código no rig:** push da branch e um worktree próprio: `ssh vitor@mac-studio 'cd ~/LocalProjects/macstudio-local-llm && git fetch origin && git worktree add ~/LocalProjects/macstudio-local-llm-nemochonk bench/nemochonk-omlx-2026-12'`.
- **Fila:** `cd bench/nemochonk-omlx-2026-12 && mkdir -p logs && nohup caffeinate -i bash scripts/start.sh > logs/start.log 2>&1 < /dev/null &`. `touch logs/STOP` encerra a fila depois da linha atual.
- **Falha:** uma linha que falha não para a fila, salvo as linhas de gate (`load-ncx` e as linhas `memory-*` das fases `b`, `c` e `d`), que criam `logs/STOP`. O `start.sh` não reinicia a fila enquanto existe um marcador de gate com falha em `logs/done/`.
- **Contexto:** todo boot confere `max_context_window` com o `pin_context.py` antes de medir; a falha encerra a linha com saída 70.
- **Pare e espere o usuário se:**
  1. a wheel do oMLX 0.8.8 não instalar, ou os kernels nativos não carregarem;
  2. o `ncx` não subir, ou falhar em "Carga";
  3. disco livre < 150 GB, swap Δ > 2 GB, wired > 118 GB ou kernel panic;
  4. o driver do usuário não voltar na porta 8585 no fim de uma fila;
  5. a bateria do `ncx` passar de 10 h.
- **Publicação:** não comentar nem abrir issue no GitHub sem pedido do usuário.

## Tempo estimado no rig

Não existe medida do modelo num M4 Max; os tempos abaixo são estimativas.

| fase | conteúdo | estimativa |
|---|---|---:|
| pré-voo | instalação e download de 58,5 GB | 40 min |
| `a` | smoke a 32K | 15 min |
| `b` | velocidade a 32K, 128K e 256K, 2 reps | 1 h 30 |
| `c` | contexto longo, tool calls, sonda pt-BR | 1 h 30 |
| `d` | bateria do `ncx` | 4 a 8 h |
| `e` | Claude Code, tarefas `a` e `b` | 30 min |
| `f` | bateria e tool calls do `nch` | 3 a 6 h |

## Arquivos

| arquivo | papel |
|---|---|
| `scripts/run-arm.sh` | `ncx`, `nch`, `ncn` → `run-candidate.sh` com o effort e os ajustes do braço |
| `scripts/download.sh` | pack com revisão fixa, conferência de `model_type` e de tamanho |
| `scripts/pin_context.py` | lê `/v1/models/status`; sai com 1 se `max_context_window` difere do pedido |
| `scripts/smoke.sh`, `smoke_checks.py` | os gates da regra "Carga"; grava `results/smoke-<braço>.json` |
| `scripts/guard.sh` | disco, swap e wired; usado como `GUARD` do `queue.sh` |
| `scripts/queue.txt`, `queue-nch.txt`, `queue-ncn.txt` | fila principal, braço de effort e diagnóstico |
| `scripts/toolcall.sh`, `battery.sh`, `longctx-arm.sh` | sondas com o effort do braço, a 262144 |
| `scripts/start.sh` | download, espera de outras filas, fila e resumo |
| `scripts/decide.py` | aplica as regras; grava `results/rules.json` e `results/tables.md` |
| `tests/test_nemochonk_omlx.py` | testes |
| `../qwen3.8-prefix-cache/scripts/omlx_config.py` | linha 0.8 do oMLX e as chaves novas de `model_settings` |
| `../qwen3.8-prefix-cache/scripts/run-omlx.sh` | braços `NX`, `NH`, `NN`; flags novas do `serve` |
| `../qwen3.8-prefix-cache/config/omlx-arms.json` | modelo `nemochonk-nano-oq4e` e os três braços |
| `../qwen3.8-prefix-cache/scripts/sse_client.py`, `cache_probe.py` | `QWEN38_PROBE_TIMEOUT_S`; leitura de `reasoning` e de `reasoning_content` |
| `../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh` | candidatos `ncx`, `nch`, `ncn` |
| `../qwen4-vs-flashnext-2026-12/scripts/queue.sh` | usado sem mudança, com `USER_LAUNCHER` |

## Tasks

### Task 0: Base da branch

A branch já tem o merge da `main` de 21/12 (`7a82da47`), com o `queue.sh` que aceita `USER_LAUNCHER` e com os resultados do controle.

- [x] **Step 1:** `git merge origin/main`, feito em 21/12.
- [x] **Step 2:** Antes de escrever código, fazer `git merge origin/main` de novo se a `main` tiver mudado. Conferir: `grep -c USER_LAUNCHER bench/qwen4-vs-flashnext-2026-12/scripts/queue.sh` devolve 2 ou mais.
- [x] **Step 3:** Rodar `uv run --no-project --with pytest python -m pytest --import-mode=importlib bench/qwen4-vs-flashnext-2026-12/tests -q`. Esperado: passa.

### Task 1: oMLX 0.8.8 e os braços

**Interfaces:**
- `run-omlx.sh <NX|NH|NN> [--print]`. Lê `OMLX_MODEL_ROOT`, `QWEN38_OMLX_BIN`, `QWEN38_OMLX_EXPECTED_VERSION` e, agora, `QWEN38_CTX_SIZE`.
- `run-candidate.sh <ncx|nch|ncn> <ctx> [--exec CMD] [--print]`: `RUNTIME=omlx`, `REV=v0.8.8`, `PORT=8000`, `ARM` `NX`, `NH` ou `NN`.
- `scripts/run-arm.sh <ncx|nch|ncn> <ctx> [args do run-candidate.sh]`. Exporta `FLASHNEXT_EFFORT` (`xhigh` no `ncx` e no `ncn`, `high` no `nch`) e `QWEN38_PROBE_TIMEOUT_S=3600`. Saída 64 = braço inválido.
- `stream_chat(base_url, payload, timeout_s=None, headers=None)`: `timeout_s=None` lê `QWEN38_PROBE_TIMEOUT_S`, com padrão 900.

- [x] **Step 1: Ler o schema da linha 0.8.** Em `omlx/model_settings.py` e `omlx/settings.py`, na tag `v0.8.8`, anotar `SETTINGS_VERSION` e o nome exato das chaves `mtp_enabled`, `skip_vision_encoder`, `max_context_window`, `temperature`, `top_p`, `min_p`, `force_sampling` e da chave que permite inferência sem API key em `127.0.0.1`. Gravar o resultado em `results/etapa0-omlx-08-schema.md`. Se uma chave não existir, parar e perguntar ao usuário.
- [x] **Step 2: Escrever os testes que falham.**

  ```python
  def test_omlx_08_line_is_known():
      assert model_settings_version_for("0.8.8") == SCHEMA_08      # value from Step 1

  @pytest.mark.parametrize("arm,mtp", [("NX", True), ("NH", True), ("NN", False)])
  def test_arm_settings_force_mistral_sampling(arm, mtp):
      s = arm_settings(arm)                                         # model_settings of the arm
      assert s["mtp_enabled"] is mtp and s["skip_vision_encoder"] is True
      assert (s["temperature"], s["top_p"], s["min_p"], s["force_sampling"]) == (1.0, 1.0, 0.005, True)

  def test_model_is_the_pinned_pack():
      m = ARMS["models"]["nemochonk-nano-oq4e"]
      assert m == {"repository": "mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp",
                   "revision": "a4c320e9bbdc8185075ba58cf82cf51c6d71ca73"}

  def test_print_shows_context_pin():
      out = sh("run-arm.sh", "ncx", "262144", "--print").stdout
      for want in ("omlx-v0.8.8/bin/omlx", "--host 127.0.0.1", "--port 8000", "--headless", "--no-hf-cache",
                   "--max-concurrent-requests 1", "--memory-guard balanced",
                   "--paged-ssd-cache-max-size 100GB", "max_context_window=262144"):
          assert want in out, want
      assert "--memory-guard-gb" not in out and "--hot-cache-max-size" not in out

  @pytest.mark.parametrize("arm,effort", [("ncx", "xhigh"), ("ncn", "xhigh"), ("nch", "high")])
  def test_effort_per_arm(arm, effort):
      assert f"FLASHNEXT_EFFORT={effort}" in sh("run-arm.sh", arm, "32768", "--print").stdout

  def test_unknown_arm_exits_64():
      assert sh("run-arm.sh", "zzz", "32768", "--print").returncode == 64

  def test_old_arms_keep_their_command():                           # FG on 0.7.2 prints the same line as before
      assert sh_omlx("FG", "--print", QWEN38_OMLX_EXPECTED_VERSION="0.7.2").stdout == FG_GOLDEN

  def test_stream_reads_both_reasoning_fields():
      for key in ("reasoning_content", "reasoning"):
          r = parse_stream(sse_lines({key: "think"}, {"content": "ok"}))
          assert r.reasoning_text == "think" and r.text == "ok"

  def test_timeout_comes_from_env(monkeypatch):
      monkeypatch.setenv("QWEN38_PROBE_TIMEOUT_S", "3600")
      assert resolve_timeout(None) == 3600 and resolve_timeout(120) == 120
  ```

- [x] **Step 3:** Rodar `uv run --no-project --with pytest python -m pytest --import-mode=importlib bench/nemochonk-omlx-2026-12/tests -q`. Esperado: falha.
- [x] **Step 4:** No `omlx_config.py`, adicionar a linha `"0.8"` e deixar passar as chaves novas de `model_settings`. No `omlx-arms.json`, adicionar o modelo e os braços `NX`, `NH`, `NN`. O `omlx_version` do arquivo não muda; a versão vem de `QWEN38_OMLX_EXPECTED_VERSION`.
- [x] **Step 5:** No `run-omlx.sh`, adicionar os três braços à lista. Só para eles, passar ao `serve` as flags da seção "Restrições globais" e gravar `max_context_window` a partir de `QWEN38_CTX_SIZE`. Os braços antigos mantêm a linha de comando atual.
- [x] **Step 6:** No `run-candidate.sh`, criar os candidatos `ncx`, `nch` e `ncn` a partir do bloco `r1)`, com `OMLX_088="$HOME/.local/opt/qwen38/omlx-v0.8.8"` e `QWEN38_OMLX_EXPECTED_VERSION=0.8.8`.
- [x] **Step 7:** No `sse_client.py`, implementar `resolve_timeout(timeout_s: Optional[int]) -> int` e a leitura dos dois campos de thinking. Escrever `scripts/run-arm.sh`.
- [x] **Step 8:** Rodar os testes desta campanha e os da qwen3.8-prefix-cache, da qwen38-flashnext-daily-driver e da qwen4-vs-flashnext. Esperado: todos passam. Commitar.

### Task 2: Download, guard, regras e fila

**Interfaces:**
- `download.sh [--print]`: instala o oMLX se `~/.local/opt/qwen38/omlx-v0.8.8` não existir, e baixa o pack com `fetch_pack.py --receipt results/etapa0-download.json`. Saídas: 65 = SHA-256 da wheel errado, 66 = `model_type` diferente de `mistral_large5`, 67 = tamanho total diferente de 58472963532 bytes.
- `pin_context.py --base-url URL --model ID --want 262144`: saída 0 ou 1.
- `guard.sh`: saída 0, ou 1 se disco livre < 150 GB, swap Δ > 2048 MB ou wired > 118 GB. Lê `GUARD_VM_STAT` e `GUARD_DF` nos testes.
- `decide.py <load|memory|speed|final> <braço>`: saída 0 = passa, 1 = falha, 66 = incompleto. O controle vem de `CONTROL = {"t_turno": {131072: 5.8, 262144: 5.9}, "battery": {"gpqa": 43, "livecodebench": 48, "humaneval": 145}}`.

- [x] **Step 1: Escrever os testes que falham.**

  ```python
  def test_guard_stops_on_wired(tmp_path):
      assert guard(tmp_path, wired_gb=117, free_gb=200, swap_mb=0) == 0
      assert guard(tmp_path, wired_gb=119, free_gb=200, swap_mb=0) == 1
      assert guard(tmp_path, wired_gb=90, free_gb=149, swap_mb=0) == 1
      assert guard(tmp_path, wired_gb=90, free_gb=200, swap_mb=2049) == 1

  @pytest.mark.parametrize("peak,swap,refused,want", [(110.0, 0.5, 0, 0), (110.1, 0, 0, 1), (90, 0.6, 0, 1), (90, 0, 1, 1)])
  def test_memory_rule(tmp_path, peak, swap, refused, want):
      phase(tmp_path, "ncx", "b", peak_wired_gb=peak, swap_delta_gb=swap, refused=refused)
      assert decide(tmp_path, "memory", "ncx") == want

  @pytest.mark.parametrize("t128,t256,want", [(5.8, 5.9, 0), (5.81, 5.0, 1), (5.0, 5.91, 1)])
  def test_speed_rule(tmp_path, t128, t256, want):
      speed(tmp_path, "ncx", {131072: t128, 262144: t256})
      assert decide(tmp_path, "speed", "ncx") == want

  def test_quality_margins(tmp_path):
      assert final(tmp_path, gpqa=40, lcb=46, he=145) == 0          # 231 of 264, -3 and -2 per suite
      assert final(tmp_path, gpqa=39, lcb=48, he=145) == 1          # -4 in one suite
      assert final(tmp_path, gpqa=41, lcb=46, he=143) == 1          # 230 of 264

  def test_speed_only_failure_is_second_model(tmp_path):
      v = verdict(tmp_path, speed_ok=False, others_ok=True)
      assert v["verdict"] == "second-model" and v["t_turno_ratio"][131072] > 1

  def test_partial_battery_has_no_verdict(tmp_path):
      assert final(tmp_path, gpqa=43, lcb=48, he=145, rows=263) == 66

  def test_queues_parse():
      for q in ("queue.txt", "queue-nch.txt", "queue-ncn.txt"):
          assert sh_queue("--dry-run", q).returncode == 0
  ```

- [x] **Step 2:** Implementar `download.sh`, `pin_context.py`, `guard.sh` e `decide.py`. O `decide.py` importa `load_battery` e `toolcall` do `summarize.py` da qwen4-less-thinking, e lê o `T_turno` da saída do `summarize_driver.py`. O `summarize_driver.py` aplica os gates só a 32K e 128K; o `decide.py speed` confere a 256K os mesmos gates: zero HTTP 4xx/5xx, agulhas certas e hit ≥ 0,90 em `append` e `tool_turn`.
- [x] **Step 3:** Escrever `queue.txt`, com `PORTS="8585 11234 8000"`, `GUARD=scripts/guard.sh` e `USER_LAUNCHER=$HOME/rig-drivers/serve-flashnext.sh`:

  | fase | linhas |
  |---|---|
  | `a` | `smoke.sh ncx`; `decide.py load ncx`; falha cria `logs/STOP` |
  | `b` | `cache_probe` do `ncx` a 32768, 131072 e 262144, 2 reps, com `idle-gate.sh` entre bandas; `decide.py memory ncx`; falha cria `logs/STOP`; `decide.py speed ncx` |
  | `c` | `longctx-arm.sh ncx 262144 131072 262144`; `toolcall.sh ncx`; `ptbr_probe.py` com 30 prompts |
  | `d` | `battery.sh ncx` |
  | `e` | `run-claude-pair.sh --sessions 1 --pair a,b --tag ncx`, com `ANTHROPIC_BASE_URL=http://127.0.0.1:8000` |
  | fim | `decide.py final ncx` |

  A `queue-nch.txt` tem `toolcall.sh nch` e `battery.sh nch`. A `queue-ncn.txt` tem o `cache_probe` do `ncn` a 32768 e uma linha comentada para a sonda que falhou.
- [x] **Step 4:** Escrever `smoke.sh` e `start.sh`, este a partir do da qwen4-less-thinking. Rodar os testes e commitar.

### Task 3: Pré-voo e smoke no rig

- [x] **Step 1:** Criar o worktree no rig (seção "Execução"). Conferir que nenhuma outra fila usa o rig: `pgrep -fl "queue.sh|start.sh"` não devolve nada.
- [x] **Step 2:** Rodar `bash scripts/download.sh`. Conferir os kernels nativos: `~/.local/opt/qwen38/omlx-v0.8.8/bin/python -c "from omlx.custom_kernels import native_kernel_status; print(native_kernel_status())"`. Gravar a saída, a versão do MLX e `sysctl iogpu.wired_limit_mb` em `results/etapa0-preflight.md`.
- [x] **Step 3:** Rodar `bash scripts/smoke.sh ncx`. O smoke sobe o `ncx` a 262144 e confere, nesta ordem:
  1. `GET /health` devolve `healthy` em até 10 min, sem API key;
  2. `pin_context.py --want 262144` sai com 0, e `reasoning_levels` é `["low", "high", "max"]`;
  3. a agulha a 32K sai certa, e o `usage` tem `prompt_tokens_details.cached_tokens`;
  4. o log `logs/omlx/<run>/logs/server.log` tem uma linha `MTP[`, e a requisição com `top_p 0.95` e `top_k 20` roda com o sampling do servidor;
  5. uma chamada com `tool_choice: "required"` devolve uma tool call com JSON válido;
  6. uma segunda requisição com o mesmo prefixo tem `cached_tokens` ≥ 0,90 do prompt.
- [x] **Step 4:** Gravar `results/etapa1-smoke.md` com o resultado de cada item, o tempo de carga, o wired no pico e o nome do campo de thinking no stream. Se o item 4 não puder ser conferido pelo log, comparar duas respostas com `seed` fixo, uma com o sampling da sonda e outra sem sampling. Se um item falhar, parar e perguntar ao usuário.

### Task 4: Fila principal

- [ ] **Step 1:** Iniciar a fila (seção "Execução"). Depois da fase `b`, ler `results/rules.json`. Se "Memória" falhar, a fila já parou; ir à Task 6.
- [ ] **Step 2:** Depois da fase `b`, gravar `results/etapa2-velocidade.md`: decode frio e quente, prefill em tok/s, cold TTFT, `T_turno` e wired no pico por contexto, ao lado do `t8k`. Gravar também `du -sk` da pasta do cache SSD de cada boot.
- [ ] **Step 3:** Depois da fase `c`, ler 10 respostas da sonda pt-BR e as sessões de tool call que falharam. Rodar `reasoning_only.py` e `lang_mix.py` da stack-updates-2026-12 sobre os JSONL. Gravar `results/etapa3-toolcall-longctx.md`.
- [ ] **Step 4:** Depois da fase `d`, rodar `regrade_humaneval.py` da engine-updates-2026-10 e gravar as duas notas do HumanEval. Commitar as respostas por questão.
- [ ] **Step 5:** Conferir que o driver do usuário responde na porta 8585: `curl -s http://mac-studio:8585/v1/models`.

### Task 5: Braços condicionais

- [ ] **Step 1:** Se o `ncx` passou em "Carga" e "Memória": `bash scripts/start.sh scripts/queue-nch.txt`. Gravar no resumo a razão de tokens de thinking e de tempo da bateria, `nch` contra `ncx`.
- [ ] **Step 2:** Se o `ncx` falhou em "Tool calls" ou em "Contexto longo": descomentar a linha da sonda que falhou em `queue-ncn.txt` e rodar a fila.

### Task 6: Resumo

- [ ] **Step 1:** Escrever `results/summary.md`: o veredito de cada regra, a tabela `ncx` contra `t8k`, o custo do effort (`nch`), o tempo de geração e os limites do teste (controle de outro dia, uma resposta por questão, uma requisição por vez).
- [ ] **Step 2:** Criar o card [`docs/models/nemochonk-nano-95b-a7b.md`](../../docs/models/nemochonk-nano-95b-a7b.md) com a licença, o pack, os ajustes do oMLX e o veredito.
- [ ] **Step 3:** Fechar o `campaign.yaml`, rodar `uv run tools/campaigns/runtime.py --write` e `uv run tools/campaigns/build.py`. Commitar e abrir o PR.

## Fora do escopo

- **Splash.** O suporte está no [PR #1312](https://github.com/incoai/splash/pull/1312), sem merge.
- **mlx-serve 26.12.6 e llama.cpp.** Entram em outra campanha se o modelo passar aqui.
- **Duas ou mais requisições ao mesmo tempo.** A #6613 e o PR #6617 estão abertos. Os subagentes do Claude Code ficam fora.
- **Outros packs:** `oQ3e-mtp`, os packs da comunidade e o MoE Expert Offload.
- **Draft DFlash2, visão e o effort `low`.**
- **Matriz de harnesses e Terminal-Bench.** Entram em outra campanha se o `ncx` virar candidato.
