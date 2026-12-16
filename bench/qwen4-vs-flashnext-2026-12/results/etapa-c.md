# Etapa C — bateria e a escolha do Qwen4

Fila de 09/12 18:33 a 10/12 10:02. As 8 linhas terminaram com rc 0. O GUARD não disparou.

## Resumo

- **Escolhido: `q6h`** (UD-Q6_K_XL, esforço `high`), pela regra Quant. O `chosen.json` bate com o `rules-c.json`.
- **Sparkle:** falha. O `sph` gasta 20% menos tokens, mas fica 3 questões atrás do `q8h` no LiveCodeBench.
- **Esforço:** falha para o `high`. O `q8h` gasta só 1.7% menos tokens que o `q8x` e fica 2 questões atrás no HumanEval. O esforço não muda a escolha, porque todos os candidatos rodam em `high`.
- **A margem de 1 questão é menor que o ruído.** Com 50 questões e ~80% de acerto, o desvio-padrão de uma suíte é ~2.8 questões. As três regras dependem de diferenças de 1 a 3 questões.

## Linhas da fila

| linha | rc | wall | nota |
|---|---|---:|---|
| `a audit-proxy-pidsh` | 0 | 87 s | re-run da auditoria do Pi e do dsh; resultado no `etapa-a.md` |
| `a smoke-lqh-r` | 0 | 29 s | re-run do smoke do `lqh`: agulha certa a 32K, 209 tok/s, TTFT frio 16.1 s |
| `c battery-k2k` | 0 | 12653 s | |
| `c battery-q8h` | 0 | 9995 s | |
| `c battery-q8x` | 0 | 10750 s | |
| `c battery-q6h` | 0 | 7071 s | |
| `c battery-sph` | 0 | 6714 s | |
| `c battery-lqh` | 0 | 6240 s | |

O log do `a audit-proxy-pidsh` tem um `No such file or directory` para `sampling-proxy-k2-….jsonl` da harness-delivery. Os logs do proxy desta campanha (`results/audit/proxy-pi.jsonl`, `proxy-dsh.jsonl`) foram gravados. O erro não afeta o resultado.

## Acertos (`run-battery.sh`, contexto 131072, teto de 131072, sampling do fabricante)

| braço | GPQA (50) | LiveCodeBench (50) | HumanEval (164) | HumanEval com imports | tokens de saída (mediana das 3 suítes) |
|---|---:|---:|---:|---:|---:|
| `k2k` | 42 | **46** | 144 | 155 | 530.5 |
| `q8h` | 41 | 41 | 156 | 156 | 338 |
| `q8x` | 40 | 41 | **158** | 158 | 344 |
| `q6h` | 40 | 40 | 157 | **158** | 351 |
| `sph` | 42 | 38 | 155 | 155 | **269.5** |
| `lqh` | 41 | 32 | 156 | 156 | 310 |

- **HumanEval com imports** (`results/battery/humaneval-regrade.json`): o grader do `bench2` executa só o código da resposta. Uma resposta sem `from typing import List` falha, mesmo com a lógica certa. O `regrade_humaneval.py` (engine-updates-2026-10) repete a nota com as linhas de import do prompt. O `k2k` sobe 11 questões (144 → 155). Os Qwen4 quase não mudam: só o `q6h` sobe 1. As regras usam a nota estrita, e nenhum veredito muda com a nota corrigida.
- **LiveCodeBench:** o checkout do `bench2` está no commit 2403125, que já roda os testes com o prelúdio oficial. A nota não precisa de correção.
- **Truncamentos** (`finish_reason: length`, no teto de 131072): `k2k` 1 (GPQA), `q8h` 1 (LCB), `q8x` 2, `q6h` 1 (LCB), `sph` 2, `lqh` 3 (GPQA). Nenhuma requisição deu erro.
- **Contra o `k2k`:** os Qwen4 empatam no GPQA (−2 a 0) e ganham no HumanEval com imports (0 a +3). Eles perdem no LiveCodeBench: −5 (`q8h`, `q8x`), −6 (`q6h`), −8 (`sph`) e −14 (`lqh`). Eles gastam 34% a 49% menos tokens de saída.
- **Tempo:** a soma do tempo das 264 questões é 169 min no `k2k`, 125 no `q8h`, 137 no `q8x`, 76 no `q6h`, 70 no `sph` e 63 no `lqh`.
- **Esforço:** o log do Splash mostra 267 linhas `effort xhigh` no `q8x` e 267 `effort high` no `q8h`. O `xhigh` chegou ao modelo. Na mediana de reasoning do GPQA, o `q8x` pensa 728 tokens e o `q8h` 528. No LiveCodeBench, o `q8x` pensa menos (193.5 contra 316).

O `summarize_ab.py` do A/B do Swift 1.5 é específico daquele A/B (braços `n2` e `w1`, suítes e gates próprios). Por isso a comparação contra o `k2k` está na tabela acima, e não na saída dele.

## Regras (`rules-c.json`, `rules.py --chosen q8h`)

| regra | veredito | entradas |
|---|---|---|
| **Quant** | passa | `q8h` − `q6h`: GPQA 1, LCB 1, HumanEval −1 (todas ≤ 1); tool calls 20 = 20; vazamento pt-BR 0.033 ≤ 0.100 |
| **Esforço** (`high` vence) | falha | `q8x` − `q8h`: GPQA −1, LCB 0, HumanEval **2**; tokens `q8h`/`q8x` = 0.983 (precisava ≤ 0.80) |
| **Sparkle** | falha | `q8h` − `sph`: GPQA −1, LCB **3**, HumanEval 1; tokens `sph`/`q8h` = **0.797** (passa) |
| Guarda de tool calls (`q8h`) | passa | 20 ≥ 20 − 1; 0 turnos só de thinking |
| Guarda de idioma (`q8h`) | falha | 0.100 > 0.000 + 0.01 |

Conferência do `chosen.json`: `{"arm": "q6h", "sparkle": false, "quant": true}`. O `campaign.sh` escolhe o `sph` se a Sparkle passa, senão o `q6h` se a Quant passa, senão o `q8h`. Os dois vereditos não são nulos, e a escolha segue a regra. Não mudei o arquivo.

O `rules-c.json` roda as guardas com `--chosen q8h`, como manda o `campaign.sh`. Para o `q6h`, as guardas dão o mesmo resultado da Etapa B: tool calls passa (20/20, 0 turnos só de thinking) e idioma falha (0.033). A Etapa L testa o LoRA de idioma no `q6h`.

O `rules-c.json` também traz `specialist.*: false` e `category_win.*: null`. São regras das Etapas D e E, ainda sem dados. Elas não valem aqui.

## O que fica para as próximas etapas

- A Etapa D começou às 10:02, com o `q6h` como escolhido (pack `q6`).
- A Etapa L roda o `run-lora.sh q6h` depois da Etapa E.
