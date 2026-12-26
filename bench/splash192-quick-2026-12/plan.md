> Current status: see [campaign.yaml](campaign.yaml).

# Teste rápido do Splash 1.9.2 com o driver Flash-Next — runbook (2026-12-26)

**Perguntas:**

- **Parte A.** O Splash 1.9.2 mantém o tempo de turno, o decode, a memória e as duas sessões que o driver Flash-Next Swift 1.5 tem no Splash 1.8.2?
- **Parte B.** Qual é a velocidade do slot 0/o do Qwen4 a 32K, 128K e 256K, e o Splash 1.9.2 reduz o cold TTFT dele sem perder decode?
- **Parte C.** Qual é a velocidade dos slots oficiais que ainda não têm medida?

**Origem:** pedido do usuário de 26/12. A campanha substitui a ideia `flashnext-splash19` do backlog.

**Escopo ampliado em 26/12, com o sim do usuário, antes de qualquer run.** As partes B e C vêm da campanha [qwen4-q8-speed-2026-12](../qwen4-q8-speed-2026-12/plan.md) e da ideia `official-slots-speed`. As três usam a mesma sonda, e juntas pedem uma só instalação e uma só adaptação ao `/status` v9. As regras de decisão das partes A e B não mudaram. O id guarda o nome antigo.

## Parte A: driver Flash-Next Swift 1.5

### O que já se sabe

Referência do driver no Splash 1.8.2, effort `xhigh` ([flashnext-ngram-q8-2026-12](../flashnext-ngram-q8-2026-12/results/summary.md)):

| contexto | `T_turno` | cold TTFT | decode quente | pico de wired |
|---|---:|---:|---:|---:|
| 128K | 5,8 s | 158 s | 119 tok/s | — |
| 256K | 5,9 s | 332 s | 118,5 tok/s | 81,3 GB |

`T_turno` é a mediana do TTFT do `tool_turn` mais 512 tokens divididos pela mediana do decode quente.

A 1.9.2 saiu em 25/12 ([release](https://github.com/incoai/splash/releases/tag/1.9.2), [notas](https://github.com/incoai/splash/blob/1.9.2/docs/release-notes/1.9.2.md)). O que muda para o rig, segundo o fabricante:

- **Ganhos grandes só no M5.** Os números de prefill e de decode da release são de M5 Max e M5 Pro. O `--activations auto` usa INT8 no M5 ou mais novo. Não há número de M4 Max.
- **Regressão de decode corrigida no M3 e no M4** com `Q6_K`, `Q3_K` e `NVFP4`. O pack do driver é `IQ4_XS`, que não está na lista.
- **Reuso de cache melhor** quando a mesma resposta vira tokens diferentes no turno seguinte.
- **O cache persistente começa frio uma vez.** O primeiro start pode levar até 2 min.
- **A saída pode mudar** até com temperatura 0. A 1.9.0 também mudou as frequências RoPE.
- **`--decode-gap` de 500 ms** é o padrão desde a 1.9.0. Um relato mede o TTFT da segunda sessão subir de 0,11 s para 5,2 a 6,3 s ([#1380](https://github.com/incoai/splash/issues/1380), [#1387](https://github.com/incoai/splash/issues/1387)).
- **`/status` v9** remove `metrics.current_prefill_batch` e `metrics.current_decode_batch`. **`timings.prompt_n`** deixa de contar os tokens em cache; o total é `prompt_n + cache_n`.

### Braços

| braço | Splash | papel |
|---|---|---|
| Splash atual (`s182`) | 1.8.2 | o driver de hoje, controle do mesmo dia |
| Splash novo (`s192`) | 1.9.2 | candidato; só a versão muda |

Os dois servem `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS` (Swift 1.5 em `0142554`, tabela n-gram `Q8_0`) com as flags do braço `t8k`: `--verify-rows auto --idle-release off --language-only --no-webui --offline`, contexto 262144, effort `xhigh`, temperature 1.0, top_p 0.95 e top_k 20.

**Fora da parte A:** bateria de qualidade, 32K, 512K, visão, LoRA e outros modelos. O Qwen4 fica na parte B.

### Etapas

| etapa | conteúdo | tempo estimado |
|---|---|---:|
| 0 | instalar a 1.9.2 ao lado da 1.8.2, scripts, testes e `--print` | nenhum modelo sai do ar |
| 1 | smoke do `s192` a 32K, com o tempo do primeiro start | 5 min |
| 2 | 128K, 3 boots por braço, na ordem `a b b a a b` (`a` = `s182`, `b` = `s192`) | 40 min |
| 3 | 256K, 1 boot por braço | 20 min |
| 4 | duas sessões a 128K: `s182`; `s192` com `--decode-gap 500`; `s192` com `--decode-gap 5000` | 25 min |
| 5 | 20 sessões de tool call no `s192` | sem estimativa |

- **Sonda das etapas 1 a 3:** `cache_probe` com `cold`, `identical`, `append` e `tool_turn`. O primeiro boot de cada braço roda também `middle_mutation`.
- **Intervalos:** 2 min entre boots e um `rig_state.py idle` de 10 min antes da etapa 2.
- **Etapa 4:** a segunda sessão manda um turno quente enquanto a primeira gera tokens. Registrar o TTFT da segunda e o maior intervalo sem token da primeira.
- **Registro:** cada linha de resultado tem `wall_start`, `wall_end`, `prompt_tokens` e `completion_tokens`.

As etapas 1 a 4 ocupam o rig por cerca de 1h45. A estimativa usa os tempos do `t8k`.

### Regras de decisão (fixadas antes do run)

| regra | passa se |
|---|---|
| **Validade** | zero erro HTTP, needles certas, acerto do cache ≥ 0,90 nos cenários quentes, nos dois braços |
| **Memória** | pico de wired do `s192` ≤ o do `s182` + 1,0 GB; swap Δ ≤ 0,5 GB |
| **Turno a 128K** | `T_turno` ≤ 1,05 × |
| **Decode a 128K** | decode quente ≥ 0,95 × |
| **Prefill a 128K** | cold TTFT ≤ 1,05 × |
| **Duas sessões** | com o melhor `--decode-gap`, TTFT da segunda sessão ≤ 1,10 × o do `s182` |
| **Tool calls** | ≥ 19 de 20 sessões certas, sem turno só de thinking (o driver fez 20 de 20) |

- **Tudo passa:** propor ao usuário uma checagem de qualidade na 1.9.2 antes da troca do driver. A bateria vem da [benchmark-standard-2026-12](../benchmark-standard-2026-12/plan.md), porque a de 264 questões está saturada.
- **"Duas sessões" passa só com 5000 ms:** a proposta de troca inclui a flag.
- **Outra regra falha:** o driver fica na 1.8.2. Registrar a causa e o número.
- **256K é só conferência.** Um boot por braço mostra uma falha de memória ou uma perda acima de 15%. Ele não decide diferenças menores.

**Limite do teste.** Três boots detectam diferenças perto de 5%. Se os boots de um braço variarem mais que 5% entre si, a regra fica inconclusiva.

## Parte B: slot 0/o do Qwen4

Roda depois da parte A, com qualquer resultado dela. As duas partes têm decisões separadas.

### O que já se sabe

| modelo e pack | effort | Splash | `T_turno` 32K | `T_turno` 128K | `T_turno` 256K | decode quente a 128K | cold TTFT a 128K |
|---|---|---|---:|---:|---:|---:|---:|
| Qwen4 base `UD-Q8_K_XL` | `high` | 1.7.8 | 3,8 s | 3,9 s | sem medida | 163 tok/s | 79 s |

- **O que falta no Q8:** a faixa de 256K, o pico de wired e qualquer medida no Splash 1.8.2, que é a versão do slot oficial.
- **Risco no decode.** O relato [#1371](https://github.com/incoai/splash/issues/1371) mede, em um M4 Pro, prefill 5 a 9% mais rápido de 2K a 32K na 1.9.0 e aceitação menor do draft DFlash2. Outro usuário mede decode 3,6% mais rápido com o `UD-Q5_K_XL`. Nenhum dos dois usa o Q8 nem um M4 Max.
- **Splash 1.9.2.** O fabricante mede prefill 43% mais rápido no Qwen4 a 128K, mas num M5 Max e com o INT8 que só o M5 usa.

### Braços

| braço | Splash | papel |
|---|---|---|
| Qwen4 Q8 no Splash atual (`q8a`) | 1.8.2 | o slot 0/o, como `~/rig-drivers/serve-qwen4-35b.sh original` o serve |
| Qwen4 Q8 no Splash novo (`q8b`) | 1.9.2 | candidato; só a versão do Splash muda |

Os dois usam `unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL` em `3260a77`, o draft `RadixArk/Qwen4-35B-A3B-Dflash2` em `cb9d9b2`, effort `high`, `--verify-rows auto`, contexto 262144, uma requisição por vez e o sampling da Qwen (temperature 1.0, top_p 0.95, top_k 20, min_p 0, penalidades neutras).

**Fora da parte B:** Q6 e Q4 (já medidos), requisições simultâneas, `--persistent-cache`, `--state-format`, qualidade e Terminal-Bench.

### Etapas

| etapa | conteúdo | tempo estimado |
|---|---|---:|
| 6 | smoke do `q8b` a 32K | 5 min |
| 7 | 32K, 128K e 256K, 3 boots por braço e por faixa, na ordem `a b b a a b` | 90 min, mais três esperas de 10 min |

A sonda, os intervalos e o registro são os da parte A. Registrar também a aceitação do draft e a temperatura da GPU.

### Regras de decisão (fixadas antes do run)

As razões comparam a mediana dos 3 boots do `q8b` com a do `q8a`, em cada faixa.

| regra | passa se |
|---|---|
| **Validade** | zero erros HTTP, needles corretas e acerto do cache ≥ 0,90 nos cenários quentes, nos dois braços |
| **Memória** | pico de wired ≤ 110 GB e swap Δ ≤ 0,5 GB, nos dois braços |
| **Turno** | `T_turno` ≤ 1,05 × nas três faixas |
| **Decode** | decode quente ≥ 0,95 × nas três faixas |
| **Prefill** | cold TTFT ≤ 0,95 × a 128K e a 256K |

- **A velocidade do slot não tem limite.** Os números do `q8a` viram a referência do slot 0/o.
- **O `q8b` passa em todas:** propor ao usuário uma campanha de qualidade da 1.9.2, com os benchmarks da [benchmark-standard-2026-12](../benchmark-standard-2026-12/plan.md), antes de trocar a versão do slot.
- **O `q8b` falha em "Turno" ou "Decode":** o slot continua na 1.8.2. Registrar a aceitação do draft para explicar a causa.
- **O `q8b` falha só em "Prefill":** o slot continua na 1.8.2, porque não há ganho que pague a troca.

O limite do teste é o da parte A.

## Parte C: slots sem medida de velocidade

**Etapa 8.** Medir cold TTFT, prefill e decode quente nas faixas que faltam em [docs/official-drivers.md](../../docs/official-drivers.md), com 3 boots por faixa e a sonda da parte A.

| slot | pesos | faixas que faltam |
|---|---|---|
| Qwen4 1/c | Kvark Sparkle 2.1 `Q8_0` | 32K, 128K, 256K |
| Qwen4 3/uc | Heretic v3 `UD-Q8_K_XL` com a LoRA do Kvark | 32K, 128K, 256K |
| Flash-Next 1/c | Swift 1.5 `IQ4_XS`, tabela n-gram `Q8_0` | 32K (a parte A mede 128K e 256K) |
| Flash-Next 3/uc | os pesos do 1/c com a LoRA Heretic v2 | 32K, 128K |

- **Versão do Splash:** a 1.9.2 para o modelo que passa em todas as regras da sua parte. Senão, a 1.8.2.
- **Risco aceito:** se a 1.9.2 falhar depois na checagem de qualidade, as medidas da etapa 8 desse modelo não valem para o slot e precisam de outro run na 1.8.2.
- **Sem limite de velocidade.** Os números entram nas tabelas dos slots. "Validade" e swap Δ ≤ 0,5 GB continuam a valer.
- **Fora da parte C:** o rollback (Swift 1.5 MLX no mlx-serve 26.10.3) já tem medida a 32K, 128K e 256K. Os slots Flash-Next 0/o, Flash-Next 2/u e Qwen4 2/u estão vazios.
- **Tempo:** cerca de 2 h para os 18 boots do Qwen4, pela estimativa da etapa 7. O Flash-Next a 128K leva cerca de 20 min. O Flash-Next a 32K não tem estimativa.

## Execução

- **Rig:** Mac Studio M4 Max 128 GB, macOS 26.6.2.
- **Antes da fila:** travar e descarregar o modelo no [painel do rig](http://mac-studio:4002/ui/). Conferir que nenhuma outra campanha usa o rig.
- **Instalação:** com `bash tools/bench/install_engine.sh splash 1.9.2`. Ele grava em `~/.local/opt/qwen38/splash-v1.9.2/` e confere o SHA-256 (`1fd96f5e…b419c`, 127,4 MB). A 1.8.2 não muda.
- **Nunca alterar `~/rig-drivers/`.**
- **Antes da etapa 6:** pedir ao usuário o sim para o tempo de rig das partes B e C. A porta 8585 fica sem o driver Flash-Next.
- **Parar e esperar o usuário se:** o smoke falhar, o swap crescer mais de 2 GB, o wired passar de 118 GB ou o driver não voltar.

## Tasks

- [x] **1a. Scripts compartilhados.** Estão em [tools/bench/](../../tools/bench/README.md), com testes: servidor com amostras de memória e de `/status` (`with_server.py`), fila (`run_queue.py`), espera e guarda (`rig_state.py`), sondas (`probe/`) e instalação (`install_engine.sh`). Nenhum rodou ainda com um modelo real: o smoke da etapa 1 é o primeiro uso.
- [ ] **1b. Scripts da campanha.** Criar `scripts/run-arm.sh` (braços das três partes), as filas `scripts/queue-*.txt`, a sonda das duas sessões da etapa 4 e `scripts/decide.py`, com testes para cada regra e para dados parciais. O `run-candidate.sh` não recebe braços novos.
- [ ] **2. Leitores do `/status`.** O amostrador grava a página sem mudar nada, e a sonda lê `usage`, não `timings`. No smoke da 1.9.2, conferir que `prompt_tokens` do `identical` fica perto do contexto e que `cached_tokens` não é zero. Se o `decide.py` ler `timings`, somar `cache_n` a `prompt_n`.
- [ ] **3. Pré-voo.** Instalar a 1.9.2. Com `--print`, conferir que os comandos dos braços só diferem no binário. Gravar `results/etapa0-preflight.md`.
- [ ] **4. Fila da parte A.** Etapas 1 a 5, com commit dos resultados.
- [ ] **5. Fila da parte B.** Etapas 6 e 7, depois do sim do usuário.
- [ ] **6. Fila da parte C.** Etapa 8.
- [ ] **7. Resumo.** Escrever `results/summary.md`, com um veredito por parte. Atualizar `tools/reports/stacks.yaml`, `docs/official-drivers.md` (com `drivers.py`) e o card do Qwen4. Fechar o `campaign.yaml` e rodar `build.py`. Atualizar a ideia `muse-glimmer-15-splash19`, que espera a 1.9.2 no rig.
