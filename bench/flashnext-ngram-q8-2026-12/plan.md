# Flash-Next com a tabela n-gram em `Q8_0` — runbook (2026-12-09)

> **Status (2026-12-09): preparada, não rodou.** O usuário pediu para salvar a campanha e rodar depois. Os scripts
> passam nos testes do MacBook (`tests/test_ngram.py`). Nada foi baixado nem montado no rig.

**Pergunta:** trocar a tabela n-gram do driver de `IQ4_NL` para `Q8_0` mantém a velocidade, a memória e a qualidade
medidas do driver no Splash 1.7.7?

Fontes externas medem um ganho pequeno de qualidade com a `Q8_0`: no Flash-Next base, a KLD cai de 0,0255 para 0,0162 e
o top-1 sobe de 95,0% para 96,2%, com a mesma velocidade. A tabela do Swift é a do modelo base, byte por byte, então
essa medição vale para o driver. Achados e fontes: [nota de 09/12](../../research/flashnext-ngram-precision-20261209.md).
A campanha não mede KLD. Ela verifica que a troca não custa velocidade, memória nem qualidade no rig. Com isso, o ganho
medido fora do rig decide a troca.

## Braços

Os dois braços usam o Splash 1.7.7 com as flags do launcher (`--verify-rows auto --idle-release off --language-only
--no-webui --offline`), contexto 262144, PLE `auto`, effort `xhigh`, temperature 1.0. Só a tabela muda.

| braço | pack | tabela n-gram | shard 1 | onde |
|---|---|---|---:|---|
| `k2j` (controle) | ukisai Swift 1.5 `IQ4_XS`, `0142554` | `IQ4_NL`, 27.466 MiB | 44,8 GB | cache do HF, já no rig |
| `t8j` | o mesmo pack com a tabela trocada (pack `t8`) | `Q8_0`, 51.880 MiB | 70,4 GB | `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8`, montado pelo `build-pack.sh` |

**Por que um pack local.** O Splash 1.7.7 não lê uma tabela separada do pack: não há `--ple` nem flag parecida
([help](../stack-updates-2026-12/results/splash-177-help.txt)). O `build-pack.sh` baixa o shard 2 do `Q4_K_L` do ukisai,
na mesma revisão, que guarda só a tabela `Q8_0` (54,4 GB). Depois, o `gguf_swap_table.py` regrava o shard 1 do
`IQ4_XS` com essa tabela. Os outros 271 tensores do shard 1 e os shards 2 e 3 não mudam. O padrão é o do `z4` da
[swift-uncensored](../swift-uncensored-2026-11/plan.md): uma entrada `rig-local` no cache do HF, servida com
`--offline`.

## Regra de decisão

A tabela `Q8_0` passa se todas as condições valem:

| regra | condição | fonte |
|---|---|---|
| **Carga** | o Splash 1.7.7 sobe o `t8j` e responde no smoke; o log de boot mostra a tabela com ~51.880 MiB | Task 1 |
| **Velocidade** | `T_turno` e cold TTFT do `t8j` ≤ 1,05 × os do `k2j`; decode ≥ 0,95 × | Task 2, `compare.py` |
| **Memória** | pico de memória wired do `t8j` ≤ o do `k2j` + 1,0 GB | Task 2, `compare.py` |
| **Gates** | `summarize_driver.py` passa nos dois braços: zero HTTP 4xx/5xx, needles, hit ≥ 0,90, swap Δ ≤ 0,5 GB; 3 boots por braço | Task 2, `compare.py` |
| **Tool calls** | `fp0` com 20/20 sessões, como o `k2j` na stack-updates | Task 3 |
| **Contexto longo** | longctx 16/16 a 131072 e a 262144 | Task 3 |
| **Qualidade** | G1 do `summarize_ab.py` contra o `k2h` v161 da splash161 (300 de 336), por suíte | Task 3 |

- **Tudo passa:** recomendar a troca do launcher para o pack `t8`. A troca fica com o usuário.
- **"Carga" falha:** a campanha termina. Registrar o erro do Splash e propor uma issue no `incoai/splash` (pedido de
  `--ple` ou de tabela `Q8_0`). Abrir a issue fica com o usuário.
- **"Velocidade" ou "Memória" falha:** a tabela fica em `IQ4_NL`. Anotar a leitura do SSD por boot, porque uma linha
  `Q8_0` tem 170 bytes contra 90.
- **"Qualidade" falha numa suíte:** repetir a suíte uma vez no `t8j` antes do veredito, como na stack-updates.

## Restrições

- **Rig:** Mac Studio M4 Max 128 GB, `ssh vitor@mac-studio`. Worktree do rig: `~/LocalProjects/macstudio-local-llm-stackupd`.
- **Runtime:** `~/.local/opt/qwen38/splash-v1.7.7/`. Não instalar outra versão durante a campanha.
- **Disco:** o `build-pack.sh` para se o volume tiver menos de 140 GB livres (54,4 GB do download + 70,4 GB do shard 1
  novo + margem). Em 13/11, o rig tinha 615 GB livres.
- **Driver:** a porta 8585 fica fora do ar durante cada fila. As filas não começam com outro teste ou request ativo, e
  religam o driver no fim, também em caso de erro.
- **Idioma e commits:** prosa em pt-BR; código e git em inglês. Commits `bench(flashnext-ngram-q8-2026-12): ...`.
- **Saídas:** `results/` rastreado, com os JSONL por questão da bateria. `logs/` ignorado.

## Arquivos

| arquivo | papel |
|---|---|
| `scripts/gguf_swap_table.py` | copia um shard GGUF com a tabela de outro arquivo; `--check` mostra o tipo e o tamanho da tabela |
| `scripts/build-pack.sh` | baixa a tabela `Q8_0` e monta o pack `t8` no cache do HF do rig |
| `scripts/chain-ngram.sh` | filas `smoke` (um boot do `t8j` a 32K) e `speed` (`c t t c c t` a 256K) |
| `scripts/compare.py` | tabela e veredito da fila `speed` |
| `scripts/run-arm.sh` | `run-candidate.sh` com `results/` e `logs/` desta campanha |
| `tests/test_ngram.py` | troca da tabela em GGUFs sintéticos, filas em `--dry-run`, `build-pack.sh --print`, regra do `compare.py` |
| `../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh` | braço `t8j` e pack `t8` |

## Tasks

Tempo estimado: 30 min de montagem (depende da rede), 15 min de smoke, 1h30 de velocidade e cerca de 11 h de qualidade.
O driver fica fora do ar no smoke, na velocidade e na qualidade.

### Task 0: Preparar o rig

- [ ] **Step 1: Código no rig.** Copiar a campanha e o `run-candidate.sh` desta branch, que parte da `main` `7429429`.
  Antes de trocar o arquivo do rig, comparar os dois. A diferença esperada é o braço `t8j` e, se o rig ainda estiver
  em `d70b1b38`, a tag 1.7.8 da splash178-parallel.

  ```bash
  rsync -a --exclude logs --exclude results bench/flashnext-ngram-q8-2026-12 vitor@mac-studio:LocalProjects/macstudio-local-llm-stackupd/bench/
  rsync -a bench/qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh vitor@mac-studio:LocalProjects/macstudio-local-llm-stackupd/bench/qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh.new
  ssh vitor@mac-studio 'cd ~/LocalProjects/macstudio-local-llm-stackupd/bench/qwen38-flashnext-daily-driver-2026-09/scripts && diff run-candidate.sh run-candidate.sh.new'
  ssh vitor@mac-studio 'cd ~/LocalProjects/macstudio-local-llm-stackupd/bench/qwen38-flashnext-daily-driver-2026-09/scripts && mv run-candidate.sh.new run-candidate.sh'
  ```

  Rodar o `mv` só se o `diff` mostrar apenas essas linhas. Se mostrar outras, parar e reconciliar os dois arquivos.
- [ ] **Step 2: Dry-run no rig.** `bash scripts/chain-ngram.sh speed --dry-run` e `bash scripts/build-pack.sh --print`
  na pasta da campanha. Esperado: 6 boots, `rig-local/...ngramQ8:IQ4_XS` só nos boots `t`.
- [ ] **Step 3: Montar o pack.** Roda com o driver no ar: o download e a escrita não usam a GPU.

  ```bash
  ssh vitor@mac-studio 'cd ~/LocalProjects/macstudio-local-llm-stackupd/bench/flashnext-ngram-q8-2026-12 && mkdir -p logs && nohup bash scripts/build-pack.sh > logs/build.log 2>&1 < /dev/null &'
  ```

  Esperado em `logs/build.log`: `Q4_K_L-00002-of-00004.gguf: per_layer_token_embd.weight Q8_0 [160, 320001536] 51880 MiB`,
  depois o shard 1 novo com `Q8_0` e 70,42 GB, e `BUILD: done`. Gravar o disco livre antes e depois em
  `results/etapa0-pack.md`.

### Task 1: Smoke

- [ ] **Step 1:** `bash scripts/chain-ngram.sh smoke` no rig, com `nohup` como no Step 3.
- [ ] **Step 2:** Ler `logs/t8j-32768-t1.0-smoke-boot.log` e `results/t8j-32768-t1.0-smoke.jsonl`. Gravar em
  `results/etapa1-smoke.md`: tempo até `/health`, a linha do boot sobre a tabela PLE, o pico de RAM, as needles e o erro,
  se o Splash recusar o pack. Se recusar, aplicar a regra "Carga" e parar.

### Task 2: Velocidade e memória a 256K

- [ ] **Step 1:** `bash scripts/chain-ngram.sh speed` no rig, com `nohup`. A fila roda `compare.py` no fim e imprime
  `CHAIN-ngram-speed: done` e `user server up`.
- [ ] **Step 2:** Copiar `results/` para o MacBook. Escrever `results/etapa2-velocidade.md` com a tabela de
  `compare.md` e, de `status.json`, o cache de linhas da tabela, a leitura do SSD por boot e os gaps de decode.

### Task 3: Qualidade

Roda só se a Task 2 passar. Os comandos são os da stack-updates ([plan](../stack-updates-2026-12/plan.md), Tasks 4 e 5),
com o braço `t8j` e o sufixo `ng`. Cada script para o servidor da porta 8585 e sobe o braço; religar o driver no fim
com `tools/scripts/serve-flashnext-splash.sh`.

- [ ] **Step 1: Tool calls.** `toolcall-probe.sh t8j --sessions 20 --suffix ng --max-tokens 2048`
  (`bench/stack-updates-2026-10/scripts/`).
- [ ] **Step 2: Contexto longo.** `longctx_probe.py --context 131072` e `--context 262144` no `t8j`
  (`bench/splash-longctx-2026-10/scripts/`).
- [ ] **Step 3: Bateria.** `run-battery.sh t8j ng --suites "humaneval gpqa livecodebench if jdhodges veerman" --ctx 262144`
  (`bench/flashnext-next-steps-2026-10/scripts/`), effort `xhigh`. Commitar os JSONL por questão.
- [ ] **Step 4: Resumo.** `summarize_ab.py`, G1 e G2, contra o `k2h` v161 da splash161. Gravar
  `results/etapa3-qualidade.md` com os vereditos "Tool calls", "Contexto longo" e "Qualidade".

### Task 4: Resumo e card

- [ ] **Step 1:** Escrever `results/summary.md` com o veredito de cada regra.
- [ ] **Step 2:** Atualizar o [card do Flash-Next](../../docs/models/qwen3.8-flash-next.md) e o status deste plano. Se
  tudo passar, propor ao usuário a troca do launcher para o pack `t8`.

## Fora do escopo

- **Tabela BF16 (102,4 GB).** O erro da `Q8_0` contra o BF16 é 0,5% por linha, e o shard 1 passaria de 120 GB.
- **Pack `Q4_K_L` inteiro.** Ele também sobe `token_embd` e `output`, ocupa ~41 GB a mais e põe mais pesos na RAM.
- **KLD no rig.** A medição isolada da tabela precisa de uma referência com a tabela BF16 e de um llama.cpp com `--ple`
  (b12233 ou mais novo). O Delgon já mediu esse caso no modelo base, e a tabela do Swift é a mesma.
- **Troca do driver.** A campanha só recomenda.
