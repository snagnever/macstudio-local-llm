> Current status: see [campaign.yaml](campaign.yaml).

# Teste rápido do Splash 1.9.2 com o driver Flash-Next — runbook (2026-12-26)

**Pergunta:** o Splash 1.9.2 mantém o tempo de turno, o decode, a memória e as duas sessões que o driver Flash-Next Swift 1.5 tem no Splash 1.8.2?

**Origem:** pedido do usuário de 26/12. A campanha substitui a ideia `flashnext-splash19` do backlog.

## O que já se sabe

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

## Braços

| braço | Splash | papel |
|---|---|---|
| Splash atual (`s182`) | 1.8.2 | o driver de hoje, controle do mesmo dia |
| Splash novo (`s192`) | 1.9.2 | candidato; só a versão muda |

Os dois servem `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS` (Swift 1.5 em `0142554`, tabela n-gram `Q8_0`) com as flags do braço `t8k`: `--verify-rows auto --idle-release off --language-only --no-webui --offline`, contexto 262144, effort `xhigh`, temperature 1.0, top_p 0.95 e top_k 20.

**Fora do escopo:** bateria de qualidade, 32K, 512K, visão, LoRA e outros modelos. O Qwen4 fica na [qwen4-q8-speed-2026-12](../qwen4-q8-speed-2026-12/plan.md).

## Etapas

| etapa | conteúdo | tempo estimado |
|---|---|---:|
| 0 | instalar a 1.9.2 ao lado da 1.8.2, scripts, testes e `--print` | nenhum modelo sai do ar |
| 1 | smoke do `s192` a 32K, com o tempo do primeiro start | 5 min |
| 2 | 128K, 3 boots por braço, na ordem `a b b a a b` (`a` = `s182`, `b` = `s192`) | 40 min |
| 3 | 256K, 1 boot por braço | 20 min |
| 4 | duas sessões a 128K: `s182`; `s192` com `--decode-gap 500`; `s192` com `--decode-gap 5000` | 25 min |
| 5 | 20 sessões de tool call no `s192` | sem estimativa |

- **Sonda das etapas 1 a 3:** `cache_probe` com `cold`, `identical`, `append` e `tool_turn`. O primeiro boot de cada braço roda também `middle_mutation`.
- **Intervalos:** 2 min entre boots e um `idle-gate.sh` de 10 min antes da etapa 2.
- **Etapa 4:** a segunda sessão manda um turno quente enquanto a primeira gera tokens. Registrar o TTFT da segunda e o maior intervalo sem token da primeira.
- **Registro:** cada linha de resultado tem `wall_start`, `wall_end`, `prompt_tokens` e `completion_tokens`.

As etapas 1 a 4 ocupam o rig por cerca de 1h45. A estimativa usa os tempos do `t8k`.

## Regras de decisão (fixadas antes do run)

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

## Execução

- **Rig:** Mac Studio M4 Max 128 GB, macOS 26.6.2.
- **Antes da fila:** travar e descarregar o modelo no [painel do rig](http://mac-studio:4002/ui/). Conferir que nenhuma outra campanha usa o rig.
- **Instalação:** `SPLASH_TAG=1.9.2 bash bench/flashnext-next-steps-2026-10/scripts/install-runtime.sh splash`. O script grava em `~/.local/opt/qwen38/splash-v1.9.2/` e confere o SHA-256 (`1fd96f5e…b419c`, 127,4 MB). A 1.8.2 não muda.
- **Nunca alterar `~/rig-drivers/`.**
- **Parar e esperar o usuário se:** o smoke falhar, o swap crescer mais de 2 GB, o wired passar de 118 GB ou o driver não voltar.

## Tasks

- [ ] **1. Scripts.** Aceitar `QF_SPLASH_TAG=1.9.2` no `run-candidate.sh` para o `t8k`. Criar `scripts/run-arm.sh`, `scripts/chain.sh` e `scripts/decide.py`, com testes para cada regra e para dados parciais.
- [ ] **2. Leitores do `/status`.** Conferir que o amostrador e os resumos aceitam a v9 e somam `cache_n` a `prompt_n`.
- [ ] **3. Pré-voo.** Instalar a 1.9.2. Com `--print`, conferir que os comandos dos braços só diferem no binário. Gravar `results/etapa0-preflight.md`.
- [ ] **4. Fila.** Etapas 1 a 5.
- [ ] **5. Resumo.** Escrever `results/summary.md`, fechar o `campaign.yaml` e rodar `build.py`. Atualizar a ideia `muse-glimmer-15-splash19`, que espera a 1.9.2 no rig.
