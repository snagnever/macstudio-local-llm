# Swift 1.5 Flash-Next com a tabela n-gram em `Q8_0` e experts em Q5 — runbook (2026-12-09)

> **Status (2026-12-17): concluída.** A etapa 1 passa em todas as regras. A etapa 2 reprovou no decode a 128K (0,899 ×) na regra
> original de 0,90. Depois de ver esse número, o usuário mudou o mínimo para 0,85. Com a regra nova, a etapa 2 passa em todas
> as regras. Vereditos e números: [results/summary.md](results/summary.md).

**Etapa 1, tabela:** trocar a tabela n-gram do driver de `IQ4_NL` para `Q8_0` mantém a velocidade, a memória e a qualidade
do pack do driver no Splash 1.8.2?

**Etapa 2, experts:** com a tabela já em `Q8_0`, os experts em Q5 (`Q5_K_L`) cabem no rig a 256K sem swap, custam no
máximo 10% de velocidade (15% no decode desde 17/12) e mantêm ou melhoram a qualidade? A etapa 2 só roda se a etapa 1 passar em velocidade e
memória. Cada etapa tem o próprio veredito: uma falha do `Q5_K_L` não derruba a troca da tabela.

O ganho esperado da tabela é pequeno. Contra o modelo BF16 inteiro, a `Q8_0` corta a KLD em 5,6% num corpo Q4 e em 10% num corpo
Q5 (Vardaan97, GGUF no Splash). A queda de 36% do Delgon usa como referência os mesmos pesos Q4 com a tabela BF16: ela
isola o erro da tabela e não é o ganho total do modelo. A tabela do Swift é a do modelo base, byte por byte.
Achados e fontes: [nota de 09/12, atualizada em 16/12](../../research/flashnext-ngram-precision-20261209.md).
A campanha não mede KLD, e a bateria não tem amostra para ver um ganho desse tamanho. Ela verifica que a troca não custa
velocidade, memória nem qualidade no rig. Com isso, o ganho medido fora do rig decide a troca.

O ganho esperado dos experts em Q5 é maior. O ukisai mede −22% de KLD do `Q4_K_L` para o `Q5_K_L` no Swift (0,0740 →
0,0575 a 32K), e o Vardaan97 mede −31% a −34% no modelo base. O custo é memória: o corpo passa de 68,5 para 96,0 GB.
Contas e fontes: [nota de 14/12](../../research/swift-flashnext-larger-quants-20261214.md).

## Braços

Todos os braços são do Swift 1.5 (ukisai, `0142554`) e usam o Splash 1.8.2 com as flags do launcher (`--verify-rows auto --idle-release off --language-only
--no-webui --offline`), contexto 262144, PLE `auto`, effort `xhigh` e o sampling do fabricante (temperature 1.0, top_p
0.95, top_k 20, sem penalidades; `profiles.sh` da qwen4-vs-flashnext). Na etapa 1, só a
tabela muda. Na etapa 2, muda o corpo do modelo.

| braço | pack | tabela n-gram | shard 1 | onde |
|---|---|---|---:|---|
| `k2k` (controle) | ukisai Swift 1.5 `IQ4_XS`, `0142554` | `IQ4_NL`, 27.466 MiB | 44,8 GB | cache do HF, já no rig |
| `t8k` | o mesmo pack com a tabela trocada (pack `t8`) | `Q8_0`, 51.880 MiB | 70,4 GB | `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8`, montado pelo `build-pack.sh` |
| `t5k` (etapa 2) | ukisai Swift 1.5 `Q5_K_L`, `0142554`, 151,1 GB | `Q8_0`, 51.880 MiB | — | cache do HF, baixado pelo `build-pack.sh q5` |

A etapa 1 compara `t8k` com `k2k`. A etapa 2 compara `t5k` com `t8k` e reusa as tool calls e a bateria do `t8k` da
etapa 1. A velocidade do `t8k` roda de novo, intercalada com a do `t5k`, porque tempos de dias diferentes não se comparam.

**Por que um pack local.** O Splash 1.8.2 não lê uma tabela de um arquivo à parte: o PR do `--ple`
([incoai/splash#1069](https://github.com/incoai/splash/pull/1069)) segue aberto em 16/12. O sufixo `-ngram-Q8_0` da 1.8.0
só vale para um repo que guarda a tabela na pasta `ngram/`, e o do ukisai não guarda. No `IQ4_XS` do Swift, a tabela
divide o shard 1 com outros 271 tensores, então trocar um shard por link também não serve. O `build-pack.sh` baixa o
shard 2 do `Q5_K_L` do ukisai, na mesma revisão, que guarda só a tabela `Q8_0` (54,4 GB). A etapa 2 usa o mesmo arquivo. Depois, o `gguf_swap_table.py`
regrava o shard 1 do `IQ4_XS` com essa tabela. Os outros tensores do shard 1 e os shards 2 e 3 não mudam. O padrão é o
do `z4` da [swift-uncensored](../swift-uncensored-2026-11/plan.md): uma entrada `rig-local` no cache do HF, servida com
`--offline`.

**O que a 1.8.x muda para este teste** ([releases](https://github.com/incoai/splash/releases)):

- A 1.8.0 lê cada linha da tabela como os blocos de 4 KiB em que ela está, direto do SSD
  ([#1093](https://github.com/incoai/splash/pull/1093)). No M5 Max, com o Qwen4, a leitura fria por estágio cai de ~2,0
  para ~1,2 ms na `Q8_0` e de ~2,6 para ~1,6 ms na `IQ4_NL`. Os tempos da 1.7.7 e da 1.7.8 não servem de controle.
- O `--ple-file-cache auto` fica desligado para GGUF, nos dois braços.
- O draft do Flash-Next é o mesmo da 1.7.8.

## Regra de decisão

### Etapa 1: tabela

A tabela `Q8_0` passa se todas as condições valem:

| regra | condição | fonte |
|---|---|---|
| **Carga** | o Splash 1.8.2 sobe o `t8k` e responde no smoke; `streamed_table` do `/status` mostra a tabela com ~51.880 MiB | Task 1 |
| **Velocidade** | `T_turno` e cold TTFT do `t8k` ≤ 1,05 × os do `k2k`; decode ≥ 0,95 × | Task 2, `compare.py` |
| **Memória** | pico de memória wired do `t8k` ≤ o do `k2k` + 1,0 GB | Task 2, `compare.py` |
| **Gates** | `summarize_driver.py` passa nos dois braços: zero HTTP 4xx/5xx, needles, hit ≥ 0,90, swap Δ ≤ 0,5 GB; 3 boots por braço | Task 2, `compare.py` |
| **Tool calls** | sessões certas do `t8k` ≥ as do `k2k` − 1, de 20, sem turno só de thinking | Task 3, `compare_quality.py` |
| **Contexto longo** | longctx 16/16 a 131072 e a 262144 | Task 3 |
| **Qualidade** | `t8k` com no máximo 5 acertos a menos que o `k2k` em 264, e 3 por suíte | Task 3, `compare_quality.py` |

- **Tudo passa:** recomendar a troca do launcher para o pack `t8`. A troca fica com o usuário.
- **"Carga" falha:** a campanha termina. Registrar o erro do Splash e propor um comentário no
  #1069. Comentar fica com o usuário. Uma falha é improvável: terceiros já serviram o Flash-Next com a tabela `Q8_0`.
- **"Velocidade" ou "Memória" falha:** a tabela fica em `IQ4_NL`. Anotar a leitura do SSD por boot, porque uma linha
  `Q8_0` tem 170 bytes contra 90.
- **"Qualidade" falha numa suíte:** repetir a suíte uma vez nos dois braços antes do veredito.

### Etapa 2: experts em Q5

| regra | condição | fonte |
|---|---|---|
| **Entrada** | "Velocidade" e "Memória" da etapa 1 passam | `compare.md` |
| **Memória** | no smoke a 256K e em todos os boots: swap Δ ≤ 0,5 GB, needles certas, zero erro HTTP | Task 4, `compare.py --smoke`; Task 5 |
| **Velocidade** | a 128K e a 256K: `T_turno` e cold TTFT do `t5k` ≤ 1,10 × os do `t8k`; decode ≥ 0,85 × (era 0,90 até 17/12, ver abaixo) | Task 5, `compare.py --stage q5` |
| **Tool calls, Contexto longo, Qualidade** | as condições da etapa 1, com o `t8k` como base | Task 6, `compare_quality.py --stage q5` |

- **Tudo passa:** apresentar o `Q5_K_L` ao usuário como opção, com o custo de memória medido e o ganho de KLD das fontes.
  A bateria pode não separar esse ganho do ruído. Se ela não separar, dizer isso no veredito.
- **"Memória" falha no smoke:** a etapa 2 termina. O contexto não diminui para o pack caber.
- **Outra regra falha:** o `Q5_K_L` sai, e a recomendação da etapa 1 continua valendo.
- O limite de 10% vem da nota de 14/12 e é uma escolha, não uma medição.
- **Mudança de regra em 2026-12-17, depois do resultado.** O usuário aceitou uma perda de decode de até 15% (≥ 0,85 ×) na
  etapa 2. Ele já tinha visto as razões medidas: 0,899 a 128K e 0,911 a 256K. **Na regra original de 0,90, o `Q5_K_L`
  reprova.** Só o limite de decode mudou: `T_turno` e cold TTFT seguem em ≤ 1,10 ×. A fila `q5-speed` não rodou de novo.

## Restrições

- **Rig:** Mac Studio M4 Max 128 GB, `ssh vitor@mac-studio`. Worktree do rig: `~/LocalProjects/macstudio-local-llm-ngramq8`.
- **Runtime:** `~/.local/opt/qwen38/splash-v1.8.2/`, já instalado pela qwen4-vs-flashnext (Etapa P). Não instalar outra
  versão durante a campanha, mesmo se sair uma mais nova.
- **Memória:** na 1.8.2, o wired do `k2k` foi de 76,3 para 87,0 GB a 112K tokens, com o Docker no rig (Etapa P). Parar a
  VM do Docker antes das filas. O gate de swap vale nos dois braços.
- **Limite de wired na etapa 2:** o `Q5_K_L` pede ~100 GB no Splash e até ~111 GB de wired a 256K (estimado). O limite
  padrão do rig é 107,5 GB. Antes das filas `q5-*`, o usuário roda `sudo sysctl iogpu.wired_limit_mb=124518` no rig. As
  filas não começam sem esse valor, que vale para os dois braços. O valor volta ao padrão no reboot ou com `=0`.
- **Disco:** o `build-pack.sh` para se o volume tiver menos de 140 GB livres (54,4 GB do download + 70,4 GB do shard 1
  novo + margem). O `build-pack.sh q5` baixa mais 96,7 GB e pede 200 GB livres. As duas etapas ocupam ~222 GB. Em 15/12, o rig tinha ~859 GB livres.
- **Driver:** a porta 8585 fica fora do ar durante cada fila. As filas não começam com outro teste ou request ativo, e
  religam o driver (launcher, Splash 1.7.8) no fim, também em caso de erro.
- **Idioma e commits:** prosa em pt-BR; código e git em inglês. Commits `bench(flashnext-ngram-q8-2026-12): ...`.
- **Saídas:** `results/` rastreado, com os JSONL por questão da bateria. `logs/` ignorado.

## Arquivos

| arquivo | papel |
|---|---|
| `scripts/gguf_swap_table.py` | copia um shard GGUF com a tabela de outro arquivo; `--check` mostra o tipo e o tamanho da tabela |
| `scripts/build-pack.sh` | baixa a tabela `Q8_0` e monta o pack `t8` no cache do HF do rig; `q5` baixa o resto do `Q5_K_L` |
| `scripts/chain-ngram.sh` | filas `smoke` (um boot do `t8k` a 32K), `speed` (`c t t c c t` a 256K) e `quality`; `q5-smoke`, `q5-speed` (`b q q b b q` a 128K e 256K) e `q5-quality` |
| `scripts/compare.py` | tabela e veredito das filas `speed` e `q5-speed`; `--smoke` confere o `q5-smoke` |
| `scripts/quality.sh` | uma sonda de qualidade de um braço: `tools`, `longctx` ou `battery` |
| `scripts/compare_quality.py` | tabela e veredito das filas `quality` e `q5-quality`, questão a questão |
| `scripts/run-arm.sh` | `run-candidate.sh` na 1.8.2, com o sampling do fabricante e as pastas desta campanha |
| `tests/test_ngram.py` | troca da tabela em GGUFs sintéticos, filas em `--dry-run`, `build-pack.sh --print`, regras do `compare.py` e do `compare_quality.py` |
| `../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh` | braços `t8k` e `t5k`, packs `t8` e `t5` |

## Tasks

Tempo estimado da etapa 1: 30 min de montagem (depende da rede), 15 min de smoke, 1h30 de velocidade e cerca de 9 h de qualidade.
A bateria do `k2k` levou 3h31 na qwen4-vs-flashnext, e aqui ela roda duas vezes.
Tempo estimado da etapa 2: 20 min de smoke, 2h30 de velocidade e cerca de 5 h de qualidade, fora o download.
O driver fica fora do ar no smoke, na velocidade e na qualidade.

### Task 0: Preparar o rig

- [ ] **Step 1: Código no rig.** Depois do push desta branch, criar um worktree próprio no rig, como as campanhas do
  Qwen4. Nenhuma outra campanha usa esse worktree.

  ```bash
  ssh vitor@mac-studio 'cd ~/LocalProjects/macstudio-local-llm && git fetch origin && git worktree add ~/LocalProjects/macstudio-local-llm-ngramq8 bench/flashnext-ngram-q8-splash182'
  ```

  Conferir também `~/.local/opt/qwen38/splash-v1.8.2/bin/splash --version`.
- [ ] **Step 2: Dry-run no rig.** `bash scripts/chain-ngram.sh speed --dry-run` e `bash scripts/build-pack.sh --print`
  na pasta da campanha. Esperado: 6 boots na 1.8.2, `rig-local/...ngramQ8:IQ4_XS` só nos boots `t`.
- [ ] **Step 3: Montar o pack.** Roda com o driver no ar: o download e a escrita não usam a GPU.

  ```bash
  ssh vitor@mac-studio 'cd ~/LocalProjects/macstudio-local-llm-ngramq8/bench/flashnext-ngram-q8-2026-12 && mkdir -p logs && nohup bash scripts/build-pack.sh > logs/build.log 2>&1 < /dev/null &'
  ```

  Esperado em `logs/build.log`: `Q5_K_L-00002-of-00005.gguf: per_layer_token_embd.weight Q8_0 [160, 320001536] 51880 MiB`,
  depois o shard 1 novo com `Q8_0` e 70,42 GB, e `BUILD: done`. Gravar o disco livre antes e depois em
  `results/etapa0-pack.md`.

### Task 1: Smoke

- [ ] **Step 1:** `bash scripts/chain-ngram.sh smoke` no rig, com `nohup` como no Step 3.
- [ ] **Step 2:** Ler `logs/t8k-32768-t1.0-smoke-boot.log` e `results/t8k-32768-t1.0-smoke.jsonl`. Gravar em
  `results/etapa1-smoke.md`: tempo até `/health`, o `streamed_table` do `/status` (tabela e cache de linhas), o pico de RAM, as needles e o erro,
  se o Splash recusar o pack. Se recusar, aplicar a regra "Carga" e parar.

### Task 2: Velocidade e memória a 256K

- [ ] **Step 1:** `bash scripts/chain-ngram.sh speed` no rig, com `nohup`. A fila roda `compare.py` no fim e imprime
  `CHAIN-ngram-speed: done` e `user server up`.
- [ ] **Step 2:** Copiar `results/` para o MacBook. Escrever `results/etapa2-velocidade.md` com a tabela de
  `compare.md` e, de `status.json`, o cache de linhas da tabela, a leitura do SSD por boot e os gaps de decode.

### Task 3: Qualidade

Roda só se a Task 2 passar.

- [ ] **Step 1:** `bash scripts/chain-ngram.sh quality` no rig, com `nohup`. A ordem: tool calls do `t8k` e do `k2k` (20
  sessões cada), contexto longo do `t8k` (131072 e 262144), bateria do `k2k` e bateria do `t8k`. A bateria é a da Etapa C
  da qwen4-vs-flashnext: GPQA (50), LiveCodeBench (50) e HumanEval (164), teto de 131072 tokens.
- [ ] **Step 2:** Rodar o `regrade_humaneval.py` (engine-updates-2026-10) nos dois braços. Na Etapa C, a nota com os
  imports do prompt subiu o `k2k` de 144 para 155. Se a regra "Qualidade" mudar com essa nota, registrar as duas.
- [ ] **Step 3:** Copiar `results/` para o MacBook, commitar os JSONL por questão e gravar `results/etapa3-qualidade.md`
  com os vereditos "Tool calls", "Contexto longo" e "Qualidade". Citar ao lado o `k2k` da 1.7.8 (Etapa C), só como
  referência.

### Task 4: Etapa 2, pack e smoke

Roda só se a Task 2 passar. O download pode rodar durante a Task 3, com a rede livre, mas não durante a Task 2.

- [ ] **Step 1:** `bash scripts/build-pack.sh q5` no rig, com `nohup`. Esperado: 5 shards e `BUILD-q5: done`.
- [ ] **Step 2 (usuário):** `sudo sysctl iogpu.wired_limit_mb=124518` no rig.
- [ ] **Step 3:** `bash scripts/chain-ngram.sh q5-smoke`. Gravar em `results/etapa4-q5-smoke.md` a linha `SMOKE t5k`, o
  pico de wired, a memória livre mínima e o swap. Se falhar, pular para a Task 7.

### Task 5: Etapa 2, velocidade a 128K e 256K

- [ ] **Step 1:** `bash scripts/chain-ngram.sh q5-speed`. São 12 boots.
- [ ] **Step 2:** Escrever `results/etapa5-q5-velocidade.md` com a tabela de `compare-q5.md` e a memória dos dois braços.

### Task 6: Etapa 2, qualidade

Roda só se as Tasks 3 e 5 passarem: a base é a bateria do `t8k`.

- [ ] **Step 1:** `bash scripts/chain-ngram.sh q5-quality`: tool calls, contexto longo e bateria do `t5k`.
- [ ] **Step 2:** Rodar o `regrade_humaneval.py` no `t5k` e gravar `results/etapa6-q5-qualidade.md`.
- [ ] **Step 3 (usuário):** devolver o limite com `sudo sysctl iogpu.wired_limit_mb=0`.

### Task 7: Resumo e card

- [ ] **Step 1:** Escrever `results/summary.md` com o veredito de cada regra, por etapa.
- [ ] **Step 2:** Atualizar o [card do Flash-Next](../../docs/models/qwen3.8-flash-next.md) e o status deste plano. Se
  tudo passar, propor ao usuário a troca do launcher para o pack `t8` e para a 1.8.2.

## Fora do escopo

- **Tabela BF16 (102,4 GB).** O erro da `Q8_0` contra o BF16 é 0,5% por linha, e o shard 1 passaria de 120 GB.
- **Pack `Q4_K_L` inteiro.** Fica abaixo do `Q5_K_L` em KLD, e os experts dele são piores que os do `IQ4_XS` (nota de 14/12).
- **`UD-Q5_K_XL` do unsloth.** É do Flash-Next base, não do Swift. Mudaria o modelo e o quant ao mesmo tempo.
- **KLD no rig.** A medição isolada da tabela precisa de uma referência com a tabela BF16 e de um llama.cpp com `--ple`
  (b12233 ou mais novo). O Delgon e o Vardaan97 já mediram o modelo base, e a tabela do Swift é a mesma.
- **1.8.2 contra 1.7.8.** Os dois braços usam a 1.8.2. A campanha não mede o ganho da versão.
- **Troca do driver.** A campanha só recomenda.
