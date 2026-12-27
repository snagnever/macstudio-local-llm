> Current status: see [campaign.yaml](campaign.yaml).

# Teste rápido do Splash 1.9.2 com o driver Flash-Next — runbook (2026-12-26)

**Perguntas:**

- **Parte A.** O Splash 1.9.2 mantém o tempo de turno, o decode, a memória e as duas sessões que o driver Flash-Next Swift 1.5 tem no Splash 1.8.2?
- **Parte C.** Qual é a velocidade dos slots oficiais que ainda não têm medida?

**Origem:** pedido do usuário de 26/12. A campanha substitui a ideia `flashnext-splash19` do backlog.

**Escopo de 26/12, antes de qualquer run.** O usuário aprovou as partes A e C e tirou a parte B. A parte C vem da ideia `official-slots-speed`. As regras de decisão da parte A não mudaram. O id guarda o nome antigo.

**Versão conferida em 26/12, antes do início:** a 1.9.2 é a última do Splash, sem pré-release depois dela. O relato [#1531](https://github.com/incoai/splash/issues/1531) (calibração do Neural Engine) não vale aqui: essa divisão só existe para modelos densos, e os quatro slots são MoE.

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

**Fora da parte A:** bateria de qualidade, 32K, 512K, visão, LoRA e outros modelos.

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
- **Tabela de custos do decode:** o Splash a mede no primeiro start de cada versão e a reusa depois. O smoke roda com a GPU fria, para a tabela da 1.9.2 não nascer errada.
- **Etapa 4:** a segunda sessão manda um turno quente enquanto a primeira gera tokens. Registrar o TTFT da segunda e o maior intervalo sem token da primeira. São 8 rodadas por braço (`two_sessions.py`); valem as rodadas em que a primeira ainda gera quando a segunda responde, e o braço precisa de 5.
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
- **Outra regra falha ou fica inconclusiva:** o driver fica na 1.8.2. Registrar a causa e o número.
- **Visão:** as medidas não usam visão, e os launchers a carregam por padrão desde 26/12. A proposta de troca inclui um teste com imagem na 1.9.2.
- **256K é só conferência.** Um boot por braço mostra uma falha de memória ou uma perda acima de 15%. Ele não decide diferenças menores.

**Limite do teste.** Três boots detectam diferenças perto de 5%. Se os boots de um braço variarem mais que 5% entre si, a regra fica inconclusiva.

## Parte B: fora

O usuário tirou a parte B em 26/12, antes de qualquer run. Ela comparava o slot 0/o do Qwen4 no Splash 1.8.2 e no 1.9.2. A ideia está no
[backlog](../backlog.yaml), como `qwen4-original-splash19`. As etapas 6 e 7 eram dela e não existem mais.

**Consequência:** o slot 0/o do Qwen4 continua só com as medidas do Splash 1.7.8, a 32K e 128K. Nenhuma regra decide a 1.9.2 para o Qwen4.

## Parte C: slots sem medida de velocidade

**Etapa 8.** Medir cold TTFT, prefill e decode quente nas faixas que faltam em [docs/official-drivers.md](../../docs/official-drivers.md), com 3 boots por faixa e a sonda da parte A.

| slot | pesos | faixas que faltam |
|---|---|---|
| Qwen4 1/c | Kvark Sparkle 2.1 `Q8_0` | 32K, 128K, 256K |
| Qwen4 3/uc | Heretic v3 `UD-Q8_K_XL` com a LoRA do Kvark | 32K, 128K, 256K |
| Flash-Next 1/c | Swift 1.5 `IQ4_XS`, tabela n-gram `Q8_0` | 32K (a parte A mede 128K e 256K) |
| Flash-Next 3/uc | os pesos do 1/c com a LoRA Heretic v2 | 32K, 128K |

- **Versão do Splash:** no Flash-Next, a 1.9.2 se ela passa em todas as regras da parte A; senão, a 1.8.2 (`decide.py part-a` grava a escolha). No Qwen4, a 1.8.2, porque a parte B saiu.
- **Risco aceito:** se a 1.9.2 falhar depois na checagem de qualidade, as medidas da etapa 8 do Flash-Next não valem para o slot e precisam de outro run na 1.8.2.
- **Sem limite de velocidade.** Os números entram nas tabelas dos slots. "Validade" e swap Δ ≤ 0,5 GB continuam a valer.
- **Fora da parte C:** o rollback (Swift 1.5 MLX no mlx-serve 26.10.3) já tem medida a 32K, 128K e 256K. Os slots Flash-Next 0/o, Flash-Next 2/u e Qwen4 2/u estão vazios.
- **Tempo:** cerca de 2 h para os 18 boots do Qwen4. O Flash-Next a 128K leva cerca de 20 min. O Flash-Next a 32K não tem estimativa.

## Etapa 9: troca do runtime dos drivers para a 1.9.2

**Decisão do usuário em 27/12, depois das partes A e C:** atualizar o runtime dos drivers principais. A troca vale para os cinco slots que rodam no Splash (Flash-Next 1/c e 3/uc; Qwen4 0/o, 1/c e 3/uc). O NemoChonk roda no oMLX e não muda. A checagem de qualidade fica no [backlog](../backlog.yaml) (`splash192-quality`) e não bloqueia a troca.

O Qwen4 nunca rodou na 1.9.2, e nenhuma medida da 1.9.2 usou imagens. Por isso, este teste curto vem antes da instalação. As regras são de antes do run (`decide.py switch`):

| driver | passa se |
|---|---|
| **Flash-Next** | nos slots 1/c e 3/uc, zero erro e ≥ 9 de 10 pedidos com imagem certos |
| **Qwen4** | o mesmo nos slots 0/o, 1/c e 3/uc; e no slot 1/c, 3 boots a 128K contra os da parte C (1.8.2): `T_turno` ≤ 1,10 ×, decode quente ≥ 0,90 ×, cold TTFT ≤ 1,10 ×, "Validade" e "Memória" da parte A, e ≥ 19 de 20 sessões de tool call |

- **Limite de 10%:** o decode do Qwen4 varia até 13% entre boots na parte C. Três boots não testam um limite de 5%.
- **Os boots das duas versões não são intercalados:** os da 1.8.2 são da madrugada do mesmo dia.
- **Imagens:** as 8 da campanha [qwen4-vs-flashnext-2026-12](../qwen4-vs-flashnext-2026-12/plan.md), mais uma tool call e um pedido no formato da Anthropic. Elas são fáceis: mostram que as imagens funcionam, não a qualidade da leitura.
- **Qwen4 3/uc:** um boot a 128K, só conferência.
- **Se um driver falha:** ele fica na 1.8.2, e o outro troca.
- **Se passa:** mudar a versão nos launchers de `tools/scripts/rig-drivers/`, rodar `install.sh --replace-scripts` e carregar o `flashnext-concise` no painel. Os pesos não mudam. A 1.8.2 continua instalada para o rollback.

## Execução

- **Rig:** Mac Studio M4 Max 128 GB, macOS 26.6.2.
- **Antes da fila:** travar e descarregar o modelo no [painel do rig](http://mac-studio:4002/ui/). Conferir que nenhuma outra campanha usa o rig.
- **Instalação:** com `bash tools/bench/install_engine.sh splash 1.9.2`. Ele grava em `~/.local/opt/qwen38/splash-v1.9.2/` e confere o SHA-256 (`1fd96f5e…b419c`, 127,4 MB). A 1.8.2 não muda.
- **Nunca alterar `~/rig-drivers/` nas partes A e C.** A etapa 9 troca só os launchers, com o `install.sh`.
- **Porta 8591, em `127.0.0.1`.** O router do rig manda os pedidos dos aplicativos para a 8585. Na porta própria, nenhum pedido do Hermes ou de outro cliente entra na medida.
- **Só texto** (`--text-only` dos launchers), para comparar com as medidas antigas.
- **Autorização:** o usuário aprovou em 26/12 as partes A e C sem pausa entre elas, a instalação da 1.9.2, o descarregamento do driver e a parada do serviço de embedding. O rig fica sem os dois durante a campanha.
- **Quem executa:** uma sessão do app do Claude no `macstudio`, no worktree `~/LocalProjects/macstudio-local-llm-splash192`. Ela grava commits locais e não faz push.
- **Repetição:** uma linha que falha por causa externa roda de novo uma vez. Uma regra que falha não dá outro run.
- **No fim, com qualquer resultado:** ligar o embedding, destravar o painel e carregar o `flashnext-concise` nele.
- **Parar e esperar o usuário se:** o smoke falhar, a mesma linha falhar duas vezes, o swap crescer mais de 2 GB, o wired passar de 118 GB ou o driver não voltar.

## Tasks

- [x] **1a. Scripts compartilhados.** Estão em [tools/bench/](../../tools/bench/README.md), com testes: servidor com amostras de memória e de `/status` (`with_server.py`), fila (`run_queue.py`), espera e guarda (`rig_state.py`), sondas (`probe/`) e instalação (`install_engine.sh`). O smoke da etapa 1 foi o primeiro uso com um modelo real.
- [x] **1b. Scripts da campanha.** `scripts/run-arm.sh` (o comando vem do launcher oficial de cada slot), `scripts/two_sessions.py`, `scripts/decide.py` e as filas `scripts/queue-*.txt`, com testes em `tests/`.
- [x] **2. Pré-voo.** Instalar a 1.9.2. Com `run-arm.sh ... --print`, conferir que os comandos dos dois braços só diferem no binário. Gravar `results/etapa0-preflight.md`.
- [x] **3. Smoke.** `queue-smoke.txt` e `decide.py smoke`. Ele confere também o sentido de `prompt_tokens` e `cached_tokens` na 1.9.2.
- [x] **4. Fila da parte A.** `queue-a.txt`, etapas 2 a 5, e `decide.py part-a`, com commit dos resultados.
- [x] **5. Filas da parte C.** Etapa 8: `queue-c-flashnext.txt`, depois `queue-c-qwen4.txt`, e `decide.py part-c`.
- [x] **6. Resumo.** Escrever `results/summary.md`, com um veredito por parte e a stack completa. Atualizar `tools/reports/stacks.yaml` e `docs/official-drivers.md` (com `drivers.py`). Fechar o `campaign.yaml` e rodar `build.py`. Atualizar a ideia `muse-glimmer-15-splash19`, que espera a 1.9.2 no rig.
- [ ] **7. Troca do runtime (etapa 9).** `queue-switch.txt`, `decide.py switch`, launchers, instalação e driver de volta no painel.
