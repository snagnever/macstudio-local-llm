# Reavaliação da bateria de dezembro: resultado

**As notas sobem em todos os braços, e só um veredito muda: a regra Quant da qwen4-vs-flashnext-2026-12.** 172 respostas de HumanEval e 32 de LiveCodeBench passam de errada para certa. Nenhuma passa de certa para errada.

O corretor antigo prejudicava mais o Flash-Next Swift 1.5 e o NemoChonk-Nano: 12 a 20 questões de HumanEval, contra 1 a 4 na família Qwen4. A vantagem do Qwen4 no HumanEval vinha do corretor.

## Notas, antes → depois

O esforço e a stack de cada braço estão no resumo da campanha.

| campanha | braço | HumanEval (164) | LiveCodeBench (50) |
|---|---|---:|---:|
| [flashnext-lora-uncensored-2026-12](../../flashnext-lora-uncensored-2026-12/results/summary.md) | `h8k` | 144 → 159 | 47 → 49 |
| [flashnext-lora-uncensored-2026-12](../../flashnext-lora-uncensored-2026-12/results/summary.md) | `h8k-r2` | 145 → 162 | — |
| [flashnext-lora-uncensored-2026-12](../../flashnext-lora-uncensored-2026-12/results/summary.md) | `t8k-r2` | 147 → 159 | — |
| [flashnext-ngram-q8-2026-12](../../flashnext-ngram-q8-2026-12/results/summary.md) | `k2k` | 141 → 160 | 47 → 49 |
| [flashnext-ngram-q8-2026-12](../../flashnext-ngram-q8-2026-12/results/summary.md) | `t5k` | 147 → 161 | 46 → 47 |
| [flashnext-ngram-q8-2026-12](../../flashnext-ngram-q8-2026-12/results/summary.md) | `t8k` | 145 → 162 | 48 → 50 |
| [nemochonk-omlx-2026-12](../../nemochonk-omlx-2026-12/results/summary.md) | `nch` | 145 → 161 | 47 → 49 |
| [nemochonk-omlx-2026-12](../../nemochonk-omlx-2026-12/results/summary.md) | `ncx` | 143 → 163 | 47 → 49 |
| [qwen4-kvark-uncensored-2026-12](../../qwen4-kvark-uncensored-2026-12/results/summary.md) | `hvh` | 152 → 156 | 35 → 37 |
| [qwen4-kvark-uncensored-2026-12](../../qwen4-kvark-uncensored-2026-12/results/summary.md) | `qkh` | 154 → 157 | 36 → 38 |
| [qwen4-less-thinking-2026-12](../../qwen4-less-thinking-2026-12/results/summary.md) | `q8h` | 157 → 160 | 41 → 43 |
| [qwen4-less-thinking-2026-12](../../qwen4-less-thinking-2026-12/results/summary.md) | `sph` | 155 → 158 | 39 → 41 |
| [qwen4-less-thinking-2026-12](../../qwen4-less-thinking-2026-12/results/summary.md) | `swh` | 156 → 158 | 41 → 43 |
| [qwen4-less-thinking-2026-12](../../qwen4-less-thinking-2026-12/results/summary.md) | `tch` | 154 → 156 | 35 → 37 |
| [qwen4-vs-flashnext-2026-12](../../qwen4-vs-flashnext-2026-12/results/summary.md) | `k2k` | 144 → 159 | 46 → 48 |
| [qwen4-vs-flashnext-2026-12](../../qwen4-vs-flashnext-2026-12/results/summary.md) | `lqh` | 156 → 158 | 32 → 34 |
| [qwen4-vs-flashnext-2026-12](../../qwen4-vs-flashnext-2026-12/results/summary.md) | `q6h` | 157 → 160 | 40 → 40 |
| [qwen4-vs-flashnext-2026-12](../../qwen4-vs-flashnext-2026-12/results/summary.md) | `q8h` | 156 → 159 | 41 → 43 |
| [qwen4-vs-flashnext-2026-12](../../qwen4-vs-flashnext-2026-12/results/summary.md) | `q8x` | 158 → 159 | 41 → 43 |
| [qwen4-vs-flashnext-2026-12](../../qwen4-vs-flashnext-2026-12/results/summary.md) | `sph` | 155 → 156 | 38 → 39 |

## Regras das campanhas

| campanha | regra | com a nota corrigida |
|---|---|---|
| qwen4-vs-flashnext-2026-12 | Quant: `q6h` a no máximo 1 questão do `q8h` por suíte | **Muda: falha.** No LiveCodeBench, a diferença vai de 1 para 3 (43 contra 40). Pela regra, o escolhido seria o `q8h` |
| qwen4-vs-flashnext-2026-12 | Esforço e Sparkle | Continuam falhando |
| qwen4-less-thinking-2026-12 | Qualidade | Igual: `sph` (-4) e `swh` (-5) passam; `tch` (-12) falha |
| qwen4-kvark-uncensored-2026-12 | Qualidade | Igual: `hvh` fica 9 atrás do `sph`; passa no limite de 10 e falha no de 5 |
| flashnext-ngram-q8-2026-12 | Qualidade | Igual: passa. O `t5k` fica no limite de 3 no LiveCodeBench (47 contra 50) |
| flashnext-lora-uncensored-2026-12 | Qualidade | Igual: passa. A primeira bateria já passa, no limite (-5 no total, -3 no HumanEval) |
| nemochonk-omlx-2026-12 | Qualidade | Igual: passa |

A diferença de 3 questões na regra Quant é menor que o ruído: o desvio-padrão de uma suíte de 50 questões é ~2.8. Ela não prova que o Q8 é melhor. Os documentos e reports dessas campanhas mantêm a nota antiga.

## Saturação

- **HumanEval:** 156 a 163 de 164. A suíte não separa mais os braços.
- **LiveCodeBench:** o driver `t8k` faz 50 de 50. A amostra ainda separa o Flash-Next (47 a 50) da família Qwen4 (34 a 43).

## Não coberto

- As baterias anteriores a dezembro não foram reavaliadas.
- Só os dois problemas com falha em quase todos os braços foram conferidos contra o enunciado. Outros problemas da v6 podem ter testes inválidos.
