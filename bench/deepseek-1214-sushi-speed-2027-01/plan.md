> Current status: see [campaign.yaml](campaign.yaml). A second plan, for the Neural Engine, is in [plan-ane.md](plan-ane.md).

# DeepSeek-V4.1-Flash-1214 no Sushi 2.0.0: seis mudanças para responder mais rápido — runbook (2027-01-02)

**Pergunta:** quais de seis mudanças deixam o DeepSeek-V4.1-Flash-1214 mais rápido no rig, na escrita ou no turno de agente?

**Origem:** pedido do usuário de 2027-01-02: "Vamos colocar o 6 testes em uma campanha, para rodar logo depois do teste atual de 5 perguntas dificeis."
A campanha roda entre a fila 4 e a fila 5 da [deepseek-1214-sushi-2026-12](https://github.com/snagnever/macstudio-local-llm/tree/bench/deepseek-1214-sushi-2026-12/bench/deepseek-1214-sushi-2026-12).

**De onde vem cada mudança:** os registros de velocidade daquela campanha, com viés 0,35.

| Fase | Medida | Limite |
|---|---|---|
| Prompt de 126 mil tokens | 186 s | GPU: 45% atenção, 52% experts |
| Turno de agente, 1.081 tokens novos | 4,1 s | SSD: cerca de 2,3 s |
| Escrita a 128K | 60 tok/s | GPU: o SSD ocupa 8% do tempo |

## Arms

Todos usam DeepSeek-V4.1-Flash-1214 base, `beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw` @ `46af6eb`, viés de cache 0,35 e effort `high`.

| Fila | Nome (código) | O que muda | Mede |
|---|---|---|---|
| 1 | Referência (`base`) | nada: Sushi 2.0.0 oficial, 96 GiB, draft DSpark de 5 tokens | escrita e turno |
| 1 | Kernel do índice (`index`) | `SUSHI_DSV41_INDEX_SMAT=1`. O código diz que o resultado é igual bit a bit | escrita |
| 1 | Kernels a partir de 2 linhas (`rows`) | `SUSHI_TRELLIS_SMAT_MIN_ROWS=2` e `SUSHI_TRELLIS_SHARED_SMAT_MIN_ROWS=2` (padrão 9). Pode mudar o arredondamento | escrita |
| 1 | Mais memória (`mem100`) | orçamento de 100 GiB | escrita e turno |
| 1 | Retomada a cada 16384 (`cp16`) e a cada 8192 (`cp8`) | `SUSHI_DSV41_CED_CP_STRIDE` (padrão 32768) | turno |
| 2 | Referência compilada (`built`) | 2.0.0 compilado no MacBook, com os dois patches desligados | escrita e turno |
| 2 | Leitura antecipada (`ahead`) | patch: lê do SSD os experts previstos para a próxima camada, também em prompts curtos | turno |
| 2 | Aceite em bloco (`block`) | patch: [block verification](https://arxiv.org/abs/2403.10444), como no [oMLX 7347](https://github.com/jundot/omlx/pull/7347) | escrita |
| 2 | Draft de 8 tokens (`draft8`) | os arquivos `model-mtp-*` do pack 2.7bpw (`18a9075`) e `dspark_block_size` 8 | escrita |
| 3 | Combinação (`combo`) | tudo o que passou, contra a referência | escrita e turno |

- **Only this differs between the arms:** a coluna "O que muda". Os quatro braços da fila 2 usam o mesmo binário.
- **Por que 100 GiB, e não 104:** com 96 GiB a memória livre já caiu a 8,3 GB. O Docker usa cerca de 24 GB e não muda nesta campanha.
- **Not in the test, and why:** `--ssd-prefetch` e viés acima de 0,35 só reduzem os 8% de SSD da escrita, e a leitura antecipada piorou a velocidade em um
  M5 Max ([#1092](https://github.com/beamivalice/sushi/issues/1092)). O corte do draft deu 0,999x no Splash deste rig. O [PR 1680](https://github.com/incoai/splash/pull/1680) do Splash vale só para M5 e M6.

## Recommended settings

Lidos de novo em 2027-01-02.

| Setting | Value | Source |
|---|---|---|
| temperature, top_p | 1.0, 1.0. top_k e min_p desligados | [card da DeepSeek](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) |
| Thinking effort | `high` | igual à campanha de origem; é o padrão do Sushi 2.0.0 |
| `--memory-budget-gb` | 96 | padrão do Sushi em um Mac de 128 GB. `mem100` é o braço que muda |
| `--expert-cache-bias` | 0,35. **Não é o padrão** (`off`) | é o braço que venceu na campanha de origem |
| Contexto | 262.144 | igual à campanha de origem |
| `seed` | não enviada | com `seed`, o Sushi 2.0.0 não sorteia o draft (`stochasticSpecEligible`), e o uso normal não manda `seed` |

## Measures

| Step | Test | What differs from the standard, and why | Queue | Rig time |
|---|---|---|---|---|
| Smoke | `cache_probe.py`, 32K, `cold` e `append` | um start por braço | `queue-0-smoke.txt`, com `--gap-s 30` | 20 min |
| Turno, ajustes | [`cache_probe.py`](../../tools/bench/probe/cache_probe.py) a 128K | 2 starts por braço | `queue-1-settings.txt` | 1 h |
| Escrita, ajustes | [`decode_probe.py`](../../tools/bench/probe/decode_probe.py), 8 tipos de texto a 32K, 2 respostas por texto | 4 starts; sem `seed`; retomada a cada 8192 em todos os braços | `queue-1-settings.txt` | 2 h 30 |
| Mudanças no código | os mesmos dois testes | turno com 3 starts, escrita com 4 | `queue-2-code.txt` | 3 h |
| Combinação | os mesmos dois testes, referência e combinação | turno com 2 starts, escrita com 4 | `queue-3-combo.txt`, escrita depois da fila 2 | 2 h |

**Rig time in total:** cerca de 9 h, com teto de 10 h. A conta usa os starts gravados: 5 min a 128K e 2,3 min a 32K, mais 2 min de pausa.

**Por que a retomada a cada 8192 na escrita:** as 16 respostas têm o mesmo prompt de cerca de 30 mil tokens, com outro final. Com a distância padrão, o
Sushi lê o prompt inteiro de novo em cada uma (41 s no registro).

## Reading and rule (fixed before the run)

`python3 scripts/decide.py <smoke|settings|code|kernels>` aplica a regra.

- **Statistic:** razão com IC de 95%, de `tools/bench/stats.py`. A escrita tem dois intervalos: entre os 8 textos e entre os starts.
- **Noise:** a espera pelo primeiro token variou cerca de 1% entre dois starts iguais. O ruído da escrita no Sushi não foi medido com este teste. No
  Splash deste rig, ele dá cerca de ±2% com 4 starts, e um ganho de 3% a 4% pode ficar sem veredito.
- **A run is valid when:** zero erro, 16 respostas com pelo menos 256 tokens na escrita, e as chaves certas no turno.

| Test | Passes when | Next step |
|---|---|---|
| Escrita: `index`, `rows`, `mem100`, `block`, `draft8` | razão ≥ 1,03, com os dois intervalos acima de 1 | entra na combinação |
| Turno: `mem100`, `ahead` | espera do `tool_turn` ≤ 0,95x | entra na combinação |
| Retomada: `cp16`, `cp8` | espera do `append` ≤ 0,5x, e `cold` ≤ 1,03x | entra a de menor espera |
| Todos | swap Δ ≤ 0,5 GB e wired ≤ 118 GB em cada start | sem isso, o braço sai |
| Outro resultado válido | | o padrão do Sushi fica |
| `incomplete` | dado ausente ou inválido | repetir a linha uma vez |

- **Combinação:** ela é proposta ao usuário se passar na mesma regra, contra `base`. Com um só braço aprovado, a fila 3 não roda.
- **Um patch só roda** depois de passar nos testes do Sushi no MacBook.
- **Se os patches não estiverem prontos** no fim da fila 1, o rig volta para a fila 5 da campanha de origem, e as filas 2 e 3 esperam.

## Queue 4: the agent turn of `index` and `rows`

Added on 2027-01-02, after the results of queues 1 and 2. The two settings change GPU kernels that also read the prompt, and queue 1 measured them in writing only.

- **Arms:** `base` (starts 3 and 4), `index` and `rows` (starts 1 and 2), in the order base, index, rows, rows, index, base. The new starts of `base` are the reference, so
  the three arms run in the same hour.
- **Test:** `cache_probe.py` at 128K, as in queue 1. `queue-4-kernels-turn.txt`, about 45 minutes.
- **Rule, fixed before the run:** the rule of the turn in the table above. An arm passes with a wait of `tool_turn` ≤ 0.95x, swap Δ ≤ 0.5 GB and wired ≤ 118 GB.
  `python3 scripts/decide.py kernels` applies it. `cold` and `append` are reported with their intervals, with no limit.
- **Second limit, asked by the user on 2027-01-02, before the run:** any faster time counts ("qualquer melhora de tempo é valida"). An arm also passes when the 95% interval of
  `tool_turn` is below 1. The summary gives the verdict with each limit.
- **After the run:** an arm that passes is reported to the user. No combination runs.
- **Also reported:** the time of the turn and the total times of [the next section](#time-of-a-turn-and-total-time).
- **Place:** between queue 5 and queue 6 of deepseek-1214-sushi-2026-12, agreed with its session.

## Time of a turn and total time

Asked by the user on 2027-01-02: "Adicione tbm o cálculo do tempo total e do turno para as análises". Every stage of `decide.py` with a test at 128K writes them, in `times`.

- **Turn:** the wait of `tool_turn` plus 512 tokens at the median warm writing speed of the same start, as `T_turno` of `tools/bench/stats.py`.
- **Total times:** the same sum for the first read and for a change near the end, and for a session of 1 first read, 20 turns and 1 change near the end. The session is an
  assumption: its numbers are in `SESSION` of `decide.py`.
- **Two views:** with the writing speed of each side, and with the speed of the reference on both sides (`same writing`). The second one isolates the wait.
- **No limit:** they inform, and the limits of the plan decide.
- An arm that ran only the writing test has calculated times, with the waits of the reference.

## Change of the limit on 2027-01-02

The user wrote: "Aceitamos melhoras de tempo menor que 10% tbm, qualquer melhora de tempo é valida". The message answers [plan-ane.md](plan-ane.md), and it came after queues 1
and 2. With it, a gain counts when its 95% interval is on the faster side of 1. The limits against a loss (`cold` ≤ 1.03x, swap, wired memory) stay.

- **`ahead` changes:** 0.958x in `tool_turn`, 95% 0.948 to 0.969. It fails the first limit (0.95x) and passes the new one.
- **No other arm changes.** `cp16` passes both. `index`, `rows`, `block` and `draft8` have no gain in writing. `cp8` still fails: its first read takes 1.05x.
- **Two arms now pass, `cp16` and `ahead`.** Their combination is queue 5.

## Queue 5: closer restore points with the read-ahead of experts

Approved by the user on 2027-01-02, before the run. `cp16` and `ahead` act on different parts of the wait, and no start had the two together.

- **Arms:** `ahead16` is `ahead` with the points of `cp16`. `ahead8` is `ahead` with the points of `cp8`. The reference is `built`, the same build with the changes off.
- **Order:** built, ahead16, ahead8, ahead8, ahead16, built. 2 starts of each, and the starts of `built` are new ones (4 and 5).
- **Test:** `cache_probe.py` at 128K, as in queue 1. `queue-5-combination.txt`, about 45 minutes.
- **Rule, fixed before the run:** an arm passes when the 95% interval of the time of the session, with the same writing speed on both sides, is below 1, its first read takes ≤ 1.03x,
  swap Δ ≤ 0.5 GB and wired ≤ 118 GB. `python3 scripts/decide.py combination` applies it.
- **`ahead8` probably fails:** the first read of `cp8` alone took 1.05x. It runs because its session was the shortest. The summary gives its times, and the user decides between the two distances.

## Limits of the test

- São 9 comparações. Um resultado perto do limite pode ser acaso.
- A qualidade não é medida. `rows`, `mem100` e `draft8` podem mudar o texto. `mem100` guarda mais experts e, com o viés, muda as escolhas.
- As filas 5 a 7 da campanha de origem ficam com a configuração atual, com qualquer resultado.
- O turno tem 1.081 tokens novos. No uso com agentes, a mediana foi de 188, e o ganho lá não é medido.
- Não medidos: pedidos paralelos, 256K, imagens. A escrita roda só a 32K, e não também a 128K como no padrão, por causa do teto de 10 h.
- `index` e `rows`: o smoke mostra que o servidor responde, não que a variável teve efeito. Sem um sinal nos logs, "igual à referência" não prova que
  o kernel não ajuda.
- `ahead`: o teste do Sushi que compara os textos com e sem leitura antecipada precisa de um modelo pequeno que não vem no repositório dele, e não rodou.
  O patch muda só quais experts estão na memória. As chaves do prompt verificam a resposta em cada start.

## The two patches

[patches/sushi-2.0.0-speed.patch](patches/sushi-2.0.0-speed.patch), sobre o commit `c9c2d70d` (v2.0.0). Para compilar: `git apply`, depois `./compile.sh`.

| Braço | Variável | O que muda |
|---|---|---|
| `block` | `SUSHI_DSV41_BLOCK_VERIFY=1` | Verifica o draft sorteado como um bloco ([arXiv 2403.10444](https://arxiv.org/abs/2403.10444), algoritmo 2). A distribuição do texto continua igual à do modelo. A exceção já existe no Sushi, nos dois métodos: o número de tokens verificados pode depender de tokens posteriores do draft |
| `ahead` | `SUSHI_DSV41_WIDE_PREFETCH=1` | Em trechos de 17 a 2048 tokens do prompt, usa a entrada de uma camada para prever os experts da próxima. Lê do SSD até 192 MiB deles enquanto a GPU calcula |

**Testes do Sushi no MacBook (M5 Pro, 24 GB), 2027-01-02:** `zig build test -Dmodel=dsv41`, com e sem os patches.

- Os três testes novos passam: `block_verify`, a lista do `ahead` e o cache de experts.
- Os grupos com falha rodaram de novo, com um teste de GPU por vez, nas duas versões. O Sushi 2.0.0 sem mudanças tem 79 testes com falha neste Mac, e a
  versão com os patches tem os mesmos 79. Nenhuma falha é só dos patches.
- A condição "passar nos testes do Sushi" foi lida como "nenhuma falha nova", porque o original também não passa em todos.
- Mais de 500 testes não rodaram, porque precisam de modelos pequenos que não vêm no repositório.

## Approvals

| What the user approved | Date | Words of the user |
|---|---|---|
| The order: after queue 4 and before queue 5 of the other campaign | 2027-01-02 | "Velocidade antes" |
| The design and the execution: the arms, the rule, up to 10 h of the rig with no driver and no embeddings, 4.8 GB of the draft on the rig, 54 MB of Zig 0.17.1 on the MacBook, the build, its install in a new folder on the rig, commit, push and pull request | 2027-01-02 | "Aprovo, pode começar" |
| The run by a linked session on the rig | 2027-01-02 | "faça isso com um subagente claude no rig, opus 5.6 high" |
| The estimate of the turn in the summary, and queue 4 | 2027-01-02 | "sim, acrescente ao resumo e rode o teste a 128K" |
| The combination with the two distances (45 minutes), and [plan-ane.md](plan-ane.md) (up to 10 h of the rig, the patch in Sushi and its install in a new folder on the rig) | 2027-01-02 | "Sim" |

**Not approved:** `sudo`, a change in Docker, a change of slot, a pull request or a comment in the repository of Sushi.

## Execution

- **Tests compared with the standards again, just before the first run:** 2027-01-02. `cache_probe.py` and `decode_probe.py` are the speed tests of
  [Tests of the rig](../../docs/rig-tests.md); the differences are in "Measures".
- **Who runs it:** a linked session on the rig. The MacBook writes the patches and the build, because the rig must not compile during a measurement.
- **Before the first queue:** the session of deepseek-1214-sushi-2026-12 releases its hold, then `rig hold deepseek-1214-sushi-speed-2027-01`. Stop the
  embedding service: the campaign measures speed.
- **The draft files** (4.8 GB) are downloaded only when no test runs.
- **After `rig pause`:** a speed test cannot go on, so the command waits for the end of the line.
- **`--live-text`:** no, because the campaign measures speed.
- **`mem100` saiu depois do smoke, em 2027-01-02:** o swap cresceu 0,53 GB em um start, e o limite da regra é 0,5 GB. A memória wired chegou a
  108,67 GB, com 5,0 GB livres. O turno a 128K e a escrita não foram medidos, a fila 1 não tem o braço, e a combinação também não.
- **Stop before the end when:** the same line fails twice, swap grows by more than 2 GB, wired memory goes over 118 GB, or the 10 h end.
- **After the last queue, with any result:** tell the session of deepseek-1214-sushi-2026-12, `rig release deepseek-1214-sushi-speed-2027-01`, and let it
  hold the rig again. Do not load the driver between the two. Start the embedding service before the release, as that session asked on 2027-01-02.

## Tasks

- [x] **1. Scripts and queues**, tested without the rig
- [x] **2. Smoke** and queue 1
- [x] **3. Patches** and the build, then queue 2
- [x] **4. Combination**, queue 3: não rodou, porque só um braço passou (`cp16`). Ver [results/summary.md](results/summary.md)
- [x] **5. Close:** `results/summary.md`, the weights and `campaign.py close`
- [x] **6. Queue 4:** the agent turn of `index` and `rows`: nenhum dos dois passa ([resultado](results/summary.md#queue-4-the-two-kernel-settings-in-the-agent-turn))
- [x] **7. Queue 5:** the combination: 16K com leitura antecipada passa, 8K falha ([resultado](results/summary.md#queue-5-closer-restore-points-with-the-read-ahead))
- [ ] **8.** Close again after plan-ane.md
