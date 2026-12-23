# Etapa 4: bateria do `ncx` (fase `d`)

Data: 2026-12-23, das 00:45 às 06:38 (5 h 54 min de fila, 311 min de geração). Contexto 262144, effort `xhigh`, MTP ligada.

A regra "Qualidade" passa: 235/264 contra 236/264 do `t8k`. A regra "Memória" passa de novo, com wired no pico de 65,6 GB nesta fase e de 71,4 GB na campanha.

| suíte | `ncx` | `t8k` | diferença | thinking médio | tempo médio |
|---|---:|---:|---:|---:|---:|
| GPQA | 45/50 | 43/50 | +2 | 13.623 tokens | 152,6 s |
| LiveCodeBench | 47/50 | 48/50 | -1 | 12.521 tokens | 144,8 s |
| HumanEval (estrita) | 143/164 | 145/164 | -2 | 2.128 tokens | 23,1 s |
| total | 235/264 | 236/264 | -1 | | |

- HumanEval com os imports do prompt (`regrade_humaneval.py`): 159/164. Dezesseis respostas falham só por falta de `from typing import`. Nenhuma resposta sai truncada.
- Duas respostas terminam com `finish_reason: length`, uma em GPQA e uma em LiveCodeBench.
- Zero erros HTTP nas 264 questões.

## Não conferido

- A comparação da regra usa a nota estrita dos dois lados. Com imports, o `ncx` e o `t8k` têm 159/164.
- A diferença de 1 questão em 264 fica dentro do ruído de uma amostra com temperatura 1.0.

## Evento

O log da fase mostra um `FileNotFoundError` do `attach_mtp.py`. O script procura um arquivo de velocidade que a bateria não grava. O erro não afeta as notas.
