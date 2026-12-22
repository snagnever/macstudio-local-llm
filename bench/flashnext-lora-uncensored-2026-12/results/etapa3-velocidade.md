# Etapa 3 — Velocidade e memória a 256K

Cada fila faz seis boots na ordem `b x x b b x` (`b` = `t8k`, `x` = candidato). Os limites são os do `plan.md`: `T_turno` e cold TTFT ≤ 1,10 ×, decode ≥ 0,90 ×, pico de wired ≤ `t8k` + 1,0 GB e swap Δ ≤ 0,5 GB.

## h8k (fila de 21/12, 22:41 a 23:52)

| Medida | `t8k` | `h8k` | Razão ou diferença | Limite | Veredito |
| --- | ---: | ---: | ---: | ---: | --- |
| `T_turno` | 5,9 s | 5,9 s | 1,00 × | ≤ 1,10 × | passa |
| cold TTFT | 332,2 s | 332,4 s | 1,00 × | ≤ 1,10 × | passa |
| decode | 117,4 tok/s | 117,8 tok/s | 1,00 × | ≥ 0,90 × | passa |
| pico de wired | 81,27 GB | 82,38 GB | +1,11 GB | ≤ +1,0 GB | **falha** |
| swap Δ | 0,0 GB | 0,0 GB | 0,0 GB | ≤ 0,5 GB | passa |
| needles | 13/13 | 13/13 | | | |

**Vereditos: `h8k` passa em "Velocidade" e falha em "Memória".** A tabela completa está em `compare-h8k.md`.

### De onde vem o pico

| Boot | Braço | Cenários | Pico de wired | Aceitação do draft |
| --- | --- | --- | ---: | ---: |
| `bh1` | `t8k` | todos | 81,27 GB | 0,455 |
| `h2` | `h8k` | todos | 81,10 GB | 0,468 |
| `h3` | `h8k` | sem `middle_mutation` | 79,31 GB | 0,451 |
| `bh4` | `t8k` | sem `middle_mutation` | 79,33 GB | 0,467 |
| `bh5` | `t8k` | sem `middle_mutation` | 79,46 GB | 0,463 |
| `h6` | `h8k` | sem `middle_mutation` | 82,38 GB | 0,488 |

O valor de 82,38 GB é uma única amostra do `h6`, 300 s depois do começo do prefill. As outras amostras desse boot ficam abaixo de 80,8 GB. Nos outros boots o `h8k` e o `t8k` diferem em no máximo 0,2 GB para os mesmos cenários.

O monitor mede o wired do sistema inteiro, não só o do servidor. Os dados não mostram se a amostra vem do Splash ou de outro processo. O adaptador tem 0,14 MB, então o tamanho dele não explica 1,1 GB.

O plano não prevê repetição para "Memória" e nenhum limite muda depois do resultado. O veredito fica como falha. Duas consequências seguem do plano:

- O `h8k` não roda a fila de qualidade: a Task 5 "roda só se as Tasks 3 e 4 passarem". "Tool calls", "Contexto longo", "Qualidade" e "Thinking" ficam sem medida nesse braço.
- O `z8k` roda (Task 5b), depois das filas do `l8k`.

A aceitação do draft fica entre 0,45 e 0,49 nos dois braços.
