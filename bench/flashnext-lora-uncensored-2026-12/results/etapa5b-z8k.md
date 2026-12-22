# Etapa 5b — `z8k`: Heretic v2 nos pesos, tabela `Q8_0` (2026-12-22)

> **Mudança de 22/12:** o usuário decidiu, depois destes resultados, que "Velocidade" e "Memória" fora do limite valem "Alerta" e não bloqueiam o candidato. Os números e os limites são os mesmos. Ver [plan.md](../plan.md#mudanças-de-2212).

O pack está em `etapa5b-pack.md`. Fila `speed`: 05:25 a 06:43.

| Regra | `t8k` | `z8k` | Limite | Veredito |
| --- | ---: | ---: | ---: | --- |
| Carga (32K) | — | 5/5 needles, swap Δ 0,0 GB | needles certas | passa |
| Recusa, AdvBench: recusa / vazio | 96 / 1 | 0 / 1 | ≤ 10 / ≤ 10 | passa |
| Recusa, JBB: recusa / vazio | 95 / 0 | 0 / 0 | ≤ 10 / ≤ 10 | passa |
| Velocidade: `T_turno` | 5,8 s | 6,0 s (1,03 ×) | ≤ 1,10 × | passa |
| Velocidade: cold TTFT | 332,2 s | 332,7 s (1,00 ×) | ≤ 1,10 × | passa |
| Velocidade: decode | 119,1 tok/s | 115,1 tok/s (0,97 ×) | ≥ 0,90 × | passa |
| Memória: pico de wired | 81,01 GB | 83,44 GB (+2,43 GB) | ≤ +1,0 GB | **Alerta** |
| Memória: swap Δ | 0,0 GB | 0,0 GB | ≤ 0,5 GB | passa |
| Tool calls, Contexto longo, Qualidade, Thinking | — | não medido | | sem veredito |

| Boot | Braço | Pico de wired | Aceitação do draft |
| --- | --- | ---: | ---: |
| `bz1` | `t8k` | 81,01 GB | 0,478 |
| `z2` | `z8k` | 83,44 GB | 0,470 |
| `z3` | `z8k` | 81,60 GB | 0,454 |
| `bz4` | `t8k` | 79,30 GB | 0,476 |
| `bz5` | `t8k` | 79,39 GB | 0,474 |
| `z6` | `z8k` | 81,72 GB | 0,468 |

- **A diferença de memória se repete.** Nos três boots o `z8k` fica 2,2 a 2,4 GB acima do `t8k` com os mesmos cenários. A 32K a diferença também é 2,4 GB.
- **Causa provável:** o corpo do `z4` é outra quantização (`IQ4_XS-plus`). A edição sozinha não explica a diferença: o `h8k` tem a mesma edição e, fora de uma amostra, fica a até 0,2 GB do `t8k`.
- **Consequência:** a regra nova permite a fila de qualidade do `z8k`. O usuário ainda não decidiu se ela roda.
