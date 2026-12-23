> Current status: see [campaign.yaml](campaign.yaml).

# NemoChonk-Nano com menos thinking no oMLX 0.8.8 — runbook da campanha (2026-12-23)

**Pergunta:** a Mistral-5-Nano-Concise v2 gasta menos thinking que o NemoChonk-Nano original no effort `high`, sem perder qualidade, tool calls nem velocidade de decode?

**Origem:** pedido do usuário de 23/12. A campanha espera a aprovação do usuário. Os scripts ainda não existem (Task 1). As sondas e o controle vêm da nemochonk-omlx-2026-12, que está na `main` desde 23/12.

## O que já se sabe

A [nemochonk-omlx-2026-12](../nemochonk-omlx-2026-12/results/summary.md) mediu o modelo original no rig, em 22 e 23/12:

| medida | `nch` (effort `high`) | `ncx` (effort `max`) | driver `t8k` |
|---|---:|---:|---:|
| Bateria | 236/264 | 235/264 | 236/264 |
| Tokens de thinking | 671.601 | 1.656.243 | 963.216 |
| Tempo de geração | 129 min | 311 min | 160 min |
| Tool calls | 20/20 | 20/20 | 20/20 |
| `T_turno` a 128K | sem medida | 7,41 s | 5,8 s |

- **O thinking menor não muda o `T_turno`.** A regra usa uma resposta fixa de 512 tokens. O ganho aparece no tempo da bateria e das tarefas no Claude Code.
- **Números do autor da [Concise v2](https://huggingface.co/detectivevoke/Mistral-5-Nano-Concise)**, effort `high`, sampling da Mistral, duas seeds: 69% menos tokens no HumanEval, 44% menos no GSM8K e 58% menos em tool calls. O HumanEval cai de 159,5 para 156 de 164. Ele não mediu GPQA, LiveCodeBench, contexto longo nem pt-BR.
- **A v1** corta menos e fica com 158 de 164 no HumanEval.
- **O ajuste mudou o tronco, não os experts.** O índice da Concise tem os mesmos tensores do original, menos os 112 `qscale_weight`. O oMLX 0.8.8 lê esse formato e descarta esses tensores.
- **O draft MTP pode perder aceitação.** O autor não diz se treinou a cabeça MTP junto com o tronco. Por isso a campanha mede o decode.

## Braços

Todos no oMLX 0.8.8, porta 8000, contexto 262144, effort `high`, Lightning MTP ligada, uma requisição por vez.

| braço | peso | revisão | papel |
|---|---|---|---|
| `nch` | `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` | `a4c320e9` | controle; bateria e tool calls já medidas, só o Claude Code roda |
| `cv2` | `detectivevoke/Mistral-5-Nano-Concise`, convertido no rig para oQ4e-mtp | `aa7707ba93ccb277053cc4f3e35b54b7eca3039a` | candidato |
| `cv1` | o mesmo repo, branch `v1`, a mesma conversão | `e243730ec4307c1c5a2035fd74043c63f9a8d1e5` | condicional: só se o `cv2` passar em "Tokens" e falhar em "Qualidade" |
| `cdk` | `CreeJee/Concise-NemoChonk-Nano-95B-A7B-Derisked-MLX-oQ4e-mtp`, pronto (58,47 GB) | `a865ed3ef61d400b6837f3bde211d1d5c842be7d` | opcional: só com decisão do usuário |

- **Por que converter.** Eu não achei um pack oMLX da Concise sem a remoção de recusas. A conversão com a receita do controle deixa o ajuste fino como a diferença principal.
- **Por que o 0.8.8 e não o 0.8.9.** O controle rodou no 0.8.8. O 0.8.9 traz o jundot/omlx#6834, que muda o decode do modelo com `min_p`.
- **Diferença que sobra.** O tronco do controle foi arredondado para FP8 antes da quantização (jundot/omlx#6837). O da Concise fica em BF16, porque o autor diz que o FP8 apaga parte do ajuste.
- **`cdk`.** Ele junta a Concise v2 com a remoção de recusas. Ele só interessa para um slot 3 em [official-drivers.md](../../docs/official-drivers.md), e precisa então da sonda de recusa da [qwen4-kvark-uncensored](../qwen4-kvark-uncensored-2026-12/plan.md).

**Sampling:** `temperature 1.0`, `top_p 1.0`, `top_k 0`, `min_p 0.005` e penalidades neutras, em toda requisição. É a recomendação da Mistral e do autor da Concise. Nenhuma sonda depende do `force_sampling`, que a campanha anterior não conseguiu conferir.

## Etapas

| etapa | conteúdo | medida | tempo estimado |
|---|---|---|---:|
| 0 | download da Concise v2 (63,2 GB) e conversão | tamanho, `model_type`, mapa de quantização igual ao do controle | download conforme a rede; conversão sem medida |
| a | smoke do `cv2` a 262144 | as regras de carga da campanha anterior | 5 min |
| b | velocidade a 32K e 128K, 2 repetições, 10 min de espera entre as faixas | decode, cold TTFT, aceitação do MTP, memória | 40 min |
| c | tool calls (20), contexto longo (8 a 128K e 8 a 256K), pt-BR (30) | acertos, turnos só de thinking, vazamentos | 45 min |
| d | GPQA (50), LiveCodeBench (50), HumanEval (164), as mesmas questões | thinking, acertos, tempo de geração | 1,5 a 2 h |
| e | Claude Code, tarefas `a` e `b`, 3 repetições, `cv2` e `nch` alternados | tarefa feita, tempo, tokens de saída | 30 min |

As etapas a a e somam 4 a 5 h com a porta 8585 fora do ar. O download e a conversão rodam antes. A conversão usa a memória do rig, então ela também roda com o driver parado.

## Regras de decisão (fixadas antes do run)

O `cv2` contra o `nch`, questão a questão onde há pares:

| regra | passa se |
|---|---|
| **Carga** | as mesmas verificações do smoke do `ncx` |
| **Memória** | wired no pico ≤ 110 GB, swap Δ ≤ 0,5 GB, zero recusas por memória |
| **Tokens** | thinking total ≤ 0,80 × o do `nch`, e o limite superior do IC 95% (bootstrap pareado) < 1,00 |
| **Qualidade** | no máximo 5 acertos a menos em 264, e no máximo 3 a menos em cada suíte |
| **Tool calls** | ≥ 19/20, e zero turnos só de thinking |
| **Contexto longo** | 16/16 |
| **Idioma** | no máximo 1 de 30 respostas com vazamento |
| **Decode** | decode quente ≥ 0,95 × o do `ncx` a 32K (96,1 tok/s) e a 128K (88,0 tok/s) |
| **Claude Code** | as 6 sessões do `cv2` terminam a tarefa; a razão do tempo mediano contra o `nch` fica registrada, sem limite |

- **Passa em todas:** o `cv2` vira a versão recomendada do NemoChonk no rig. Ele segue como segundo modelo, porque o `T_turno` não muda de forma relevante.
- **Passa em "Tokens" e falha em "Qualidade":** rodar o `cv1` nas etapas a, c e d.
- **Falha em "Tokens":** a campanha fecha e o `nch` continua como ajuste de uso.
- **Falha só em "Decode":** repetir a etapa b com MTP desligada, para separar o tronco do draft.

**Limites do teste.** Uma resposta por questão detecta só uma perda grande. Dois braços do modelo original, `ncx` e `nch`, já trocam 13 questões entre si. O decode do controle é de outro dia e do effort `max`.

**Fora do escopo:** o Splash (o suporte está no incoai/splash#1312, sem merge), o mlx-serve, o Terminal-Bench, a matriz de harnesses e a visão.

## Execução

- **Rig:** Mac Studio M4 Max 128 GB. A sessão anterior rodou no próprio rig, sem SSH.
- **Disco.** Em 23/12 há 366 GB livres. Os pesos de origem e o pack somam cerca de 122 GB, e o guard da fila exige 150 GB livres. Depois que o smoke passar, apagar só os pesos de origem que esta campanha baixou. Os 98 GB de caches SSD dos boots da campanha anterior foram apagados em 23/12. Os boots desta campanha criam caches novos em `bench/qwen3.8-prefix-cache/logs/omlx/`; apagar esses caches só com o OK do usuário.
- **Driver do usuário.** A fila para o servidor da porta 8585 e o religa no fim com `~/rig-drivers/serve-flashnext.sh`. Nunca apagar nem mover nada em `~/rig-drivers/`. O Docker Desktop fecha antes da fila e reabre depois.
- **Tempo da bateria.** Comparar a soma de `elapsed_s`, não o tempo da fila. A fila soma cerca de 40 min de intervalos.
- **Parar e esperar o usuário se:** a conversão falha ou gera um mapa de quantização diferente do controle; o `cv2` falha em "Carga"; disco < 150 GB, swap Δ > 2 GB, wired > 118 GB ou kernel panic; o driver não volta na porta 8585.

## Tasks

### Task 1: Scripts e testes

- [ ] **Step 1:** `scripts/download.sh`: baixar a Concise v2 na revisão fixa e conferir o tamanho dos arquivos visíveis.
- [ ] **Step 2:** `scripts/convert.py`: chamar `quantize_oq_streaming` do oMLX 0.8.8 com `oq_level=4`, `enhanced=True`, `preserve_mtp=True`, `group_size=64`, `dtype="bfloat16"` e 128 amostras de calibração. Gravar os argumentos, o tempo e o SHA-256 de cada shard em `results/etapa0-conversao.json`.
- [ ] **Step 3:** Comparar o `config.json` do resultado com o do controle: 58 módulos em `mxfp4` de 4 bits e 217 em 8 bits, 1697 tensores. Uma diferença para a campanha.
- [ ] **Step 4:** Registrar `cv2`, `cv1` e `cdk` em `omlx-arms.json`, `run-omlx.sh` e `run-candidate.sh`. Procurar também a forma curta da revisão, que causou a falha da primeira fila anterior.
- [ ] **Step 5:** Reusar `run-arm.sh`, `battery.sh`, `toolcall.sh`, `longctx-arm.sh`, `guard.sh` e `start.sh` da campanha anterior. A sonda de velocidade e a de contexto longo passam a enviar `top_p 1.0` e `top_k 0`.
- [ ] **Step 6:** `scripts/decide.py`: as regras acima, com o `ratio_ci` e o `load_battery` do `summarize.py` da qwen4-less-thinking. Testes para cada regra e para dados parciais.

### Task 2: Conversão e smoke

- [ ] **Step 1:** Pré-voo: disco, swap, outra fila, porta 8585, Docker. Gravar `results/etapa0-preflight.md`.
- [ ] **Step 2:** Download, conversão e smoke. Gravar `results/etapa1-smoke.md`.

### Task 3: Fila

- [ ] **Step 1:** Etapas b a e. Commitar os resultados depois de cada etapa.
- [ ] **Step 2:** Rodar `regrade_humaneval.py` da engine-updates-2026-10 e gravar as duas notas do HumanEval.
- [ ] **Step 3:** Ler 10 respostas em pt-BR e 10 trechos de thinking do `cv2`.
- [ ] **Step 4:** Se a regra mandar, rodar o `cv1`.

### Task 4: Resumo

- [ ] **Step 1:** `results/summary.md`: cada regra, a tabela `cv2` contra `nch` e contra o `t8k`, e os limites.
- [ ] **Step 2:** Atualizar o card [nemochonk-nano-95b-a7b.md](../../docs/models/nemochonk-nano-95b-a7b.md).
- [ ] **Step 3:** Fechar o `campaign.yaml`, rodar `runtime.py --write` e `build.py`, e commitar.
