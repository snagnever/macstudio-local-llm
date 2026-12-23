> Current status: see [campaign.yaml](campaign.yaml).

# NemoChonk-Nano contra o Flash-Next Swift 1.5 em testes difíceis — plano (2026-12-23)

**Pergunta:** em qual trabalho o NemoChonk-Nano, no effort `high`, entrega mais qualidade que o driver do rig?

**Origem:** pedido do usuário de 23/12. Nada rodou e nada foi baixado. Os scripts ainda não existem.

## Por que outra campanha

A [nemochonk-omlx-2026-12](../nemochonk-omlx-2026-12/results/summary.md) terminou em empate: 236 de 264 para o `nch` e 236 para o `t8k`. A bateria está saturada. Os três braços acertam juntos 224 questões e erram juntos 18. Só 22 questões separam os modelos.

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

## Braços

| braço | modelo | pack | runtime | effort | sampling |
|---|---|---|---|---|---|
| `nch` | NemoChonk-Nano | `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e9` | oMLX 0.8.8, porta 8000 | `high` | temp 1.0, top_p 1.0, top_k 0, min_p 0.005 |
| `t8k` | Flash-Next Swift 1.5 | `IQ4_XS` com a tabela n-gram em Q8_0 | Splash 1.8.2, porta 8585 | `xhigh` | o do driver |
| variante | a vencedora da [nemochonk-variants-2026-12](../nemochonk-variants-2026-12/plan.md) | — | oMLX 0.8.8 | `high` | igual ao `nch` |

- Os dois modelos usam contexto de 262144 e uma requisição por vez.
- O `nch` usa `high`, porque o `max` gastou 2,5× o thinking e não acertou mais na bateria.
- A variante entra só no teste 1. A bateria saturada pode esconder a perda de um ajuste fino.

## Testes

A ordem vai do mais barato por informação ao mais caro. Os tempos são estimativas.

| # | teste | o que mede | braços | tempo |
|---|---|---|---|---:|
| 0 | template de chat contra o `mistral_common` | se o oMLX monta o prompt certo com tools | `nch` | 1 a 2 h |
| 1 | Aider Polyglot, 225 tarefas | edição de código em 6 linguagens | `nch`, `t8k` e a variante | 8 a 15 h por braço |
| 2 | 12 bugs e refactors dos repositórios do usuário, 3 repetições, no Claude Code | trabalho real: solução e disciplina de escopo | `nch`, `t8k` | 12 h no total |
| 3 | AA-Omniscience público (600 perguntas) e 60 perguntas próprias | alucinação | `nch`, `t8k` | 3 a 5 h por braço |
| 4 | 6 tarefas do teste 2 com 120K e 200K tokens de histórico, 2 repetições | qualidade em sessão longa | `nch`, `t8k` | 10 h no total |
| 5 | Terminal-Bench 2.1, 89 tarefas | agente no terminal | `nch` | 30 h |

Os testes 0 a 4 somam 2 a 3 dias de rig com dois braços. O teste 5 é opcional.

### Teste 0: template

Renderizar as mesmas conversas com o template do pack e com o `mistral_common`, e comparar os IDs dos tokens. Os casos são: uma tool call, duas tool calls em paralelo, resultado de tool com erro, thinking de turnos anteriores e system prompt longo.

**Gate:** uma diferença de tokens que não seja só de espaço para a campanha. Os outros testes mediriam o servidor, não o modelo.

### Teste 1: Aider Polyglot

- Dataset `aider-polyglot` 1.0 do registro do harbor, 225 tarefas, uma tentativa por tarefa.
- Agente `terminus-2`, `-n 1`, com base no `run-tbench.sh` da [qwen4-kvark-tbench](../qwen4-kvark-tbench-2026-12/plan.md).
- Timeout do agente em 3,0×. O NemoChonk é mais lento, e um timeout curto mediria velocidade. Os timeouts são contados à parte.
- **Smoke antes:** uma tarefa por linguagem. Ele confere se as imagens rodam no Docker do rig, que é arm64 e emula amd64. Isso não foi verificado.
- As notas não são comparáveis com as publicadas, que usam o próprio Aider e duas tentativas.

### Teste 2: repositórios do usuário

- 12 tarefas de commits reais: 8 bugs e 4 refactors. Cada tarefa parte do commit anterior à correção.
- Um teste oculto decide se a tarefa passou. O modelo não vê esse teste.
- Medidas automáticas: arquivos alterados fora da lista esperada, código sem uso, buscas antes da primeira edição, tokens e tempo.
- A leitura dos diffs é cega: o arquivo não diz qual modelo o escreveu.
- **Falta:** o usuário escolhe os repositórios. O código fica no rig, porque os dois modelos são locais.

### Teste 3: alucinação

- `ArtificialAnalysis/AA-Omniscience-Public` @ `e4883edb`, 600 perguntas, licença Apache-2.0.
- 60 perguntas próprias sobre as ferramentas do usuário: 30 sobre flags e APIs que existem e 30 sobre flags e APIs que não existem.
- Cada resposta recebe uma classe: certa, errada ou sem resposta. A medida principal é a fração de respostas erradas entre as que não estão certas.
- **Falta:** o juiz. Ele não pode ser um dos dois modelos. O usuário escolhe entre um modelo local de outra família e um modelo por API. Eu confiro 50 vereditos à mão antes de usar o resultado.

### Teste 4: sessão longa

As mesmas tarefas e os mesmos testes ocultos do teste 2. O histórico vem de sessões reais do Claude Code, igual para os dois modelos, cortado em 120K e 200K tokens. A comparação é contra o próprio modelo no teste 2, para medir quanto cada um perde.

### Teste 5: Terminal-Bench 2.1

Roda só se os testes 1 e 2 deixarem dúvida sobre o papel do modelo. O Swift 1.5 já tem [57 de 89](../splash-longctx-2026-10/results/etapa6-tbench21.md), medido no Splash 1.4.0. O Terminal-Bench 4.1 fica fora: ele pede até 528 h por braço, e 3 tarefas exigem GPU.

## Leitura do resultado (fixada antes da execução)

| teste | afirmo uma diferença se |
|---|---|
| 1 | McNemar exato por tarefa com p < 0,05 |
| 2 e 4 | o IC 95% da diferença, por bootstrap com a tarefa como unidade, não inclui 0 |
| 3 | McNemar exato com p < 0,05 em "errada" contra "não errada", e a taxa de acerto não cai mais de 5 pontos |
| 5 | descritivo, porque o runtime do controle é outro |

- **Poder.** Se o rig repetir a divisão publicada (34 contra 14), o teste 1 detecta a diferença em cerca de 80% dos casos. Com 60 tarefas, o valor cai para 22%. Por isso o teste usa as 225.
- **O teste 2 só detecta uma diferença grande**, porque tem 12 tarefas.

**Decisão:**

- **O NemoChonk ganha o papel de segundo modelo** nos trabalhos em que vence um teste e não perde outro teste do mesmo tipo.
- **Só empates:** o driver continua sozinho, porque é mais rápido.
- **O NemoChonk não vira o driver por esta campanha.** Ele falha na regra de velocidade.

## Execução

- **Rig:** Mac Studio M4 Max 128 GB, um modelo por vez. A fila para a porta 8585 e religa o driver no fim com `~/rig-drivers/serve-flashnext.sh`.
- Nunca apagar nem mover nada em `~/rig-drivers/`. Parar o oMLX no fim de cada fila (jundot/omlx#6895).
- Os testes 1 e 5 precisam do Docker ligado junto com o modelo. O smoke mede a memória antes da fila.
- **Parar e esperar o usuário se:** disco < 150 GB, swap Δ > 2 GB, wired > 118 GB, kernel panic, ou o driver não voltar na porta 8585.
- Todo registro tem `wall_start`, `wall_end`, `prompt_tokens` e `completion_tokens`.

## Tasks

- [ ] **Task 1:** script do teste 0 e o resultado em `results/etapa0-template.md`.
- [ ] **Task 2:** `run-polyglot.sh`, com smoke, retomada e testes.
- [ ] **Task 3:** as 12 tarefas do teste 2, com o usuário, e os testes ocultos.
- [ ] **Task 4:** as 60 perguntas próprias, o juiz e a conferência de 50 vereditos.
- [ ] **Task 5:** `decide.py` com as regras acima e testes para dados parciais.
- [ ] **Task 6:** execução na ordem 0, 1, 3, 2, 4. Commit dos resultados depois de cada teste.
- [ ] **Task 7:** `results/summary.md`, o card do modelo e o fechamento do `campaign.yaml`.
