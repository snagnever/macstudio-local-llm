> Current status: see [campaign.yaml](campaign.yaml). Result: [results/summary.md](results/summary.md).

# NemoChonk-Nano original no Splash 1.9.3 contra o oMLX 0.8.9: velocidade — runbook (2026-12-29)

**Pergunta:** quanto o NemoChonk-Nano original (slot 0/o) roda mais rápido no Splash, o motor em que o Flash-Next é o mais rápido que já medimos?

**Origem:** pedido do usuário de 29/12. A campanha substitui a ideia `nemochonk-splash193` do backlog.

A campanha dá dois números:

1. A razão de velocidade entre o Splash 1.9.3 e o oMLX 0.8.9, com o mesmo pack.
2. A distância até o Flash-Next Swift 1.5 (o driver) no Splash. Essa parte usa medidas gravadas.

## Braços

| | NemoChonk base no Splash (`splash`) | NemoChonk base no oMLX (`omlx`) | Referência gravada: Flash-Next Swift 1.5 |
|---|---|---|---|
| Motor | Splash 1.9.3 | oMLX 0.8.9 | Splash 1.9.2 |
| Pack | oQ4e, `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e` | o mesmo | GGUF `IQ4_XS`, tabela n-gram `Q8_0` |
| Especulação | draft DFlash2, `tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a`, 1,12 GB | Lightning MTP, com a cabeça MTP do pack | draft DFlash2 |
| Effort | `high` | `high` | `xhigh` |
| Roda nesta campanha | sim | sim | não: [splash192-quick-2026-12](../splash192-quick-2026-12/results/summary.md), macOS 26.7.5 |

- **Por que rodar o oMLX de novo.** As medidas do 0.8.9 com este pack são de 26/12, horas antes da troca do macOS para o 26.7.5. Elas também não têm `T_turno`. As do 0.8.8 usam effort `max`.
- **Por que não a 0.8.8:** a razão entre as duas versões já foi medida: 1,030 no decode a 128K (IC 95% de 1,017 a 1,043), em [nemochonk-omlx089-2026-12](../nemochonk-omlx089-2026-12/).
- **Por que não a 0.8.10.dev1:** é uma versão de desenvolvimento, e recebeu mudanças do NemoChonk ainda em 29/12.

## Parâmetros recomendados

Pedido do usuário: cada teste usa os parâmetros que o fabricante do modelo e o motor recomendam. As fontes foram lidas em 29/12.

### Modelo

| parâmetro | valor nos dois braços | fonte |
|---|---|---|
| temperature | 1.0 | [card da Mistral](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview) |
| top_p | 1.0 | card da Mistral |
| min_p | 0.005 | card da Mistral |
| top_k | 0 (desligado) | o card não o cita; 0 é o padrão do Splash para este modelo |
| reasoning effort | `high` | card da Mistral: é o padrão, "for most workloads" |

O Splash já usa estes valores como padrão da família ([api.md](https://github.com/incoai/splash/blob/1.9.3/docs/api.md#sampling)). As sondas mandam os cinco em cada pedido, porque o padrão da `cache_probe.py` é o do Qwen.

### Motores

| motor | parâmetro | valor | fonte |
|---|---|---|---|
| Splash | arquivo | este pack | o [guia](https://github.com/incoai/splash/blob/1.9.3/docs/models.md#mistral-5-nano) o sugere para Macs de 96 GB ou mais |
| Splash | draft | o da família | padrão do guia |
| Splash | `--verify-rows` | `auto` | padrão, "which is fastest" |
| Splash | KV, `--activations`, memória dos experts, pedidos simultâneos | sem flag | padrões do motor: `int8`, `auto`, automático e 4 |
| Splash | template | o do próprio Splash | não há escolha recomendada além dele |
| oMLX | Lightning MTP | ligada | as notas da [0.8.6](https://github.com/jundot/omlx/releases/tag/v0.8.6) e da [0.8.8](https://github.com/jundot/omlx/releases/tag/v0.8.8) medem este pack com ela |
| oMLX | `--memory-guard` | `balanced` | padrão |
| oMLX | `--paged-ssd-cache-max-size` | `100GB` | padrão |
| oMLX | `--max-concurrent-requests` | 1 | **não é o padrão, que é 8.** É o valor do slot, por causa das jundot/omlx#6613 e #6617 |

O braço `omlx` usa o comando que o launcher do slot imprime. Só mudam o binário, a porta e a pasta de estado.

**Escolhas do teste, iguais nos dois braços:** contexto de 262144, só texto, um pedido por vez, porta 8591. No Splash, `--idle-release off` impede que o modelo saia da memória entre dois pedidos.

**Referência:** o Flash-Next rodou com o sampling do Qwen (temperature 1.0, top_p 0.95, top_k 20, min_p 0) e effort `xhigh`, o padrão do launcher dele.

## Medidas

| passo | conteúdo | fila |
|---|---|---|
| Smoke | um start por motor a 32K, depois `compare.py smoke` | `queue-1-smoke.txt` |
| Turno de agente | 128K e 32K, 3 starts por motor intercalados; 256K, 1 start por motor | `queue-2-speed.txt` |
| Decode por tipo de texto | 8 tarefas × 2 respostas de até 1.024 tokens, a 32K e a 128K, 2 starts por motor | `queue-2-speed.txt` |

- **`T_turno`** é o TTFT do `tool_turn` mais 512 tokens divididos pelo decode quente.
- **Por que medir por tipo de texto.** O draft e a MTP acertam mais em alguns textos que em outros. A `cache_probe.py` usa um só tipo. O draft DFlash2 também foi treinado com sequências de até 32K, então a razão pode cair a 128K.
- **Script promovido:** [`decode_probe.py`](../../tools/bench/probe/decode_probe.py) é a versão em `tools/` do `decode_ab.py` da nemochonk-omlx089-2026-12.
- **Tempo de rig:** cerca de 3 h, com as pausas da fila. É uma estimativa a partir dos tempos do oMLX e do driver.

## Leitura e regra (fixadas antes do run)

`compare.py final` escreve `results/comparison.md`:

| medida | estatística |
|---|---|
| `T_turno`, decode quente e TTFT frio, Splash sobre oMLX | razão das médias geométricas dos starts, com IC 95% |
| Decode por tipo de texto, Splash sobre oMLX | média geométrica das 8 tarefas, com IC 95% entre as tarefas |
| As mesmas medidas do turno, NemoChonk sobre o driver, ambos no Splash | razão com IC 95%, contra os 3 starts gravados |
| 256K | um start por motor: ruído não medido |

**Validade:** zero erro, chaves certas, acerto do cache de pelo menos 0,90 nos cenários quentes e cache vazio no frio. Um start inválido dá `incomplete`.

| resultado | condição | próximo passo |
|---|---|---|
| `test the quality` | `T_turno` a 128K ≤ 0,90× do oMLX, com o IC inteiro abaixo de 1, e a 32K ≤ 1,05× | propor ao usuário o teste de qualidade do slot 0/o no Splash |
| `keep oMLX` | qualquer outro resultado válido | o slot fica como está |
| `incomplete` | dados ausentes ou inválidos | repetir a linha uma vez ou perguntar ao usuário |

O usuário aprovou o limite de 0,90× em 29/12, antes do run: dois starts do mesmo motor diferem cerca de 5%, e um ganho menor não paga a revalidação.

**Limites do teste**

- **Uma vitória não troca o motor do slot.** O Splash escreve o prompt com um template próprio, então as notas do oMLX não valem para ele. A troca pede HumanEval e tool-eval-bench.
- **A comparação com o driver é entre modelos.** Os efforts são diferentes (`high` e `xhigh`), e as versões do Splash também (1.9.3 e 1.9.2). Ela mede a velocidade de gerar tokens, não o tempo para terminar uma tarefa.
- **Para igualar o turno do driver a 128K (5,47 s),** o NemoChonk precisa de cerca de 115 a 130 tok/s.
- **Fora da campanha:** qualidade, tool calls em volume, sessões paralelas, imagens e os outros slots do NemoChonk.

## Execution

- **Quem executa:** uma [sessão do app do Claude na conexão SSH `macstudio`](../../AGENTS.md#long-work-on-the-rig-a-desktop-session-on-the-rig-not-a-headless-agent). O worktree no rig é `~/LocalProjects/macstudio-local-llm-nemochonk-splash193`.
- **Autonomia:** o usuário aprovou em 29/12 a execução até o fim, sem perguntas no meio. A sessão roda no rig e continua com o MacBook desligado.
- **Antes:** instalar o Splash 1.9.3 e baixar o draft. A linha dele em [`rig-weights.tsv`](../../tools/scripts/rig-weights.tsv) já tem o estado `testing`:

  ```bash
  INSTALL_EXPECTED_SHA256=d6af21edb269290b286c270b1e5f9e866561f49c56eb65f7e15e3ed6d1b19756 bash tools/bench/install_engine.sh splash 1.9.3
  ```

  ```bash
  uvx --from huggingface_hub hf download tlwu/NemoChonk-Nano-95B-A7B-DFlash2 --revision 9ab9d4aa5aa89e631f4f2e8b640e96e03943abd6
  ```

- **Antes da primeira fila:** `rig hold nemochonk-splash193-2026-12`, que para o driver, e `~/rig-drivers/embed-service.sh stop`, porque a campanha mede velocidade.
- **Filas:**

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-splash193-2026-12 bench/nemochonk-splash193-2026-12/scripts/queue-1-smoke.txt
  ```

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-splash193-2026-12 bench/nemochonk-splash193-2026-12/scripts/queue-2-speed.txt
  ```

- **No smoke, conferir também:** o Splash aceita a pasta do pack e o draft local, e o `/status` mostra o draft em uso. Nenhum dos dois foi testado neste rig.
- **After `rig pause --now`:** a linha interrompida roda de novo, do início. A maior perda é de cerca de 11 min.
- **`--live-text`:** não, porque a campanha mede velocidade.
- **Repetição:** uma linha que falha por causa externa roda de novo uma vez.
- **Terminar a medida antes do fim se:** o smoke falhar por uma causa que uma correção dos scripts da campanha não resolve, a mesma linha falhar duas vezes, o swap crescer mais de 2 GB ou o wired passar de 118 GB. A sessão então devolve o rig, grava o que mediu e escreve o motivo. Ela não espera com o driver parado.
- **Depois da última fila, com qualquer resultado:** `rig release nemochonk-splash193-2026-12`, `~/rig-drivers/embed-service.sh` (sem argumento, liga o serviço) e `rig load flashnext-concise`. Conferir que o driver responde no Splash 1.9.2: as duas versões usam a mesma pasta de modelos do Splash.
- **Estado do oMLX:** cada start cria uma pasta em `logs/omlx-state/`. Depois de `rig save nemochonk-splash193-2026-12`, mover essa pasta para o lixo com `trash`.
- **Nunca alterar `~/rig-drivers/`.** Os dois motores só leem o pack.

## Tasks

- [x] **1. Scripts.** `run-arm.sh`, `ready.py`, as duas filas, `compare.py` e `decode_probe.py`, com testes sem modelo (29/12).
- [x] **2. Aprovação do usuário:** o limite de 0,90×, a instalação, o download e as 3 h de rig (29/12).
- [x] **3. Preparo e smoke.** `SMOKE: PASS`, com o draft em uso no `/status` (29/12).
- [x] **4. Medida** e `compare.py final`: `test the quality`. 18 linhas, nenhuma falha ou repetição (30/12).
- [x] **5. Fechamento** (30/12). `results/summary.md` com a stack completa e o tamanho em disco e na memória, o card do modelo, o `stacks.yaml`, o estado do draft em `rig-weights.tsv` e `campaign.py close`.

**Depois do run (30/12):** `draft_stats.py` grava em `results/draft-stats.json` os tokens propostos e aceitos de cada start. Ele só lê os logs, e não muda a regra nem as medidas.
