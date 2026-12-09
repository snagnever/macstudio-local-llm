# Atualizações de stack 2026-12 — resumo da campanha (2026-12-06 a 08)

**O launcher do Splash no rig passa para a 1.7.7, e o Flash-Next `k2` continua como driver. Nenhum dos dois pesos novos vira candidato a driver nem a segundo modelo (vereditos do Qwen4 e do Inkling suspensos até o reteste, ver a ressalva abaixo).** O Qwen4-35B-A3B tem quase a metade do `T_turno` do `k2`, mas falha em "Tool calls" e em "Idioma". O Swift-Inkling-2-Mini fecha as sessões de agente mais rápido que o `k2`, mas falha em "Velocidade" em contexto longo e deixa uma tarefa do Claude Code sem cumprir.

Pesos: `k2` = Swift 1.5 Flash-Next `IQ4_XS`, `q4` = Qwen4-35B-A3B `UD-Q4_K_M`, `i2s` = Swift-Inkling-2-Mini `Q4_K_M`. Braços: `k2h` = `k2` na 1.6.1; `k2j`, `q4j` e `i2sj` rodam na 1.7.7. Regras: [plan.md](../plan.md#regras-de-decisão).

> **Ressalva (09/12/2026): parâmetros fora da recomendação dos fabricantes.** A campanha não rodou os modelos com os parâmetros que os fabricantes recomendam. Os vereditos do Qwen4 e do Inkling abaixo ficam **suspensos até o reteste** ([bench/qwen4-vs-flashnext-2026-12/plan.md](../../qwen4-vs-flashnext-2026-12/plan.md), aprovada em 09/12/2026, Qwen4 em Q6/Q8 no Splash 1.7.8). O reteste em curso cobre só o Qwen4; o Inkling com esforço `max` não tem reteste marcado. Os números medidos não mudam. Recomendação dos fabricantes (conferida em 09/12/2026): thinking com temperature 1.0, top_p 0.95, top_k 20, min_p 0, presence_penalty 0 e repetition_penalty 1.0; saída de até 131 072 tokens na resposta final e 262 144 no raciocínio, em tarefas de agente.
>
> 1. A sonda de tool calls limitou cada turno a `--max-tokens 2048`, em todos os braços. As falhas "turno cortado sem tool" foram cortes em 2048 (`k2j` 5, `q4j` 8, `i2sj` 5 no `fp1`). A única falha do `q4j` no `fp0` (s13) também foi um corte em 2048.
> 2. O perfil `fp1` (`frequency_penalty` 1) está fora da recomendação de todos os fabricantes, mas as regras "Tool calls" e "Idioma" o usaram. O NO-GO do Qwen4 vem dessas duas regras: 7/20 contra 12/20 do `k2j` no `fp1`, e CJK só no `fp1`. No `fp0` (dentro da recomendação) o Qwen4 fez 19/20 contra 20/20 do `k2j`, o que passa na regra da própria campanha (≥ `k2j` − 1), e não misturou idioma.
> 3. O Qwen4 rodou com esforço `xhigh`; o padrão do fabricante é `high`. O Inkling rodou com `xhigh`; o fabricante diz `max`.
> 4. A bateria de qualidade enviou `max_tokens` 65536. Respostas cortadas por tamanho: `q4j` GPQA 4 de 50 (passada 1) e 1 de 50 (passada 2), LiveCodeBench 1 e 2; `i2sj` GPQA 3, HumanEval 1, LiveCodeBench 2. Resposta cortada conta como errada, então a qualidade do Qwen4 e do Inkling pode estar baixa em até essas questões.
> 5. A matriz de agentes usou o teto de saída do harness de 32768 (`harness.py`, `MAX_OUTPUT`), e os pares do Claude Code rodaram sem `CLAUDE_CODE_MAX_OUTPUT_TOKENS` (padrão do Claude Code). A amostragem dos harnesses não foi auditada.
> 6. A sonda de contexto longo usou `max-tokens` 4096. Todos os braços fizeram 16/16, então isso não muda veredito.

## Respostas

| # | pergunta | resposta | fonte |
|---|---|---|---|
| 1 | O Splash 1.7.7 traz de volta algum bug, ou fica mais lento que a 1.6.1 no `k2`? | **Não.** `T_turno` 1.017 × a 32K e 1.000 × a 256K. O pior stream de duas sessões de 256K cai para 0.86 ×. O prefill por turno de tool cai de 112 para 57 tokens na mediana. Com `frequency_penalty` 1, o `k2` acerta 12 de 20 sessões de tool call, contra 16 na 1.6.1 e 11 na 1.5.0; a amostra não separa piora de ruído. | [etapa2](etapa2-splash.md) |
| 2 | Os harnesses do rig estão nas versões novas? | **Sim.** Claude Code 2.1.337, OpenCode 2.4.5, Pi 1.8.0 e `dsh` 0.2.2-rc.5. | [etapa0](etapa0-preflight.md), [smoke](etapa1-smoke-harness.md) |
| 3 | O Qwen4-35B-A3B entrega como o `k2`? | **Não, pelas regras (veredito suspenso até o reteste).** Passa em 5 das 7. | tabela abaixo |
| 4 | O Swift-Inkling-2-Mini entrega como o `k2`? | **Não, pelas regras (veredito suspenso até o reteste).** Passa em 5 das 7. | tabela abaixo |

## Regras dos pesos novos

| regra | `q4j` | `i2sj` | fonte |
|---|---|---|---|
| Velocidade (`T_turno` contra o `k2j`, 128K e 256K) | **passa** (0.53 e 0.57) | **falha** (1.33 e 1.87) | [etapa3](etapa3-velocidade.md) |
| Tool calls (sessões certas, `fp0` e `fp1`; `k2j` 20 e 12) | **falha** (19 e 7) | **passa** (20 e 13) | [etapa4](etapa4-toolcall-longctx.md) |
| Contexto longo | **passa** (16/16) | **passa** (16/16) | [etapa4](etapa4-toolcall-longctx.md) |
| Qualidade | **passa**, com ressalva | **passa**, com ressalva | [etapa5](etapa5-qualidade.md) |
| Idioma (textos com CJK; `k2` 0) | **falha** (8 de 372) | **passa** (0 de 372) | abaixo |
| Claude Code (tarefas; wall do par, `rc2` e `rc2s`) | **passa** (12/12; 1.05 e 1.20) | **falha** (11/12; 0.65 e 0.74) | [etapa6](etapa6-claude-code.md) |
| Reserva na matriz (prontas; tempo; `k2` 54/56) | **passa** (53/56; 0.75) | **passa** (55/56; 0.64) | [etapa7](etapa7-matriz.md) |
| **Candidato a driver** | **não** (suspenso até o reteste) | **não** (suspenso até o reteste) | |
| **Candidato a segundo modelo** | **não**, falha em "Tool calls" e em "Idioma" (suspenso até o reteste) | **não**, falha em "Claude Code" além de "Velocidade" (suspenso até o reteste) | |

- **Ressalva da "Qualidade":** o `q4j` só fica na margem na segunda passada de gpqa e livecodebench. O `i2sj` só passa no humaneval com os imports do enunciado. Com o critério mais duro, os dois reprovam, e os vereditos de candidato não mudam.
- **Idioma:** a conta soma as sondas de tool call (40), a primeira passada da bateria (264), os pares do Claude Code (12) e a matriz (56). Os 8 textos do `q4j` são todos do `fp1`, com `frequency_penalty` 1. Contando só o texto da resposta, são 4 de 372 (1.08%), ainda acima do limite de 1%. O `k2` tem 371 textos, porque 1 sessão da matriz não tem mensagem final.
- **Peso do `fp1` no `q4j`:** as duas falhas dele vêm das sondas com `frequency_penalty` 1, um valor que o card do Flash-Next manda não usar nos clientes. Sem a penalidade, ele acerta 19 de 20 sessões e não mistura idioma.
- **Peso de uma sessão no `i2sj`:** a falha em "Claude Code" é 1 de 12 tarefas, com 3 pares por perfil.

## Números de uso

| medida | `k2j` | `q4j` | `i2sj` |
|---|---:|---:|---:|
| `T_turno` a 32K / 128K / 256K | 5.9 / 6.1 / 6.1 s | 3.4 / 3.2 / 3.5 s | 5.5 / 8.1 / 11.4 s |
| decode a 32K / 128K / 256K (tok/s) | 114 / 112 / 113 | 196 / 217 / 193 | 118 / 86 / 64 |
| primeiro prompt de 256K | 338 s | 171 s | 471 s |
| wired peak a 256K | 83.3 GB | 34.0 GB | 31.9 GB |
| par do Claude Code, `rc2` / `rc2s` | 365 / 553 s | 384 / 663 s | 237 / 411 s |
| tokens de saída por par, `rc2` / `rc2s` | 32 500 / 47 513 | 64 327 / 116 939 | 21 442 / 31 504 |

## Achados fora das regras

- **Turno só de thinking no Flash-Next:** 1 das 56 sessões do `k2` na matriz parou depois de 15 tokens de thinking, sem tool call. É o sintoma da incoai/splash#978, relatada no Qwen4.
- **`q4`, tarefa d no OpenCode:** o script corrigido apaga o backup mais novo em vez do mais antigo, e os testes do modelo passam.
- **Cache do `q4j`:** 1 de 14 perguntas de contexto longo refez o prefill inteiro (118 642 tokens, 76 s).

## O que não rodou

- **Terminal-Bench 2.1:** fora da fila. O plano o reserva para um candidato a driver.
- **Inkling-2-Mini base:** fora da fila. A economia de thinking do Swift contra a base não foi medida.
- **Bateria de qualidade e carga de 4 h do `k2` na 1.7.7:** fora do escopo pedido. A referência de qualidade é o `k2h` na 1.6.1.
- **Perfil `512k` do launcher na 1.7.7:** não foi medido. O `1m` rodou depois, em 08/12, e passa: 7.1 s contra 7.2 s da 1.6.1 ([etapa9](etapa9-1m.md)).
- **Harnesses do MacBook:** ficam com o usuário.

## Desvios do plano

- **Drafts:** o Splash escolhe o draft certo, mas não o resolve com `--offline`. Os braços `q4` e `i2s` fixam `--draft-model` e `--draft-revision`.
- **Claude Code no rig:** o binário do cask 2.1.337 travava no exec. A campanha usa uma cópia do mesmo arquivo ([etapa1](etapa1-smoke.md#claude-code-21337-step-6)).
- **OpenCode 2.4.5:** recusa `--pure`. O adaptador passa `--standalone`.
- **Idioma na Task 3:** o `cache_probe` não guarda o texto das respostas certas. A regra usa as outras sondas.
- **Task 5:** gpqa e livecodebench do `q4j` e humaneval do `i2sj` rodaram duas vezes, depois da matriz.
- **Contrato e restart na 1.7.7:** a C7 do `api_contract.py` e o `engine_restart.py` dão `pass: false`, e o plano conta isso como bug. A campanha não contou: a C7 falha igual na 1.6.1, e a 1.7.7 refaz o pedido dentro do servidor em vez de devolver 503 ([etapa2](etapa2-splash.md#step-1-contrato-e-restart)).
- **Servidor do usuário:** ele ficou fora do ar das 22:45 de 07/12 às 01:56 de 08/12, por um erro da fila da Task 7 ([etapa7](etapa7-matriz.md#observações)). Na manhã de 08/12, a porta 8585 responde `ok` com a 1.7.7 e lista o `k2`.
- **Condições de parada:** a falha do servidor era uma delas. As filas das Tasks 3 a 7 e das repetições já estavam agendadas, e nenhuma conferia as condições antes de começar. Por isso a campanha não parou.
