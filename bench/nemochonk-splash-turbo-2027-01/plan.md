> Current status: see [campaign.yaml](campaign.yaml).

# NemoChonk-Nano no Splash 1.9.3: o Neural Engine e três mudanças menores, em dois packs — runbook (2027-01-01)

**Question:** no M4 Max de 40 núcleos, quais de quatro mudanças deixam o NemoChonk-Nano base (effort `high`) mais rápido no Splash 1.9.3, e quanto rende a combinação das que passam, nos packs GSQ-RCO IQ3_XXS e oQ4e?

**Origin:** pedido do usuário de 01/01: "Vamos fazer um campanha com 1, 3 e 4 e 5?", sobre a lista de possibilidades da conversa. Ela continua a [nemochonk-splash-kernels-2027-01](../nemochonk-splash-kernels-2027-01/plan.md).

## Arms

Um braço é `<pack>-<build>`, com `-st16` no fim quando o estado fica em BF16. Todos os builds vêm de `0f6074d4`, a tag 1.9.3.

| Build (código) | O que muda no código | Medida do autor | Packs |
|---|---|---|---|
| Splash 1.9.3 sem mudança (`base`) | nada. Compilado na campanha anterior | | oQ4e |
| experts ao lado da atenção (`paired`) | a GPU calcula as duas partes ao mesmo tempo. Compilado na campanha anterior. Todos os builds abaixo têm esta mudança | 1,051x na escrita com o GSQ-RCO, [medido no rig](../nemochonk-splash-kernels-2027-01/results/summary.md) | os dois |
| PR 1706 (`p1706`) | [kernel mais rápido](https://github.com/incoai/splash/pull/1706) para matrizes densas em IQ3_S. Não altera nenhum bit do resultado | 6% em um M3 Pro, com outro modelo | GSQ-RCO |
| PR 1699 (`p1699`) | [pula os zeros](https://github.com/incoai/splash/pull/1699) dos experts em MXFP4. Muda os últimos bits | 6 a 7% menos tempo por ciclo em um M3 Ultra | oQ4e |
| Splash-turbo (`turbo`) | [patch](https://huggingface.co/yangyang686/NemoChonk-Nano-95B-Splash-turbo) @ `306ca5a`, sobre a [PR 1607](https://github.com/incoai/splash/pull/1607) | em um M4 Max, com um pack oQ4e: leitura +29% com 8 mil tokens e +38% com 22 mil; escrita 0 a 8%, e +18% com 397 mil | os dois |
| todas (`all`) | `p1706`, `p1699` e `turbo` juntas. Em cada pack, a PR do outro pack não age | | os dois |
| estado em BF16 (`-st16`) | nenhuma mudança no código: `--state-format bf16`. O padrão é `fp32` | sem medida do autor para este modelo | GSQ-RCO |

O Splash-turbo tem três mudanças que agem aqui: o Neural Engine faz uma parte da leitura do prompt, a busca no índice de tokens é mais rápida, e um filtro de 1 bit escolhe os candidatos do draft.

- **O filtro só age no oQ4e.** Ele exige uma saída de 8 bits, e a do GSQ-RCO é IQ4_XS. Ele precisa de dois arquivos ao lado do motor: `splash-overlay-head_screen.metal`, gerado do código, e `draft-head-mean.f32`, de 12 KB, que vem do repositório do autor (SHA-256 `4c6be155…`). O `/status` não mostra se ele está ligado.
- **O motor vem do código, e não do binário do autor.** Uma busca no patch não achou chamadas de rede nem de outros programas. Ninguém leu as 5.479 linhas uma a uma.

| Item comum | Valor |
|---|---|
| Pack GSQ-RCO | `ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF` @ `e914438`, IQ3_XXS, 37,0 GB |
| Pack oQ4e | `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e`, 58,4 GB, o do slot 0/o, lido de `~/rig-drivers/` sem nenhuma alteração |
| Draft | `tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a`, 1,12 GB |
| Compilador | Metal 32023.928, no MacBook M5 Pro, o mesmo da campanha anterior |

- **Only this differs between the arms of one pack:** a pasta do motor, e `--state-format` em `-st16`.
- **Not in the test, and why:** o Concise v1 e o pack IQ2_S, que o usuário não escolheu; a [PR 1616](https://github.com/incoai/splash/pull/1616), que não estava no pedido; a atualização do macOS, que invalida as referências.

## Recommended settings

Lidos em 01/01.

| Setting | Value | Source |
|---|---|---|
| Sampling: temperature, top_p, top_k, min_p | 1.0, 1.0, 0 (desligado), 0.005 | [card da Mistral](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview). O card não cita o top_k; 0 é o padrão do Splash para a família |
| Thinking effort | `high` | card da Mistral: o padrão, "for most workloads" |
| `--verify-rows` | `auto` | padrão do [Splash](https://github.com/incoai/splash/blob/1.9.3/docs/server.md). A etapa 2 fixa as linhas, como pede o [guia de validação](https://github.com/incoai/splash/blob/1.9.3/docs/validate.md) |
| KV e estado | `int8` e `fp32` | padrões do Splash. `-st16` é o objeto do teste |
| Neural Engine | ligado no `turbo` e no `all` | padrão do patch: o motor mede no start e decide quando usar |
| `--idle-release off`, `--max-context 262144`, `--language-only`, `--offline` | escolhas do teste, iguais em todos | as das duas campanhas anteriores |

## Measures

| Step | Content | Queue | Rig time |
|---|---|---|---|
| 1. Correção | os testes do código nos quatro builds novos; um turno a 32K em 10 braços; a distância entre as previsões (`predictions.py`) | `queue-correct.txt` (testes do código e previsões), `queue-smoke.txt` (o turno a 32K) | 50 min |
| 2. Tempo por ciclo | `decode-profile` a 32K, com 1, 2, 4 e 8 linhas fixas, 4 execuções por braço, intercaladas | `queue-cycles.txt` | 1 h 45 |
| 3. Leitura | `turbo` contra `paired`: primeiro token a frio e turno, a 32K e a 128K, 2 starts por lado | `queue-reading.txt` | 1 h |
| 4. Final | a referência contra a combinação das que passaram: 8 tipos de texto com 5 starts por lado, e o turno a 128K com 3 starts por lado | `queue-final.txt`, escrita por `decide.py queue` | 4 h 30 |

**Rig time in total:** cerca de 8 h. Limite: 9 h, contadas do hold. Os tempos vêm de `runs.jsonl` das duas campanhas anteriores: 490 a 547 s por start dos textos, 133 a 172 s por turno a 128K, 61 s por execução do `decode-profile`. A etapa 1 é estimativa.

## Reading and rule (fixed before the run)

- **Statistic:** razão das médias geométricas com IC 95%, de `tools/bench/stats.py` e `tools/bench/speed.py`. A escrita tem dois intervalos: entre os 16 pares de texto e contexto, e entre os starts.
- **Noise:** na escrita, ±1,9% com 5 starts por lado. No tempo por ciclo, ±1,5% com 4 execuções. No primeiro token a frio, os starts variam cerca de 0,2%. Os registros são os das duas campanhas anteriores.
- **A run is valid when:** zero erro, respostas com pelo menos 256 tokens, a versão do motor igual à do braço, e as chaves certas no turno.

**Stage 1, correction.** Uma mudança sai se um destes itens falhar:

| Check | Condition |
|---|---|
| Testes do código no M4 Max | todos passam, com e sem `MTL_SHADER_VALIDATION=1`. Um build que falha sai, e o `all` sai com ele |
| `overlap` com o modelo real, no `turbo` e nos dois packs | a leitura com o Neural Engine dá o resultado da GPU sozinha, dentro do limite do próprio teste. Se falhar em um pack, o `turbo` sai deste pack |
| Um turno a 32K | sem erro e com as chaves certas |
| Previsões | KL média em 258 posições ≤ 2x a KL de só ler o mesmo prompt em partes de 1.024 tokens |

**Stage 2, cycle time.** Uma mudança passa com razão ≤ 0,99x, na média de 1, 2, 4 e 8 linhas, e com o IC inteiro abaixo de 1. `p1706` e `-st16` são comparados com `paired` no GSQ-RCO. `paired` é comparado com `base` no oQ4e, e `p1699` com `paired`. `paired` e `p1706` também precisam do mesmo `output digest` da referência, porque não devem alterar nenhum bit.

**Stage 3, prompt reading.** `turbo` passa em um pack com primeiro token a frio ≤ 0,90x a 128K e IC inteiro abaixo de 1. O resultado a 32K não decide.

**Stage 4, for each pack.** A referência é `paired` no GSQ-RCO e `base` no oQ4e. A candidata tem todas as mudanças que passaram, sobre `paired`.

| Result | Condition | Next step |
|---|---|---|
| `propose the build` | escrita ≥ 1,03x com os dois intervalos acima de 1; ou primeiro token a frio a 128K ≤ 0,90x, com IC abaixo de 1 e escrita ≥ 0,98x | GSQ-RCO: o build entra no teste de qualidade `nemochonk-gsq-quality`. oQ4e: propor o build ao usuário para o slot 0/o. Com `-st16`, a candidata precisa também de um teste de qualidade |
| `keep the reference` | qualquer outro resultado válido | a referência fica. Esperar uma versão oficial |
| `no change passed` | nenhuma mudança passou no pack | não há etapa 4 para este pack |
| `incomplete` | dados ausentes ou inválidos | repetir a linha uma vez |

**Number of comparisons:** 4 na etapa 2, 2 na etapa 3 e 2 na etapa 4. Um resultado perto do limite pode ser acaso.

## Limits of the test

- **O `turbo` só entra pela leitura.** Se o Neural Engine não aceitar o pack, a busca mais rápida no índice sai junto, mesmo que ela acelere a escrita.
- **Ninguém testou o `turbo` com o GSQ-RCO.** O autor usou um pack oQ4e, no macOS 27.3.1. O rig usa o macOS 26.7.5.
- **O Neural Engine usa uma interface privada da Apple,** como o Splash oficial. Uma atualização do macOS pode quebrá-la.
- **A KL não é um teste de qualidade.** Ela diz só se a mudança move as previsões mais que o ruído do próprio motor.
- **O primeiro start de cada build mede o custo por número de linhas e a divisão do Neural Engine, e os outros reutilizam as medidas.** O smoke faz isso antes das etapas 3 e 4.
- **A PR 1706 deve render pouco:** ela não alcança os experts, onde está quase todo o IQ3_S do pack.
- **Não medidos:** qualidade das respostas, pedidos paralelos, 256K, imagens e outros modelos.

## State before the run

Feito no MacBook em 01/01, fora do rig:

- **Os quatro builds novos compilam.** SHA-256 de `engine/splash`: `p1706` `9148eb8d…`, `p1699` `2e17406d…`, `turbo` `4a90ccee…`, `all` `626ec14f…`.
- **O teste `nemochonk-target` passa nos quatro,** com e sem validação de shaders. `ane-mixers` passa no `turbo` e no `all`. O M4 usa outros kernels, por isso a etapa 1 repete os testes no rig.
- **O teste `overlap` sem modelo falha** no `turbo` e no `all`, com um Qwen3.6 pequeno de pesos aleatórios: o estado depois de 672 linhas fica a 0,3035 do da GPU sozinha. A PR 1607 sozinha falha com o mesmo número, então a causa não está nos builds da campanha. A etapa 1 roda o mesmo teste com o NemoChonk real.
- **A suíte completa do Splash não rodou.** Nenhum build carregou ainda o modelo real.

## Approvals

| What the user approved | Date | Words of the user |
|---|---|---|
| The design: arms, settings, rule and rig time | 2027-01-01 | "Aprovo tudo", em resposta ao cartão |
| The execution: up to 5 builds on the MacBook and their copy to the rig (about 2 GB), up to 9 h without the driver and the embeddings, running before `embed-anerun`, `deepseek-1214-sushi` and `muse-glimmer`, a linked session on the rig, and commit, push and pull request in this repository | 2027-01-01 | as mesmas |
| The start of the session on the rig, after `deepseek-1214-sushi`, which has priority. This replaces the order of the row above | 2027-01-01 | "pode, masconverse com a sessao deepseek que logo vai rodar la tbm, ela tem prioridade" |

**Not approved:** `sudo`, a macOS update, a change of slot, a pull request or a comment in the repository of Splash, another candidate, a deletion on the rig, and more than 9 h.

## Execution

- **Order with `deepseek-1214-sushi`:** ela tem prioridade. `queue-correct.txt` pode rodar durante o download dela, se o usuário confirmar. Todo o resto espera o `rig release` dela.
  Em 01/01, das 20:39 às 20:53, `queue-correct.txt` rodou inteira durante o download. O smoke e as etapas 2 a 4 ainda não rodaram.
  Das 21:10 às 21:24, a pedido do usuário, `queue-preview.txt` mediu 13 vezes o tempo por ciclo, ainda durante o download. Nenhuma regra lê `results/preview.jsonl`, e a etapa 2 mede tudo de novo.
  Em 02/01, o usuário pausou a campanha. O smoke e as etapas 2 a 4 só rodam depois que ele mandar retomar, mesmo com o rig livre.

- **Who runs it:** uma [sessão do app do Claude na conexão SSH `macstudio`](../../AGENTS.md#long-work-on-the-rig-a-desktop-session-on-the-rig-not-a-headless-agent), no worktree `~/LocalProjects/macstudio-local-llm-splash-turbo`.
- **Engines on the rig:** `~/.local/opt/qwen38/splash-v1.9.3-<código>`, copiados por [`deploy_splash.sh`](../../tools/bench/deploy_splash.sh). `base` e `paired` já estão lá. A versão oficial não muda.
- **Before the first queue:** `rig hold nemochonk-splash-turbo-2027-01` e `~/rig-drivers/embed-service.sh stop`.
- **`mediaanalysisd` do macOS:** ele usava 109% de CPU em 01/01, às 19:50. Ele não para a campanha. Os sensores da fila gravam o uso de CPU, e o resumo diz quais starts ele atingiu.
- **After `rig pause`:** a linha em andamento termina primeiro. Com `--now`, ela roda de novo: a maior perda é de cerca de 12 min. `cycles.py` e `predictions.py` não repetem o que já está gravado.
- **`--live-text`:** não, porque a campanha mede velocidade.
- **Stop before the end when:** a mesma linha falhar duas vezes, o swap crescer mais de 2 GB, o wired passar de 118 GB, ou o tempo chegar a 9 h.
- **If the time runs short:** a etapa 4 do GSQ-RCO roda primeiro. Um pack sem os 5 starts fica `incomplete`.
- **After the last queue, with any result:** `rig release nemochonk-splash-turbo-2027-01`, `~/rig-drivers/embed-service.sh` e `rig load flashnext-concise`. Conferir que o driver responde.
- **Nunca alterar `~/rig-drivers/`.**

- **Stage 1:**

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-splash-turbo-2027-01 --idle-min 0 --gap-s 10 bench/nemochonk-splash-turbo-2027-01/scripts/queue-correct.txt
  ```

  A fila do smoke roda só sem outra carga no rig, porque o primeiro start de cada build grava medidas que os outros reutilizam:

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-splash-turbo-2027-01 --idle-min 0 --gap-s 10 bench/nemochonk-splash-turbo-2027-01/scripts/queue-smoke.txt
  ```

  ```bash
  python3 bench/nemochonk-splash-turbo-2027-01/scripts/decide.py correct
  ```

- **Stage 2,** e depois `decide.py cycles`:

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-splash-turbo-2027-01 --idle-min 2 --gap-s 30 bench/nemochonk-splash-turbo-2027-01/scripts/queue-cycles.txt
  ```

- **Stage 3,** e depois `decide.py reading`:

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-splash-turbo-2027-01 --idle-min 2 bench/nemochonk-splash-turbo-2027-01/scripts/queue-reading.txt
  ```

- **Stage 4:** `decide.py queue` escreve a fila. Se sair com 3, nenhuma mudança passou e não há etapa 4. Depois da fila, `decide.py final`:

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-splash-turbo-2027-01 --idle-min 2 bench/nemochonk-splash-turbo-2027-01/scripts/queue-final.txt
  ```

## Tasks

- [x] **1. Scripts and queues**, tested without the rig
- [x] **2. Builds** on the MacBook and their copy to the rig
- [ ] **3. Stages 1 to 4**, and the commit of the results
- [ ] **4. Close:** `results/summary.md` and `campaign.py close`
