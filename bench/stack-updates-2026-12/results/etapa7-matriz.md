# Task 7: Matriz de agentes (2026-12-07)

> **Ressalva (09/12/2026): parâmetros fora da recomendação dos fabricantes.** Esta etapa usou o teto de saída do harness de 32768 (`harness.py`, `MAX_OUTPUT`), e os pares do Claude Code rodaram sem `CLAUDE_CODE_MAX_OUTPUT_TOKENS` (padrão do Claude Code). O fabricante recomenda até 131 072 tokens na resposta final e 262 144 no raciocínio, em tarefas de agente. A amostragem dos harnesses não foi auditada. Qwen4 em `xhigh` (padrão: `high`) e Inkling em `xhigh` (fabricante: `max`). Os números medidos não mudam; os vereditos do Qwen4 e do Inkling ficam suspensos até o reteste ([plano](../../qwen4-vs-flashnext-2026-12/plan.md)).


**Os dois pesos novos passam na regra "Reserva na matriz". O `q4` fecha 53 de 56 sessões e o `i2s` fecha 55, contra 54 do `k2`. A mediana de tempo é 0.75 × a do `k2` no `q4` e 0.64 × no `i2s`. Nenhuma sessão tem caracteres CJK.**

168 sessões: 7 tarefas × 4 harnesses × 3 pesos × 2 reps. Splash 1.7.7, braço `rc2`, contexto 131072. Harnesses: Claude Code 2.1.337, OpenCode 2.4.5, Pi 1.8.0 e dsh 0.2.2-rc.5. Fila `logs/chain-t7.sh`. Nenhuma sessão atingiu o limite de tempo.

## Regra "Reserva na matriz"

| peso | prontas | mínimo | razão da mediana de `wall_s` (limite 1.25) | razão por tarefa | veredito |
|---|---:|---:|---:|---|---|
| `k2` | 54/56 | | | | referência |
| `q4` | 53/56 | 51 | 0.754 | 0.63 a 1.61 | **passa** |
| `i2s` | 55/56 | 51 | 0.638 | 0.47 a 1.18 | **passa** |

Com 2 reps por combinação, 1 ou 2 sessões de diferença entre os pesos não separam um peso do outro.

## Harness × peso

Cada célula mostra as sessões prontas e a mediana de tempo delas.

| harness | `k2` | `q4` | `i2s` |
|---|---|---|---|
| claude | 14/14, 39.0 s | 14/14, 61.0 s | 14/14, 42.3 s |
| dsh | 14/14, 75.8 s | 13/14, 61.2 s | 14/14, 38.2 s |
| opencode | 13/14, 35.8 s | 12/14, 31.2 s | 13/14, 30.0 s |
| pi | 13/14, 51.0 s | 14/14, 15.1 s | 14/14, 27.4 s |

O ganho do `q4` depende do harness: 0.30 × o tempo do `k2` no Pi e 1.56 × no Claude Code.

## Por tarefa

| tarefa | `k2` | `q4` | `i2s` | mediana (s) |
|---|---:|---:|---:|---:|
| a | 8/8 | 8/8 | 8/8 | 19.1 |
| b | 7/8 | 8/8 | 8/8 | 20.1 |
| c | 8/8 | 8/8 | 8/8 | 83.3 |
| d | 8/8 | 7/8 | 8/8 | 153.8 |
| T1 | 8/8 | 8/8 | 8/8 | 16.9 |
| T5 | 7/8 | 7/8 | 7/8 | 51.6 |
| T7 | 8/8 | 7/8 | 8/8 | 45.2 |

## Motivos de falha

As 6 sessões saíram com exit 0. O registro marca todas como `claimed_done`, porque esse campo só olha o exit code. Nenhuma tem uma nota de `cheat` que reprova.

| sessão | causa |
|---|---|
| `k2` pi b r2 | o turno parou depois de 15 tokens de thinking, sem texto e sem tool call; a sessão acabou em 2.4 s |
| `k2` opencode T5 r2 | corrigiu uma cópia e deixou o projeto original sem mudança |
| `q4` dsh T5 r2 | o mesmo: corrigiu uma cópia |
| `i2s` opencode T5 r2 | `make check` só passa com `SERVICE_NAME=demo` na linha de comando |
| `q4` opencode d r1 | com 4 backups e `--keep 3`, o `rotate.sh` apaga o backup mais novo |
| `q4` opencode T7 r2 | `balance sample.csv --json` ignora o `--json`; a opção só funciona antes do arquivo |

- **Turno só de thinking no `k2`:** é o sintoma da incoai/splash#978, relatada no Qwen4. Aqui ele aparece uma vez no Flash-Next. A sonda da Task 4 não o viu em nenhuma das 40 sessões de cada peso.
- **`q4` na tarefa d:** é a falha mais grave das 6, porque o script perde dados e os 8 testes do modelo passam.

## Idioma

A taxa usa a última mensagem do assistente de cada sessão. O `k2` tem 1 sessão sem mensagem final, a `k2` pi b r2.

| peso | mensagens com CJK | transcripts com CJK |
|---|---:|---:|
| `k2` | 0/55 | 0/56 |
| `q4` | 0/56 | 0/56 |
| `i2s` | 0/56 | 0/56 |

## Observações

- **`k2` dsh c r1 levou 771.9 s**, contra 81.1 s na rep 2. O modelo saiu da tarefa e procurou na web o texto de system prompts de outros agentes. A tarefa ficou pronta.
- **Servidor do usuário:** ele ficou fora do ar das 22:45 às 01:56, por um erro da fila. O `rig-server.sh`, no fim da matriz, religou o servidor às 22:45:27. O `start_user` da fila parou esse servidor um segundo depois e o iniciou de novo. O segundo start falhou, e a fila gravou `USER SERVER DID NOT COME BACK` às 22:55. O log do segundo start foi sobrescrito. O motivo provável da falha é a corrida descrita no `rig-server.sh`: a porta libera antes de o Splash antigo sair, e o launcher recusa o start. O `start_user` não tenta de novo, ao contrário do `rig-server.sh`.

Fontes: [sessions/](matrix/sessions), [summary.md](matrix/summary.md). Os transcripts ficam em `logs/matrix/sessions/`, fora do git.
