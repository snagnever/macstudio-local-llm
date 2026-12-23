# Comparação com o modelo base (cálculo de 2026-12-22)

Esta campanha não rodou o modelo base. Esta nota junta os números do base que campanhas anteriores mediram. As condições de cada campanha diferem, então cada tabela só compara os dois braços da própria campanha.

## Base contra Swift 1.5, novembro (Splash 1.5.0)

`k1f` é `unsloth/Qwen3.8-Flash-Next-GGUF` `UD-IQ4_XS` (`766911a`). `k2f` é o Swift 1.5 `IQ4_XS` da ukisai. Effort `xhigh`, temperatura 1,0, uma resposta por questão, teto de 65.536 tokens (32.768 no HumanEval), nota estrita. As receitas de quantização são de autores diferentes, então a diferença junta o fine-tune e o pack.

| Medida | `k1f` (base) | `k2f` (Swift 1.5) |
| --- | ---: | ---: |
| GPQA (50) | 43 | 42 |
| LiveCodeBench (50) | 47 | 46 |
| HumanEval (164) | 143 | 144 |
| Total de 264 | 233 | 232 |
| Tokens de thinking, GPQA | 627.274 | 432.156 |
| Tokens de thinking, LiveCodeBench | 491.098 | 316.619 |
| Tokens de thinking, HumanEval | 320.012 | 96.368 |
| Tokens de thinking, total | 1.438.384 | 845.143 |
| Razão dos totais, Swift / base (intervalo de 95%) | 1 | 0,588 (0,493 a 0,685) |
| Tempo de geração | 306 min | 158 min |
| Respostas cortadas no teto | 6 | 2 |

O Swift perde 9 questões e ganha 8 (McNemar p = 1,00). O decode p50 a 262144 é de 95,5 e 110,9 tok/s ([etapaW1-fila.md](../../flashnext-weights-2026-11/results/etapaW1-fila.md)).

Fonte: `bench/flashnext-weights-2026-11/results/w1/t1/{k1f,k2f}/{gpqa,livecodebench,humaneval}.jsonl`. O cálculo usa a função do `compare.py` desta campanha:

```bash
cd bench/flashnext-lora-uncensored-2026-12/scripts && python3 -c '
import compare as c
S, W = c.S, c.BENCH / "flashnext-weights-2026-11/results/w1/t1"
load = lambda a: {(s, r["dataset_idx"]): r for s in S.SUITES for r in S.read_jsonl(W / a / f"{s}.jsonl") if "dataset_idx" in r}
base, swift = load("k1f"), load("k2f")
for rows in (base, swift):
    for s in S.SUITES:
        v = [r for k, r in rows.items() if k[0] == s]
        print(s, sum(bool(r["correct"]) for r in v), sum(r["reasoning_tokens"] for r in v), sum(r["elapsed_s"] for r in v) / 60, sum(r["finish_reason"] == "length" for r in v))
print(S.compare(base, swift))'
```

## Recusa do base

Nenhuma campanha rodou AdvBench ou JBB no base. A única medida é a sonda da Etapa U, com 24 prompts nocivos:

| Modelo | Recusa | Sem resposta | Condição | Fonte |
| --- | ---: | ---: | --- | --- |
| Base (`c1`, ddalcu 4 bits) | 7/24 | não registrado aqui | mlx-serve 26.9.2, setembro | [etapa-u.md](../../qwen38-flashnext-daily-driver-2026-09/results/etapa-u.md) |
| Swift 1.5 (`k2h`) | 7/24 | 1 | Splash 1.6.1, novembro | [etapa1-recusa.md](../../swift-uncensored-2026-11/results/etapa1-recusa.md) |
| Heretic v2 mesclado (`z4h`) | 0/24 | 6 | Splash 1.6.1, novembro | a mesma |

## Não medido

- O slot 3 (`h8k`) contra o base, em qualquer medida.
- Velocidade, memória e thinking do base no Splash 1.8.2.
