> Current status: see [campaign.yaml](campaign.yaml).

# NemoChonk-Nano contra o Flash-Next Swift 1.5 em testes difíceis — plano (2026-12-23)

**Pergunta:** em qual trabalho o NemoChonk-Nano, no effort `high`, entrega mais qualidade que o driver do rig?

**Origem:** pedido do usuário de 23/12. Nada rodou e nada foi baixado. Os scripts ainda não existem.

## Por que outra campanha

A [nemochonk-omlx-2026-12](../nemochonk-omlx-2026-12/results/summary.md) terminou em empate: 236 de 264 para o `nch` e 236 para o `t8k`. Com os avaliadores corrigidos em 23/12, as notas são 254 e 252, e o empate continua. A bateria está saturada. Os três braços acertam juntos 224 questões e erram juntos 18. Só 22 questões separam os modelos, na contagem antiga.

O NemoChonk já perde em velocidade: o turno de agente leva 1,28× o tempo do driver a 128K e 1,42× a 256K, medido no `ncx`. Ele só ganha um papel no rig se for melhor em algum trabalho.

**Números de terceiros.** Todos comparam com o Flash-Next **base**. Eu não achei comparação direta com o Swift 1.5.

| Medida | NemoChonk | Flash-Next base |
|---|---:|---:|
| Intelligence Index v5.0.2 | 35,6 | 28,2 |
| Terminal-Bench 4.1 | 32,8 | 24,2 |
| FrontierCode 2.0 | 28,2 | 27,1 |
| Não alucinação (AA-Omniscience) | 82,4 | 53,2 |
| Acerto (AA-Omniscience) | 19,7 | 23,5 |
| Aider Polyglot, 225 tarefas | 168 | 191 |
| LiveCodeBench difícil, 80 questões | 71 | 67 |

Nos números da Artificial Analysis, o NemoChonk usa effort `max`. No Aider Polyglot, 34 tarefas passam só no Flash-Next e 14 só no NemoChonk (p = 0,0055).

**Hipóteses:** o NemoChonk alucina menos; o driver edita código melhor em tarefas curtas; o comportamento em repositórios reais e em sessões longas está em aberto.

## Escopo reduzido em 26/12, com o sim do usuário, antes de qualquer run

- **Motivo.** O NemoChonk já tem três slots oficiais desde 25/12. A pergunta que resta é em qual trabalho usá-lo.
- **Espera.** A campanha começa depois da [benchmark-standard-2026-12](../benchmark-standard-2026-12/plan.md), que escolhe os benchmarks não saturados e já mede o driver neles.
- **Ficam:** o template (teste 0), os benchmarks aprovados (teste 1) e a alucinação (teste 2).

| saiu | motivo |
|---|---|
| Aider Polyglot, 225 tarefas | 8 a 15 h por braço. O número publicado já mostra o NemoChonk atrás do Flash-Next base (p = 0,0055) |
| 12 tarefas dos repositórios do usuário | Só detecta uma diferença grande, e depende de 12 tarefas e testes ocultos escritos à mão |
| Sessão longa de 120K e 200K | Depende das 12 tarefas acima |
| Terminal-Bench 2.1, 89 tarefas | 30 h, só descritivo, porque o runtime do controle é outro |

## Braços

| braço | modelo | pack | runtime | effort | sampling |
|---|---|---|---|---|---|
| NemoChonk base (`nch`), slot 0/o | NemoChonk-Nano | `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e9` | oMLX 0.8.8, porta 8000 | `high` | temp 1.0, top_p 1.0, top_k 0, min_p 0.005 |
| Flash-Next Swift 1.5 (`t8k`), o driver | Flash-Next Swift 1.5 | `IQ4_XS` com a tabela n-gram em Q8_0 | Splash 1.8.2, porta 8585 | `xhigh` | o do driver |

- Os dois modelos usam contexto de 262144 e uma requisição por vez.
- O `nch` usa `high`, porque o `max` gastou 2,5× o thinking e não acertou mais na bateria.

## Testes

| # | teste | o que mede | braços | tempo |
|---|---|---|---|---:|
| 0 | template de chat contra o `mistral_common` | se o oMLX monta o prompt certo com tools | `nch` | 1 a 2 h |
| 1 | os benchmarks que a `benchmark-standard-2026-12` aprovar como padrão | tool calls e código difícil | `nch`; o `t8k` já tem a nota | no máximo 8 h por benchmark, pela regra "Custo" de lá |
| 2 | AA-Omniscience público (600 perguntas) e 60 perguntas próprias | alucinação | `nch`, `t8k` | 3 a 5 h por braço |

### Teste 0: template

Renderizar as mesmas conversas com o template do pack e com o `mistral_common`, e comparar os IDs dos tokens. Os casos são: uma tool call, duas tool calls em paralelo, resultado de tool com erro, thinking de turnos anteriores e system prompt longo.

**Gate:** uma diferença de tokens que não seja só de espaço para a campanha. Os outros testes mediriam o servidor, não o modelo.

### Teste 1: benchmarks padrão

- Os mesmos itens, a mesma versão e o mesmo avaliador do run do `t8k`. A lista é a `lcb-hard-100` ([nomes e cobertura](../../docs/standard-benchmarks.md#the-names-of-the-livecodebench-lists)).
- Se o driver mudar de versão do Splash antes deste teste, o `t8k` roda de novo, para o controle ter o mesmo runtime.
- **Se nenhum benchmark for aprovado como padrão,** parar e decidir com o usuário. Não voltar à bateria de 264 questões, que está saturada.

### Teste 2: alucinação

- `ArtificialAnalysis/AA-Omniscience-Public` @ `e4883edb`, 600 perguntas, licença Apache-2.0.
- 60 perguntas próprias sobre as ferramentas do usuário: 30 sobre flags e APIs que existem e 30 sobre flags e APIs que não existem.
- Cada resposta recebe uma classe: certa, errada ou sem resposta. A medida principal é a fração de respostas erradas entre as que não estão certas.
- **Falta:** o juiz. Ele não pode ser um dos dois modelos. O usuário escolhe entre um modelo local de outra família e um modelo por API. Eu confiro 50 vereditos à mão antes de usar o resultado.

## Leitura do resultado (fixada antes da execução)

| teste | afirmo uma diferença se |
|---|---|
| 1 | McNemar exato por item com p < 0,05, em cada benchmark |
| 2 | McNemar exato com p < 0,05 em "errada" contra "não errada", e a taxa de acerto não cai mais de 5 pontos |

**Decisão:**

- **O NemoChonk é recomendado** nos trabalhos em que vence um teste e não perde outro teste do mesmo tipo.
- **Só empates:** o driver é a recomendação em todos os trabalhos, porque é mais rápido. Os slots do NemoChonk não mudam sem decisão do usuário.
- **O NemoChonk não vira o driver por esta campanha.** Ele falha na regra de velocidade.

## Execução

- **Rig:** Mac Studio M4 Max 128 GB, um modelo por vez. A fila para a porta 8585 e religa o driver no fim com `~/rig-drivers/serve-flashnext.sh`.
- Nunca apagar nem mover nada em `~/rig-drivers/`. Parar o oMLX no fim de cada fila (jundot/omlx#6895).
- **Parar e esperar o usuário se:** disco < 150 GB, swap Δ > 2 GB, wired > 118 GB, kernel panic, ou o driver não voltar na porta 8585.
- Todo registro tem `wall_start`, `wall_end`, `prompt_tokens` e `completion_tokens`.

## Tasks

- [ ] **Task 1:** script do teste 0 e o resultado em `results/etapa0-template.md`.
- [ ] **Task 2:** os comandos do teste 1 para o oMLX, com as ferramentas que a `benchmark-standard-2026-12` deixar em `tools/`.
- [ ] **Task 3:** as 60 perguntas próprias, o juiz e a conferência de 50 vereditos.
- [ ] **Task 4:** `decide.py` com as regras acima e testes para dados parciais.
- [ ] **Task 5:** execução na ordem 0, 1, 2. Commit dos resultados depois de cada teste.
- [ ] **Task 6:** `results/summary.md`, o card do modelo e o fechamento do `campaign.yaml`.
