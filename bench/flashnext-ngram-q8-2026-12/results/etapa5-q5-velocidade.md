# Task 5: velocidade e memória do `t5k` a 128K e 256K (2026-12-17)

**Mudança de regra em 2026-12-17, depois do resultado.** O usuário mudou o decode mínimo da etapa 2 de 0,90 para 0,85 ×. Ele
já tinha visto 0,899 a 128K e 0,911 a 256K. Na regra original de 0,90, o `Q5_K_L` reprova. Na regra nova, ele passa.
A fila `q5-speed` não rodou de novo, e as outras regras não mudaram.

O texto abaixo é o registro na regra original. O `compare-q5.md` agora mostra o veredito da regra nova.

**Veredito na regra original: a regra "Velocidade" falha, e a regra "Memória" passa.** O `compare.py` imprimiu
`VERDICT: fail (decode ratio 0.899 < 0.9 @ 128K)`. Pela regra do plano, o `Q5_K_L` sai e a Task 6 não roda.

Fila: `logs/chain-q5-speed.log`, 05:20 a 07:02, 12 boots com `rc=0`, ordem `b q q b b q` em cada contexto. A fila rodou
sem a espera fixa de 10 min, a pedido do usuário, com a mesma condição para os dois braços. Tabela do script:
[compare-q5.md](compare-q5.md).

| contexto | regra | condição | `t8k` | `t5k` | razão | veredito |
|---|---|---|---:|---:|---:|---|
| 128K | `T_turno` | ≤ 1,10 × | 5,8 s | 6,3 s | 1,086 | passa |
| 128K | cold TTFT | ≤ 1,10 × | 158,1 s | 159,6 s | 1,009 | passa |
| 128K | decode | ≥ 0,90 × | 119,3 tok/s | 107,2 tok/s | **0,899** | **falha** |
| 256K | `T_turno` | ≤ 1,10 × | 5,9 s | 6,3 s | 1,068 | passa |
| 256K | cold TTFT | ≤ 1,10 × | 332,1 s | 335,4 s | 1,010 | passa |
| 256K | decode | ≥ 0,90 × | 118,5 tok/s | 107,9 tok/s | 0,911 | passa |

## A margem é menor que a variação entre boots

A falha é de 0,0014 na razão, ou ~0,2 tok/s. O decode de uma resposta varia mais que isso entre boots do mesmo braço.

| contexto | combinações de boots com decode ≥ 0,90 × | faixa da razão |
|---|---:|---|
| 128K | 26 de 49 | 0,869 a 0,972 |
| 256K | 37 de 49 | 0,878 a 0,958 |

- O `t5k` tem decode menor que o `t8k` em todas as combinações, nos dois contextos. Nesta amostra, o custo fica perto de 10%.
- A amostra não mostra de que lado do limite de 10% ele está. O plano não prevê repetir a fila nesse caso, e por isso o veredito é o do script.
- Sem o registro truncado, as razões não mudam: ele é do cenário `cold`, e a regra usa `append` e `tool_turn`.

## Memória

| braço | contexto | pico de wired | fora de wired e do compressor, mínimo | "Pages free", mínimo | swap Δ |
|---|---|---:|---:|---:|---:|
| `t8k` | 128K | 78,47 GB | 56,9 GB | 30,59 GB | 0,0 GB |
| `t5k` | 128K | 106,52 GB | 28,8 GB | 2,58 GB | 0,0 GB |
| `t8k` | 256K | 81,28 GB | 54,1 GB | 23,40 GB | 0,0 GB |
| `t5k` | 256K | 109,01 GB | 26,3 GB | 0,06 GB | 0,0 GB |

O swap ficou em 0,79 GB do início ao fim dos 12 boots. O Splash marcou `memory_pressure` `normal` em todas as amostras.

## Gates

O `summarize_driver.py` aplica os gates de needle, hit e HTTP só até 128K. A 256K, conferidos à mão:

- **HTTP:** zero erros nos 52 pedidos da fila.
- **Hit:** de 0,991 a 0,996 em `append` e `tool_turn`, nos dois braços e nos dois contextos.
- **Needles a 256K:** 13/13 nos dois braços.
- **Needles a 128K:** `t8k` 13/13; `t5k` 12/13. O `cold` do boot `q6` chegou ao teto de 4096 tokens sem resposta final. O
  script separa esse caso de uma needle errada e não o reprova.
