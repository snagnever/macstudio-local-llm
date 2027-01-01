> Current status: see [campaign.yaml](campaign.yaml).

# NemoChonk-Nano original no Splash: otimização iterativa da velocidade — runbook (2026-12-31)

**Pergunta:** qual configuração do Splash deixa o NemoChonk-Nano original (slot 0/o, effort `high`) mais rápido no rig, e ela chega ao turno do Flash-Next Swift 1.5 (o driver)?

**Origem:** pedido do usuário de 31/12: uma campanha iterativa, na versão mais nova do motor mais rápido, com um máximo de tempo ou de iterações. A campanha substitui a ideia `nemochonk-speed` do backlog.

**Ponto de partida** ([nemochonk-splash193-2026-12](../nemochonk-splash193-2026-12/results/summary.md) e [splash192-quick-2026-12](../splash192-quick-2026-12/results/summary.md)), a 128K:

| | Turno de agente (`T_turno`) | Decode quente no turno | Decode em 8 tipos de texto |
|---|---:|---:|---:|
| NemoChonk base, oMLX 0.8.9, effort `high` | 7,16 s | 92,0 tok/s | 80,1 tok/s |
| NemoChonk base, Splash 1.9.3, effort `high` | 5,92 s | 106,5 tok/s | 83,4 tok/s |
| Flash-Next Swift 1.5, Splash 1.9.2, effort `xhigh` | 5,47 s | 121,2 tok/s | não medido |

O Splash é o motor mais rápido para este modelo, e a 1.9.3 é a versão mais nova em 31/12. O NemoChonk precisa de cerca de 117 tok/s para igualar o turno do driver.

## Arms

A base e cada candidata diferem em uma mudança. O código da configuração junta as mudanças com `_`, por exemplo `v13_gsq`.

| | Mudança (código) | O que é | Quem ganha, se funcionar |
|---|---|---|---|
| | configuração base (`base`) | Splash 1.9.3, pack oQ4e `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e`, draft `tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a` | |
| 1 | draft v13 (`v13`) | `andginja/NemoChonk-Nano-95B-A7B-DFlash2-v13` @ `8375e95`, publicado em 31/12 | mais tokens por ciclo |
| 2 | draft v12 (`v12`) | `andginja/NemoChonk-Nano-95B-A7B-DFlash2-v12` @ `4afc550`. O autor mede 1,827 → 1,995 no comprimento aceito | mais tokens por ciclo |
| 3 | pack GSQ-RCO IQ3_XXS (`gsq`) | `ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF` @ `e914438`, 37,0 GB. O autor mede 99,8% da base em cinco benchmarks | menos bytes lidos por ciclo |
| 4 | cache KV em BF16 (`kv16`) | `--kv-format bf16` | menos conversão por ciclo. O guia diz que fica mais lento em contexto longo |
| 5 | estado em BF16 (`st16`) | `--state-format bf16` | menos bytes por ciclo. Arredonda o estado |
| 6 a 8 | combinações, ou um Splash mais novo (`s1.9.4`) | escolhidas por `iterate.py next` | |

- **Only this differs between the arms:** a mudança da coluna "código". `tests/` compara os comandos dos servidores.
- **Correção de 2026-12-31, depois do smoke e antes de qualquer resultado de um draft:** o Splash 1.9.3 recusou `v13` e `v12` como publicados ("draft config attention_bias must be false"), porque faltam campos no `config.json`. [`scripts/complete_draft.py`](scripts/complete_draft.py) cria uma pasta para cada um, com os pesos do autor e só os 11 campos ausentes, com os valores do `tlwu`: `hidden_act`, `rope_parameters`, `max_position_embeddings`, `attention_bias`, `attention_dropout`, `initializer_range`, `tie_word_embeddings`, `bos_token_id`, `eos_token_id`, `pad_token_id` e `dtype`. Nenhum campo do autor muda. A iteração 1 (`gsq` contra a base) rodou antes desta correção, então a ordem real começa por `gsq`.
- **O draft não muda a distribuição do texto.** O Splash verifica cada token. Por isso `v13`, `v12` e `kv16` não pedem teste de qualidade. `gsq` e `st16` pedem um antes de entrar no slot.
- **Not in the test, and why:** oMLX 0.8.10 (versão de desenvolvimento, e o ganho anunciado é do NemoChonk Flash); PRs abertas do Splash (pedem uma compilação com o Xcode); outros drafts (`sh0wie`, TensorFold), que leem camadas que o Splash não usa; `--activations`, que só muda algo no M5 ou mais novo.

## Recommended settings

Lidos de novo em 31/12.

| Setting | Value | Source |
|---|---|---|
| Sampling: temperature, top_p, top_k, min_p | 1.0, 1.0, 0 (desligado), 0.005 | [card da Mistral](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview). O card não cita o top_k; 0 é o padrão do Splash |
| Thinking effort | `high` | card da Mistral: o padrão, "for most workloads" |
| `--verify-rows` | `auto` | padrão do [Splash](https://github.com/incoai/splash/blob/1.9.3/docs/server.md) |
| KV e estado | `int8` e `fp32` na base | padrões do Splash. São os objetos das candidatas 4 e 5 |
| `--idle-release off`, `--max-context 262144`, `--language-only` | escolhas do teste, iguais em todos | as da campanha de 29/12 |

## Measures

| Step | Content | Queue | Rig time |
|---|---|---|---|
| Smoke | 1 start de cada configuração a 32K, depois `iterate.py smoke`. Uma candidata que não carrega sai da lista e não conta como iteração | `queue-smoke.txt` | 15 min |
| Cada iteração | melhor configuração contra a candidata: turno a 128K, 2 starts por lado intercalados; 8 tipos de texto, 1 start por lado | `queue-i<n>.txt`, de `iterate.py next` | 40 a 45 min |
| Confirmação | vencedora contra a base, starts novos: 3 por lado a 128K e a 32K, e 2 por lado nos 8 tipos de texto | `queue-final.txt`, de `iterate.py final-queue` | 1,5 h |

**Rig time in total:** cerca de 5,5 h com 5 candidatas e 7,5 h com 8, dos tempos de [`runs.jsonl`](../nemochonk-splash193-2026-12/results/runs.jsonl) de 29/12: 145 s por start a 128K, 50 s a 32K e 550 s nos 8 textos, mais 2 min de pausa entre as linhas.

**Contadores do Splash:** `iterate.py decide` mostra os tokens por ciclo e o tempo por ciclo. Um draft melhor muda o primeiro. Um pack ou um formato mais rápido muda o segundo. Na base, em 29/12: 2,38 a 2,46 tokens por ciclo e 28,6 a 28,7 ms por ciclo nos 8 textos.

## Reading and rule (fixed before the run)

- **Statistic:** razão das médias geométricas com IC 95%, de `tools/bench/stats.py` e `tools/bench/speed.py`. O IC dos 8 textos tem a variação entre textos, e não entre starts.
- **Noise:** dois starts da base diferem cerca de 3% nos 8 textos (85,8 e 83,3 tok/s) e 5% no turno, na campanha de 29/12. O limite de 1,04× fica acima dos 3%, com pouca folga: a confirmação com starts novos existe por isso.
- **A run is valid when:** zero erro, chaves certas, cache de pelo menos 0,90 nos cenários quentes e vazio no frio.

**Regra de uma iteração:**

| Result | Condition | Next step |
|---|---|---|
| nova melhor | velocidade média nos 8 textos a 128K ≥ 1,04×, com o IC inteiro acima de 1, e turno a 128K ≤ 1,05× | a próxima candidata parte dela |
| sem ganho | qualquer outro resultado válido | a melhor não muda |
| `incomplete` (código 65) | dados ausentes ou inválidos | repetir a linha uma vez. Se falhar de novo por causa da candidata, `iterate.py drop` |

**Ordem:** `v13`, `v12`, `gsq`, `kv16`, `st16`. Um Splash novo passa na frente. Depois, uma mudança que perdeu volta uma vez se a melhor configuração mudou desde então, a mais próxima do limite primeiro. Nenhum par roda duas vezes.

**A campanha para no primeiro destes limites:**

1. 8 iterações.
2. 8 h de rig, com 1,5 h reservada para a confirmação. Uma iteração só começa se couber. O tempo conta desde o primeiro start e sem as pausas de `rig pause`.
3. 3 iterações seguidas sem ganho.
4. Nenhuma candidata restante.

**Regra final:**

| Result | Condition | Next step |
|---|---|---|
| `propose for the slot` | turno a 128K ≤ 0,95× da base, com o IC inteiro abaixo de 1 | propor a configuração para o slot 0/o. Com `gsq` ou `st16`, primeiro o teste de qualidade |
| `keep the default` | qualquer outro resultado válido, ou nenhuma vencedora | o padrão do Splash fica. Propor em outro cartão o [ajuste dos kernels para o M4 Max](#possible-next-steps) |

## Limits of the test

- **A comparação com o Flash-Next Swift 1.5 usa medidas gravadas:** outro effort (`xhigh`), outra versão do Splash (1.9.2) e o sampling do Qwen. Ela mede a velocidade de gerar tokens, não o tempo de uma tarefa.
- **Até 8 comparações com IC de 95%:** uma pode passar por acaso. Só a confirmação vale como resultado.
- **A campanha não muda o motor do slot.** O slot 0/o roda no oMLX, e a troca para o Splash é outra decisão do usuário (ideia `nemochonk-splash193-quality`).
- **Não medidos:** qualidade das respostas, tool calls em volume, sessões paralelas, imagens e 256K.
- **Os sensores da fila ficam ligados** em todos os braços. O custo deles na velocidade não foi medido.

## Possible next steps

Fora desta campanha. Cada um pede o seu cartão e a aprovação do usuário.

- **Ajuste dos kernels para o M4 Max (`tune-kernels`)**, registrado a pedido do usuário em 31/12 na ideia `nemochonk-splash-kernels` do [backlog](../backlog.yaml).
  - **Testado em 01/01 na [nemochonk-splash-kernels-2027-01](../nemochonk-splash-kernels-2027-01/results/summary.md), que substituiu essa ideia:** de duas mudanças no código da 1.9.3, uma dá ganho. Com os experts ao lado da atenção, o modelo escreve 1,051× mais rápido (1,041 a 1,060). O filtro da regra original a tirou, e ela passou na etapa que o usuário pediu depois. Ela pede um motor próprio, e o usuário ainda não decidiu. A PR 1465 não dá ganho. A mudança da linha do M4 Max, descrita abaixo, não foi testada.
  - A ferramenta `make tune-kernels` saiu do Splash na 1.3.1 ([PR 346](https://github.com/incoai/splash/pull/346)). O ganho de 20% da [issue 154](https://github.com/incoai/splash/issues/154) era do Qwen3.8-27B em um M5 Max de 40 núcleos, e a 1.2.0 já o incluiu. Ele não é uma previsão para este rig.
  - Na 1.9.3, o equivalente é medir com `decode_profile` e mudar a linha do M4 Max em `KernelCalibration.hpp`. A [PR 1453](https://github.com/incoai/splash/pull/1453), aberta, já faz isso para o M4 Pro e Max: o autor mede cerca de 2% com 3 ou 4 pedidos simultâneos no Qwen3.8-27B, e nenhuma mudança com um só.
  - Pede uma compilação do Splash. O rig não tem o Xcode nem o Metal Toolchain.
- **Teste de qualidade do pack GSQ-RCO** se ele vencer: HumanEval, tool-eval-bench e tarefas de agente. O usuário concordou com os três em 31/12. Está na ideia `nemochonk-gsq-quality` do [backlog](../backlog.yaml). As versões menores do autor perdem nas tarefas de agente, e não nas perguntas.
- **Teste de qualidade do estado em BF16** se a vencedora usar `st16`.

## Approvals

| What the user approved | Date | Words of the user |
|---|---|---|
| The design: arms, settings, rule, limits and rig time | 2026-12-31 | "Aprovo tudo" |
| The execution: 39 GB of downloads, up to 8 h without the driver and the embeddings, the install of a newer Splash if one is published, running before `embed-anerun`, `deepseek-1214-sushi` and `muse-glimmer`, and commit, push and pull request | 2026-12-31 | "Aprovo tudo" |

**Not approved:** `sudo`, a change of slot, a build of Splash, another candidate or another download, and more than 8 h.

## Execution

- **Quem executa:** uma [sessão do app do Claude na conexão SSH `macstudio`](../../AGENTS.md#long-work-on-the-rig-a-desktop-session-on-the-rig-not-a-headless-agent), no worktree `~/LocalProjects/macstudio-local-llm-nemochonk-speed`.
- **Downloads, antes do hold** (o driver continua no ar):

  ```bash
  uvx --from huggingface_hub hf download andginja/NemoChonk-Nano-95B-A7B-DFlash2-v13 --revision 8375e95cf68cea0799bb400d3aa26ba2b9715842
  ```

  ```bash
  uvx --from huggingface_hub hf download andginja/NemoChonk-Nano-95B-A7B-DFlash2-v12 --revision 4afc550a34ad3ccc8af2ae3c1f937b8ce724abbf
  ```

  ```bash
  uvx --from huggingface_hub hf download ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-IQ3_XXS.gguf --revision e91443894077fb5c48c426c242fe05e277bf9137
  ```

  SHA-256: v13 `0b7b30e00cc65908053d6693bb9b2aad50a755a842d1bbb6257584dc382a6094`, v12 `4cf4df2b8e83dbbb3de733df114b999431195db9cdde37728b80c896111644d7`, GGUF `2cf406d8e2e4d1ac09012c77a5e47a0933ff91d2a80b174dffa053b067285276`.
- **Antes da primeira fila:** `rig hold nemochonk-speed-2026-12`, que para o driver, e `~/rig-drivers/embed-service.sh stop`.
- **Smoke:**

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-speed-2026-12 --idle-min 0 --gap-s 10 bench/nemochonk-speed-2026-12/scripts/queue-smoke.txt; python3 bench/nemochonk-speed-2026-12/scripts/iterate.py smoke
  ```

- **O ciclo,** até `next` sair com o código 3:

  ```bash
  python3 bench/nemochonk-speed-2026-12/scripts/iterate.py next
  ```

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-speed-2026-12 --idle-min 2 bench/nemochonk-speed-2026-12/scripts/queue-i1.txt
  ```

  ```bash
  python3 bench/nemochonk-speed-2026-12/scripts/iterate.py decide
  ```

- **Confirmação:** `iterate.py final-queue`, a fila `queue-final.txt` com `--idle-min 2`, e `iterate.py final`. Sem vencedora, só `iterate.py final`.
- **Splash mais novo:** antes de cada `next`, `gh release list -R incoai/splash -L 3`. Se houver uma versão estável mais nova, ler as notas, instalar com `tools/bench/install_engine.sh`, gravar aqui a versão e o SHA-256, e passar `--splash <versão>`.
- **After `rig pause --now`:** a linha interrompida roda de novo, do início. A maior perda é de cerca de 10 min.
- **`--live-text`:** não, porque a campanha mede velocidade.
- **Parar e devolver o rig se:** a base falhar no smoke, a mesma linha da melhor configuração falhar duas vezes, o swap crescer mais de 2 GB ou o wired passar de 118 GB.
- **Depois da última fila, com qualquer resultado:** `rig release nemochonk-speed-2026-12`, `~/rig-drivers/embed-service.sh` e `rig load flashnext-concise`. Conferir que o driver responde.
- **Nunca alterar `~/rig-drivers/`.** O Splash só lê o pack.
