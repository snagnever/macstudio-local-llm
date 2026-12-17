# Tabela n-gram `Q8_0` e experts em Q5 no Swift 1.5 Flash-Next: resumo (2026-12-16/17)

## Conclusão

- **Etapa 1, tabela `Q8_0` (`t8k`): passa em todas as regras.** A troca não custa velocidade, memória nem qualidade no rig.
  O usuário decidiu pela troca em 2026-12-17, e o driver roda o pack `t8` no Splash 1.8.2 ([driver-swap.md](driver-swap.md)).
- **Etapa 2, experts em Q5 (`t5k`): passa na regra que o usuário mudou depois do resultado, e reprova na original.** O decode
  a 128K é 0,899 × o do `t8k`. A regra original pedia 0,90, e a nova pede 0,85. As outras regras não mudaram, e todas passam.
- **O `Q5_K_L` é uma opção, com custo alto de memória.** O pico de wired na bateria é 120,2 GB, e o swap não cresce. Ele precisa
  de `iogpu.wired_limit_mb=124518`, que só o usuário define.
- **A bateria não prova um ganho dos experts em Q5.** O `t5k` acerta 239 de 264 e o `t8k` 236 (p = 0,69).
- **A bateria não prova um ganho de qualidade da tabela.** O `t8k` acerta 236 de 264 e o `k2k` 229 (p = 0,17).

Todos os braços rodam o Splash 1.8.2. `k2k` é o pack do driver até 2026-12-17, com a tabela `IQ4_NL`.

## Etapa 1: `t8k` contra `k2k`

| regra | condição | `k2k` | `t8k` | veredito |
|---|---|---:|---:|---|
| Carga | o Splash sobe o pack e responde a 32K | — | `Ready` em 25 s, needles 15/15 | passa |
| Velocidade: `T_turno` a 256K | ≤ 1,05 × | 5,9 s | 5,6 s (0,949) | passa |
| Velocidade: cold TTFT a 256K | ≤ 1,05 × | 332,2 s | 332,2 s (1,000) | passa |
| Velocidade: decode a 256K | ≥ 0,95 × | 117,2 tok/s | 126,3 tok/s (1,078) | passa |
| Memória: pico de wired | ≤ +1,0 GB | 81,36 GB | 81,22 GB | passa |
| Memória: swap Δ | ≤ 0,5 GB | 0,0 GB | 0,0 GB | passa |
| Tool calls | ≥ base − 1, sem turno só de thinking | 20/20 | 20/20 | passa |
| Contexto longo, 128K e 256K | 16/16 | não roda | 16/16 | passa |
| Qualidade: GPQA | no máximo 3 a menos | 41/50 | 43/50 | passa |
| Qualidade: LiveCodeBench | no máximo 3 a menos | 47/50 | 48/50 | passa |
| Qualidade: HumanEval | no máximo 3 a menos | 141/164 | 145/164 | passa |
| Qualidade: total | no máximo 5 a menos | 229/264 | 236/264 | passa |

## Mudança de regra na etapa 2

**Mudança de regra em 2026-12-17, depois do resultado.** O usuário mudou o decode mínimo da etapa 2 de 0,90 para 0,85 ×. Ele
já tinha visto 0,899 a 128K e 0,911 a 256K. Na regra original de 0,90, o `Q5_K_L` reprova. Na regra nova, ele passa.
A fila `q5-speed` não rodou de novo, e as outras regras não mudaram.

## Etapa 2: `t5k` contra `t8k`, com `iogpu.wired_limit_mb` = 124518

| regra | condição | `t8k` | `t5k` | veredito |
|---|---|---:|---:|---|
| Entrada | a etapa 1 passa em velocidade e memória | — | — | passa |
| Memória: smoke a 256K | swap Δ ≤ 0,5 GB, needles certas, zero erro HTTP | — | 0,0 GB, 15/15, 0 | passa |
| Memória: 12 boots da fila | a mesma | 0,0 GB, 26/26, 0 | 0,0 GB, 25/26 (1 truncado), 0 | passa |
| Velocidade: `T_turno` a 128K | ≤ 1,10 × | 5,8 s | 6,3 s (1,086) | passa |
| Velocidade: cold TTFT a 128K | ≤ 1,10 × | 158,1 s | 159,6 s (1,009) | passa |
| Velocidade: decode a 128K | ≥ 0,85 × (original: 0,90) | 119,3 tok/s | 107,2 tok/s (0,899) | passa (**falha na original**) |
| Velocidade: `T_turno` a 256K | ≤ 1,10 × | 5,9 s | 6,3 s (1,068) | passa |
| Velocidade: cold TTFT a 256K | ≤ 1,10 × | 332,1 s | 335,4 s (1,010) | passa |
| Velocidade: decode a 256K | ≥ 0,85 × (original: 0,90) | 118,5 tok/s | 107,9 tok/s (0,911) | passa (também na original) |
| Memória: `q5-quality` | swap Δ ≤ 0,5 GB | 0,0 GB | 0,0 GB | passa |
| Tool calls | ≥ base − 1, sem turno só de thinking | 20/20 | 20/20 | passa |
| Contexto longo, 128K e 256K | 16/16 | 16/16 | 16/16 | passa |
| Qualidade: GPQA | no máximo 3 a menos | 43/50 | 46/50 | passa |
| Qualidade: LiveCodeBench | no máximo 3 a menos | 48/50 | 46/50 | passa |
| Qualidade: HumanEval | no máximo 3 a menos | 145/164 | 147/164 | passa |
| Qualidade: total | no máximo 5 a menos | 236/264 | 239/264 | passa |

O pico de wired do `t5k` a 256K é 109,0 GB na fila e 109,2 GB no smoke, contra 81,3 GB do `t8k`. A 128K, 26 das 49
combinações de boots passam na regra original de decode. O `t5k` é mais lento que o `t8k` em todas elas.

## O que a campanha não mediu

- A diferença entre o Splash 1.8.2 e o 1.7.8, que era o driver. Os braços usam só a 1.8.2. O
  [driver-swap.md](driver-swap.md) compara o driver novo com os números de 2026-12-08/09, sem controle do mesmo dia.
- KLD no rig. O ganho da tabela e o dos experts vêm de medidas de terceiros.
- O `t5k` com outros programas pesados abertos. O Docker Desktop ficou fechado nas filas. Na bateria, sobraram 12,9 GB fora de
  wired e do compressor, no pior momento.
- Sessões paralelas e contextos acima de 256K com os packs novos.

## Eventos

- O `MLXCore` terminou no meio da fila `speed`, a pedido do usuário. O veredito não depende dele ([etapa 2](etapa2-velocidade.md)).
- As filas `q5-*` depois do smoke rodaram sem a espera fixa de 10 min, a pedido do usuário.

Detalhes: [pack](etapa0-pack.md), [smoke](etapa1-smoke.md), [velocidade](etapa2-velocidade.md),
[qualidade](etapa3-qualidade.md), [smoke do Q5](etapa4-q5-smoke.md), [velocidade do Q5](etapa5-q5-velocidade.md),
[qualidade do Q5](etapa6-q5-qualidade.md).
