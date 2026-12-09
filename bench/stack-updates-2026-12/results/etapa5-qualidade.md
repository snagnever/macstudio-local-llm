# Task 5: Qualidade (2026-12-07 e 2026-12-08)

> **Ressalva (09/12/2026): parâmetros fora da recomendação dos fabricantes.** A bateria enviou `max_tokens` 65536, e resposta cortada por tamanho conta como errada. Cortes: `q4j` GPQA 4 de 50 (passada 1) e 1 de 50 (passada 2), LiveCodeBench 1 e 2; `i2sj` GPQA 3, HumanEval 1, LiveCodeBench 2. A qualidade do Qwen4 e do Inkling pode estar baixa em até essas questões. O Qwen4 também rodou em `xhigh` (padrão do fabricante: `high`) e o Inkling em `xhigh` (o fabricante diz `max`). Os números medidos não mudam; os vereditos ficam suspensos até o reteste ([plano](../../qwen4-vs-flashnext-2026-12/plan.md)).


**Os dois pesos passam na regra "Qualidade", e nos dois casos o resultado depende de uma decisão tomada durante a execução. O `q4j` só fica na margem de gpqa e livecodebench na segunda passada. O `i2sj` só passa no humaneval com os imports do enunciado.**

Bateria de 336 questões, contexto 262144, temperatura 1.0, esforço `xhigh`, Splash 1.7.7. A referência é o `k2h` v161 da [splash161](../../splash161-2026-11/results/), com 300 de 336 na nota estrita. Filas `logs/chain-t5.sh` e `logs/chain-t5r.sh`.

## Primeira passada

| suíte | `k2h` | mínimo (G1) | `q4j` | `i2sj` |
|---|---:|---:|---:|---:|
| humaneval, nota estrita | 145/164 | 142 | 159 | **137** |
| humaneval, com os imports | 155/164 | 152 | 160 | 156 |
| gpqa | 43/50 | 40 | **38** | 41 |
| livecodebench | 46/50 | 43 | **41** | 45 |
| jdhodges | 38/40 | 36 | 37 | 39 |
| veerman | 9/12 | 8 | 8 | 8 |
| if | 19/20 | 17 | 18 | 19 |
| total, nota estrita | 300 | | 301 | 289 |

Em negrito, as notas abaixo do mínimo. As tabelas completas do `summarize_ab.py` estão em [k2h-vs-q4j.md](ab/k2h-vs-q4j.md) e [k2h-vs-i2sj.md](ab/k2h-vs-i2sj.md).

## Segunda passada

Só as suítes que falharam rodaram de novo. O critério ficou no registro antes da segunda passada: uma suíte reprova se as duas passadas ficam abaixo do mínimo.

| peso | suíte | mínimo | passada 1 | passada 2 | média | erradas nas duas |
|---|---|---:|---:|---:|---:|---:|
| `q4j` | gpqa | 40 | 38 | 42 | 40.0 | 6 |
| `q4j` | livecodebench | 43 | 41 | 43 | **42.0** | 5 |
| `i2sj` | humaneval, nota estrita | 142 | 137 | 136 | **136.5** | 26 |
| `i2sj` | humaneval, com os imports | 152 | 156 | 155 | 155.5 | |

## Regra "Qualidade"

| peso | veredito | o que muda com outro critério |
|---|---|---|
| `q4j` | **passa** | pela média das duas passadas, reprova no livecodebench por 1 questão |
| `i2sj` | **passa** | pela nota estrita, reprova no humaneval |

- **A referência não rodou de novo.** Repetir só as suítes que o candidato perdeu favorece o candidato.
- **Nota com os imports:** das 27 falhas do `i2sj` na primeira passada, 19 só não têm a linha `from typing import`. No `k2h` são 10 de 19. A etapa4 e a etapa7 da splash-longctx comparam os braços do mesmo jeito. A escolha veio depois da primeira nota.
- **Efeito nos candidatos:** nenhum. O `q4j` já falha em "Tool calls" ([etapa4](etapa4-toolcall-longctx.md)). O `i2sj` falha em "Velocidade" ([etapa3](etapa3-velocidade.md)) e em "Claude Code" ([etapa6](etapa6-claude-code.md)).

## Outras métricas

| suíte | métrica | `k2h` | `q4j` | `i2sj` |
|---|---|---:|---:|---:|
| gpqa | tokens medianos | 1279.5 | 723 | 3050 |
| gpqa | truncadas | 1 | 4 | 3 |
| livecodebench | tokens medianos | 1426.5 | 729.5 | 1423.5 |
| livecodebench | truncadas | 0 | 1 | 2 |

- **Segunda passada do `q4j`:** 1 truncada no gpqa e 2 no livecodebench.
- **Tempo (G2, fora da regra):** o `i2sj` falha no gpqa, porque escreve 2.4 × os tokens do `k2h`. O `q4j` passa.
- **Idioma:** nenhuma resposta com caracteres CJK em humaneval, gpqa e livecodebench, nas duas passadas. As outras três suítes não gravam o texto.

Fontes: `v177/t1/`, `v177r/t1/`, [humaneval-regrade.json](humaneval-regrade.json), [humaneval-regrade-r2.json](humaneval-regrade-r2.json).
