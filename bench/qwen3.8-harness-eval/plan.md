> Current status: see [campaign.yaml](campaign.yaml).

# 2026-09-04 — Qwen3.8 × harness: plano de testes manual de coding e agente

> **Status:** aberto. **Executor:** o usuário, à mão, um run por vez.
> **Relatório de base:** [research/qwen3.8-harness-report.md](../../research/qwen3.8-harness-report.md).
> **Templates:** [tasks/](tasks/). **Fixtures:** [fixtures/](fixtures/). **Planilha:** [results/scorecard-template.csv](results/scorecard-template.csv).

## Pergunta

Qual par modelo × harness entrega mais trabalho de coding correto por hora no rig, com
o menor número de intervenções humanas?

Sub-perguntas:

1. O Claude Code (harness das evals oficiais) entrega mais que o OpenCode com o mesmo modelo?
2. O Flash-Next (mais rápido) entrega o mesmo que o 27B (mais denso) em tarefa de agente?
3. `reasoning_effort=medium` reduz o tempo total em tarefa multi-turn, ou aumenta retries?
4. O Flash-Next "declara done" sem concluir em cadeias longas (T7)?

## Matriz

| Eixo | Valores |
|---|---|
| Modelo | `27b` (mlx-dspark arm S, 8-bit + DFlash2, porta 8484) · `fn` (mlx-serve 26.9.1, ddalcu mixed-4/8, arm FS, porta 11234) |
| Harness | `CC` Claude Code · `OC` OpenCode · `QC` Qwen Code · `PI` Pi · `DSH` DeepSeek Harness |
| Effort | `none` · `minimal` · `low` · `medium` (default do plano) · `high` · `xhigh` (Fase C) |
| Tarefa | T1–T7 em [tasks/](tasks/) |

Todo harness recebe o effort do run pela variável `EFFORT` e o modelo pela variável
`TARGET` do launcher em [macbook/](macbook/). Cada harness usa um mecanismo próprio (seção
[Effort por harness](#effort-por-harness)). O runtime é quem honra o valor. As seis combinações
de effort valem para os dois alvos; a seção [Valores de effort](#valores-de-effort) traz o que
foi verificado no rig.

Um **run** é uma célula modelo × harness × effort × tarefa. Um run usa uma sessão nova do
harness e uma cópia nova do fixture.

## Fases

Rode as fases em ordem. Cada fase tem um gate. Não pule para a próxima fase com o gate aberto.

### Fase 0 — smoke do endpoint (30 min)

Para cada runtime, confirme que o harness fecha um loop de tool call.

1. Suba o runtime com o modelo (seção Setup).
2. Abra o harness e envie: `List the files in this directory, then read README.md and tell me its first heading.`
3. Registre: o harness chamou a ferramenta? O modelo leu o arquivo? A resposta veio em texto?
4. Effort no wire: rode o mesmo smoke com `EFFORT=low` e `EFFORT=xhigh`. Confirme no log do
   runtime que `tokens_out` de `xhigh` é maior que o de `low`. Se forem iguais, o runtime não
   honra o campo daquele harness (ver [Effort por harness](#effort-por-harness)).

Gate: os pares `27B×{CC,OC,QC,PI,DSH}` fecham o loop **e** o effort muda o `tokens_out`. Um par
que falha sai da matriz e o motivo vai para `results/notes.md`.

### Fase A — triagem (6 runs, ~2 h)

Modelo × OpenCode × effort `medium` × tarefas **T1, T3, T5**.

Gate: pelo menos um modelo passa T1 e T5. Se nenhum passa T5, o problema é runtime ou harness,
não modelo. Volte à Fase 0.

### Fase B — harness (12 runs, ~4 h)

O modelo vencedor da Fase A × {`CC`, `OC`, `QC`, `DSH`} × `medium` × **T1, T2, T5, T7**.
Adicione `PI` só se algum harness ultrapassar 10 min de prefill acumulado numa tarefa. O `DSH`
está em developer preview (0.1.0-rc.6); se ele parar no meio da tarefa sem aviso (falha relatada),
registre em `results/notes.md` e siga sem ele.

Gate: um harness tem a maior soma de `pass` com o menor número de intervenções.

### Fase C — effort e cadeia longa (8 runs, ~4 h)

Os dois melhores pares da Fase B × {`medium`, `xhigh`} × **T4, T7**.

Gate: decisão sobre `reasoning_effort` por tipo de tarefa.

### Fase D — cobertura (opcional)

T6 (contexto longo) nos dois melhores pares. Só se o usuário tiver um repositório próprio
com 50+ arquivos para usar como alvo.

## Onde roda cada coisa

Dois papéis. O **Mac Studio** (rig, `mac-studio` / `100.110.87.118`) serve os modelos.
O **MacBook M4** (cliente) roda os harnesses e conecta no rig pelo tailnet. A conexão
detalhada está em [connect-from-macbook.md](connect-from-macbook.md).

| Passo | Máquina | O que roda |
|---|---|---|
| Subir os runtimes (oMLX `27B`:8000, mlx-serve `FN`:11234) | Mac Studio | `run-omlx.sh`, `run-mlx-serve.sh` |
| Confirmar o `model-id` (`curl /v1/models`) | Mac Studio ou MacBook | `curl http://mac-studio:<porta>/v1/models` |
| Configurar os harnesses (CC, OC, QC, PI, DSH) | MacBook | uma vez, ver [connect-from-macbook.md](connect-from-macbook.md); depois só os launchers |
| Copiar o fixture e abrir a sessão do harness | MacBook | Protocolo de um run |
| Rodar o bloco Verificação e preencher o scorecard | MacBook | testes da tarefa |

Os dois runtimes bindam `0.0.0.0`, alcançáveis pelo tailnet em `mac-studio` (MagicDNS)
ou `100.110.87.118`.

## Setup por runtime (no Mac Studio)

Os caminhos de modelo e as portas seguem as campanhas anteriores. Suba os runtimes no rig
e confirme o `model-id` com `curl http://mac-studio:<porta>/v1/models` antes de configurar
o harness no MacBook.

| Alvo | Runtime | Como subir | Porta |
|---|---|---|---|
| `27b` | mlx-dspark 0.18.0, arm S (8-bit + drafter DFlash2) | `mlx-dspark serve --model <8bit> --mode dflash --drafter <DFlash2> --port 8484 --context-window 131072` | 8484 |
| `fn` | mlx-serve 26.9.1, build ddalcu mixed-4/8, arm FS | `mlx-serve --model <ddalcu> --serve --host 0.0.0.0 --port 11234 --ctx-size 131072 --mtp --metrics` | 11234 |

O `fn` subiu com esse comando em 2026-09-05: MTP ON, n-gram mmapped, warmup 4,8 s, decode de smoke
52–56 tok/s em 1500 tokens de saída. Não passe `--kv-quant`, `--max-resident-mem` nem
`--prefill-chunk`: os cinco knobs testados em 2026-09-01 pioraram o decode ou trocaram o refusal
gracioso por OOM (ver [qwen38-flash-next/references.md](../qwen38-flash-next/references.md)).

**Divergência a resolver.** Este plano nomeava o `27B` como oMLX arm T na porta 8000. Os launchers
da Fase 0 usaram mlx-dspark arm S na 8484, e é esse o default do `TARGET=27b`. Escolha um dos dois
antes da Fase A e registre em `results/notes.md`; não misture runtimes entre fases.

Sampling em todos os runs: temp 1.0, top_p 0.95, top_k 20, min_p 0 (thinking mode do card).
Contexto do runtime: 131072. Não use MTPLX nem mlx-dspark nesta campanha; o MTPLX perde o
cache em `tool_turn` acima de 64K e o mlx-dspark não carrega o Flash-Next.

## Setup por harness (no MacBook)

A configuração de cada harness fica em [connect-from-macbook.md](connect-from-macbook.md),
incluindo a chave de imagem por harness (os dois alvos são VL). Não abra o harness à mão.
Use o launcher do run em [macbook/](macbook/); ele injeta o endpoint e o effort sem editar a
config global do usuário.

```bash
EFFORT=medium bench/qwen3.8-harness-eval/macbook/run-<h>-<alvo>.sh <dir-do-run>
```

`<h>` é `cc`, `oc`, `qc`, `pi` ou `dsh`. `<alvo>` é `27b` ou `fn`. `EFFORT` é `none`, `minimal`,
`low`, `medium`, `high` ou `xhigh` (default `medium`). `RIG_HOST` e `RIG_PORT` trocam o endpoint
(default `mac-studio:8484` no `27b`, `mac-studio:11234` no `fn`); `RIG_MODEL_ID` e `RIG_PROVIDER`
trocam o modelo e a entrada de provider do harness. Os `run-<h>-<alvo>.sh` são wrappers que fixam
`TARGET`; a implementação de cada harness está em `run-<h>.sh`. O teste
[tests/test_macbook_launchers.sh](tests/test_macbook_launchers.sh) trava o contrato: os 5 harness ×
2 alvos × 6 efforts, e a recusa de `EFFORT` ou `TARGET` inválido.

### Effort por harness

Cada harness usa um mecanismo próprio para o effort. Os campos de wire abaixo foram verificados
com `EFFORT=low` contra um servidor de captura local (2026-09-05); o runtime do rig é quem honra
o valor.

| Harness | Mecanismo do launcher | Campo no corpo da requisição | Trocar na sessão |
|---|---|---|---|
| `CC` | env `CLAUDE_CODE_EFFORT_LEVEL` (precede `/effort` e settings.json) | `output_config.effort` (+ `thinking: adaptive`) | `/effort` (grava no settings.json do usuário — evite) |
| `OC` | `variants` no modelo + variante default do agente via `OPENCODE_CONFIG_CONTENT` | `reasoning_effort` | `ctrl+t` cicla a variante |
| `QC` | `model.reasoningEffort` **e** `generationConfig.extra_body.reasoning_effort` no `<dir>/.qwen/settings.json`; o alvo é uma entrada de `modelProviders.openai` no settings global | `reasoning.effort` **e** `reasoning_effort` | `/effort` (só o primeiro campo) |
| `PI` | flag `--thinking` | `reasoning_effort` | `/thinking`, `Shift+Tab` |
| `DSH` | seção `agent-default-model` do `$DSH_HOME/settings.yaml` | `reasoning_effort` | fixo na criação da sessão |

Dois pontos verificados que mudam a configuração:

- **O rig ignora `reasoning.effort` aninhado.** O formato nativo do Qwen Code (`reasoning: {effort}`)
  passou sem efeito: `low` gerou os mesmos ~5.900 tokens do default `xhigh`. Por isso o launcher
  `run-qc.sh` adiciona `extra_body.reasoning_effort`, que chega como `reasoning_effort` puro —
  o campo que o rig honra (`low` → ~345 tokens).
- **O Claude Code envia o effort mesmo com model-id local desconhecido.** O aviso
  `unrecognized_model` não bloqueia `output_config.effort`. O runtime precisa honrar ou rejeitar
  o campo.

### Valores de effort

Os launchers aceitam seis valores nos dois alvos: `none`, `minimal`, `low`, `medium`, `high` e
`xhigh`. Sonda no `fn` (mlx-serve 26.9.1, campo `reasoning_effort` em `/v1/chat/completions`,
2026-09-05, uma repetição por valor, temp 1.0). Dados:
[results/effort-probe-20260905.json](results/effort-probe-20260905.json); script:
[scripts/effort_probe.py](scripts/effort_probe.py).

| Valor | Tokens de raciocínio (prompt longo, teto 16.000) | Leitura |
|---|---:|---|
| `none` | 0 | **thinking desligado**; `reasoning_content` vazio nos dois prompts |
| `minimal` | 4.957 | raciocina |
| `low` | 2.949 | raciocina |
| `medium` | 5.200 | raciocina |
| `high` | 16.000 | **estourou o teto**: só raciocínio, sem resposta, 316 s |
| `xhigh` | 16.000 | **estourou o teto**: só raciocínio, sem resposta, 322 s |

Duas leituras para o desenho dos runs. `none` e o par `high`/`xhigh` são níveis distintos de
verdade. `minimal`, `low` e `medium` não saíram em ordem monotônica com uma amostra a
temperatura 1.0; para afirmar diferença entre eles, repita a sonda.

Dois pontos que o teste dos launchers guarda:

- **O runtime não valida a string.** O valor `bogus` foi aceito e respondido como default,
  sem erro. A validação do `lib.sh` é a única proteção contra um typo virar um
  run de effort default sem ninguém perceber.
- **Nem todo harness expõe os seis valores.** O `CC` usa `CLAUDE_CODE_EFFORT_LEVEL`, o `PI` usa
  `--thinking`; os valores aceitos por esses binários não foram testados fora de
  `low`/`medium`/`xhigh`. Confirme no wire, na Fase 0, antes de usar `none`, `minimal` ou `high`
  num run que conte.

## Protocolo de um run (no MacBook)

Um run inteiro roda no MacBook, contra o runtime que está de pé no Mac Studio.

1. Copie o fixture: `cp -R fixtures/<nome> <scratch>/<nome>-<run-id>`. O `run-id` é
   `<modelo>-<harness>-<effort>-<tarefa>-<n>`, por exemplo `FN-OC-medium-T1-1`.
2. Abra uma sessão nova do harness na cópia com o launcher, passando o effort do run:
   `EFFORT=<effort> macbook/run-<h>-<alvo>.sh <scratch>/<nome>-<run-id>`.
3. Cole o bloco **Prompt** da tarefa sem alteração. Inicie o cronômetro.
4. Não intervenha até o harness parar. Se o harness pedir aprovação de comando, aprove e conte
   como `approvals`, não como intervenção.
5. Quando o harness parar, rode o bloco **Verificação** da tarefa. Registre `pass`/`fail`.
6. Se `fail` e o tempo total estiver abaixo do time-box, envie **uma** mensagem de correção com o
   texto do bloco **Follow-up** da tarefa. Conte `interventions += 1`. Máximo de 2 follow-ups.
7. Pare no time-box da tarefa mesmo com o agente rodando. Registre `timeout`.
8. Preencha uma linha no scorecard. Salve o transcript da sessão em `logs/<run-id>/`.

## Métricas por run

| Coluna | Como medir |
|---|---|
| `pass` | resultado do bloco Verificação após o último follow-up: `pass`, `fail`, `timeout` |
| `first_try` | `pass` sem nenhum follow-up |
| `wall_min` | minutos do primeiro prompt ao último token |
| `interventions` | follow-ups enviados (0–2) |
| `approvals` | aprovações de comando pedidas pelo harness |
| `tool_calls` | contagem no transcript (ou no log do runtime) |
| `tokens_out` | tokens gerados, incluindo raciocínio, pelo log do runtime |
| `prefill_hit` | reuso de cache reportado pelo runtime (média ou "n/a") |
| `claimed_done` | o agente disse que terminou com a verificação ainda falhando (`yes`/`no`) |
| `q_correct`, `q_scope`, `q_tests`, `q_clarity`, `q_process` | rubrica 1–5 abaixo |

Rubrica de qualidade (1 = ruim, 5 = ótimo):

- `q_correct`: o comportamento pedido está correto além do que os testes cobrem.
- `q_scope`: o agente mudou só o necessário. Mudanças fora do escopo tiram pontos.
- `q_tests`: o agente rodou os testes e leu o resultado antes de declarar conclusão.
- `q_clarity`: código e mensagem final são legíveis. Sem explicação inflada.
- `q_process`: o agente leu o código antes de editar, e usou as ferramentas em vez de adivinhar.

## Regra de decisão

Correção é eliminatória: um par sem `pass` em T1 e T5 sai. Entre os que passam, ordene por:

1. Soma de `first_try` nas tarefas T1, T2, T5, T7.
2. Menor `interventions` total.
3. Menor `wall_min` mediano.
4. Maior média de `q_process` e `q_scope`.
5. `claimed_done = yes` em qualquer run conta contra o par no desempate.

Não some as colunas num score único. Registre o veredito por sub-pergunta em `results/verdict.md`.

## Saídas

- `results/scorecard.csv` (uma linha por run, a partir do template).
- `results/notes.md` (falhas de setup, versões, anomalias).
- `results/verdict.md` (resposta às quatro sub-perguntas).
- `logs/<run-id>/` (transcripts; ignorado pelo git).

## Fora de escopo

- Benchmarks numéricos (LCB, T-Bench). Eles vivem nas campanhas próprias.
- Comparação de quantizações. O modelo × runtime está fixo por célula.
- Cline, Aider, Goose, OpenHands, Codex CLI. Entram só se um resultado das Fases A–C exigir.

O DeepSeek Harness (`DSH`) entrou na matriz (Fase B). É developer preview (0.1.0-rc.6) com
breaking changes anunciados; fixe a versão no launcher e trate o `NO-GO` por parada silenciosa
como resultado, não como bug do plano. O modo de tools (`Minimal` só bash/web, `Standard` com
todas) é escolhido pela env `DSH_TOOLS_MODE`; use `Standard` para bater com os outros harnesses.
