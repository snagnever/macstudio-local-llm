# Tabelas (geradas por scripts/summarize.py)

## Bateria

| braço | GPQA | LiveCodeBench | HumanEval | thinking total | thinking mediana | saída total | minutos | truncadas | erros |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen4 base, high (`q8h`) | 43/50 | 41/50 | 157/164 | 983739 | 142 | 1040052 | 123 | 2 | 0 |
| ThinkingCap, high (`tch`) | 41/50 | 35/50 | 154/164 | 487554 | 106 | 542232 | 57 | 0 | 0 |
| Swift, high (`swh`) | 40/50 | 41/50 | 156/164 | 932180 | 130 | 983840 | 112 | 1 | 0 |
| Kvark 2.1, high (`sph`) | 43/50 | 39/50 | 155/164 | 513033 | 85 | 565734 | 56 | 1 | 0 |

## Contra a base (`q8h`), questão a questão

| braço | pares | razão de thinking (IC 95%) | sem truncadas | razão de saída (IC 95%) | perdeu / ganhou | p (McNemar) |
|---|---:|---:|---:|---:|---:|---:|
| ThinkingCap, high (`tch`) | 264 | 0.50 (0.32–0.73) | 0.59 | 0.52 (0.35–0.75) | 18 / 7 | 0.04 |
| Swift, high (`swh`) | 264 | 0.95 (0.66–1.37) | 0.98 | 0.95 (0.67–1.34) | 13 / 9 | 0.52 |
| Kvark 2.1, high (`sph`) | 264 | 0.52 (0.34–0.70) | 0.48 | 0.54 (0.38–0.72) | 14 / 10 | 0.54 |

## Tool calls

| braço | sessões certas | turnos só de thinking | saída total |
|---|---:|---:|---:|
| Qwen4 base, high (`q8h`) | 20/20 | 0 | 7346 |
| ThinkingCap, high (`tch`) | 20/20 | 0 | 6293 |
| Swift, high (`swh`) | 20/20 | 0 | 3897 |
| Kvark 2.1, high (`sph`) | 20/20 | 0 | 7164 |
| Swift, xhigh (`swx`) | 19/20 | 0 | 10893 |

## Regras

| braço | tokens | qualidade | tool calls | veredito |
|---|---|---|---|---|
| ThinkingCap, high (`tch`) | passa | falha | passa | falha |
| Swift, high (`swh`) | falha | passa | passa | falha |
| Kvark 2.1, high (`sph`) | passa | passa | passa | passa |
