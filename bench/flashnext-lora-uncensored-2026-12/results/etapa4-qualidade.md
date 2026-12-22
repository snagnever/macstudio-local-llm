# Etapa 4 — Qualidade e thinking do `h8k` (2026-12-22)

**Veredito: "Tool calls", "Contexto longo", "Qualidade" e "Thinking" passam.** "Qualidade" precisou da repetição do HumanEval que o plano prevê.

Filas: `quality h8k`, 09:31 a 13:23, e `repeat h8k`, 13:37 a 15:10, todas com `rc=0`. As respostas do `t8k` vêm da [campanha da tabela](../../flashnext-ngram-q8-2026-12/results/etapa3-qualidade.md), menos as da repetição, que são desta campanha. A saída do `compare.py` está em [quality-h8k.md](quality-h8k.md) e cobre só a primeira bateria com a nota estrita.

| Regra | Limite | `t8k` | `h8k` | Veredito |
| --- | --- | ---: | ---: | --- |
| Tool calls | ≥ `t8k` − 1 | 20/20 | 20/20 | passa |
| Contexto longo | 16/16 | 16/16 | 8/8 a 131072 e 8/8 a 262144 | passa |
| Qualidade | ≤ 5 a menos em 264 e ≤ 3 por suíte | ver abaixo | ver abaixo | passa, depois da repetição |
| Thinking | ≤ 1,25 × | 963.216 tokens | 1.026.639 tokens | passa: 1,066 × (intervalo de 95%: 0,864 a 1,326) |

## Qualidade

| Rodada e nota | GPQA (50) `t8k` / `h8k` | LiveCodeBench (50) `t8k` / `h8k` | HumanEval (164) `t8k` / `h8k` | Total `t8k` / `h8k` | Perda no HumanEval / total | Resultado |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Primeira, estrita | 43 / 42 | 48 / 47 | 145 / 144 | 236 / 233 | 1 / 3 | passa |
| Primeira, com imports | 43 / 42 | 48 / 47 | 159 / 155 | 250 / 244 | 4 / 6 | **falha** |
| Repetição, estrita | (as mesmas) | (as mesmas) | 147 / 145 | 238 / 234 | 2 / 4 | passa |
| Repetição, com imports | (as mesmas) | (as mesmas) | 157 / 158 | 248 / 247 | −1 / 1 | passa |

- **Por que houve repetição:** a nota com os imports do prompt falha na primeira rodada. O plano manda repetir uma vez, nos dois braços, a suíte que falhou. O critério foi escrito no [plan.md](../plan.md#mudanças-de-2212) antes da repetição (commit `d00e3d3fa`).
- **As duas rodadas juntas:** no HumanEval com imports o `t8k` acerta 316 de 328 e o `h8k` 313. Na nota estrita são 292 e 289.
- **O `h8k` fica um pouco abaixo em quase todas as linhas.** A diferença é de 1 a 4 questões por suíte e não se separa do ruído: na primeira bateria estrita ele perde 13 questões e ganha 10 (McNemar p = 0,68). Com imports, ele perde 10 e ganha 4 (p = 0,18). O teste detecta só uma perda grande.
- **Corte no teto:** a questão 32 do GPQA gastou 131.072 tokens em thinking no `h8k`, sem resposta. O `t8k` não teve cortes.

## Thinking

| Suíte | `t8k` | `h8k` | Razão | Mediana por questão `t8k` / `h8k` |
| --- | ---: | ---: | ---: | ---: |
| GPQA | 536.458 | 618.011 | 1,15 | 1.709 / 2.470,5 |
| LiveCodeBench | 307.373 | 277.927 | 0,90 | 1.249 / 1.610 |
| HumanEval | 119.385 | 130.701 | 1,09 | 219 / 247 |
| **Total** | **963.216** | **1.026.639** | **1,066** | 380 / 366 |

- **A regra usa a razão dos totais, e ela passa.** O intervalo de 95% chega a 1,326, então a amostra não exclui uma razão acima de 1,25.
- **Poucas questões longas pesam muito no total.** Sem a questão cortada, a razão é 1,052.
- **A mediana do `h8k` é maior em cada suíte.** Na repetição do HumanEval a razão é 1,20 (127.740 contra 106.390 tokens). Esse valor não entra na regra.
- O card do autor mede +19,8% de thinking médio, em outro formato e outro runtime.

## Memória nestas filas

| Boot do `h8k` | Pico de wired | Swap Δ |
| --- | ---: | ---: |
| tool calls | 82,38 GB | 0,0 GB |
| contexto longo | 82,14 GB | 0,0 GB |
| bateria | 109,25 GB | 0,0 GB |
| repetição do HumanEval | 89,52 GB (`t8k`: 89,39 GB) | 0,0 GB |

O pico do `t8k` na bateria de 16 e 17/12 foi de 108,51 GB. A diferença de 0,74 GB vem de dias diferentes e não entra em regra.
