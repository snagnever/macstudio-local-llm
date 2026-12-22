# Etapa 3 — Velocidade e memória a 256K

> **Mudança de 22/12:** o usuário decidiu, depois destes resultados, que "Velocidade" e "Memória" fora do limite valem "Alerta" e não bloqueiam o candidato. Os números e os limites são os mesmos. Ver [plan.md](../plan.md#mudanças-de-2212).

Cada fila faz seis boots na ordem `b x x b b x` (`b` = `t8k`, `x` = candidato). Os limites são os do `plan.md`: `T_turno` e cold TTFT ≤ 1,10 ×, decode ≥ 0,90 ×, pico de wired ≤ `t8k` + 1,0 GB e swap Δ ≤ 0,5 GB.

## h8k (fila de 21/12, 22:41 a 23:52)

| Medida | `t8k` | `h8k` | Razão ou diferença | Limite | Veredito |
| --- | ---: | ---: | ---: | ---: | --- |
| `T_turno` | 5,9 s | 5,9 s | 1,00 × | ≤ 1,10 × | passa |
| cold TTFT | 332,2 s | 332,4 s | 1,00 × | ≤ 1,10 × | passa |
| decode | 117,4 tok/s | 117,8 tok/s | 1,00 × | ≥ 0,90 × | passa |
| pico de wired | 81,27 GB | 82,38 GB | +1,11 GB | ≤ +1,0 GB | **Alerta** |
| swap Δ | 0,0 GB | 0,0 GB | 0,0 GB | ≤ 0,5 GB | passa |
| needles | 13/13 | 13/13 | | | |

**Vereditos: `h8k` passa em "Velocidade" e tem "Alerta" em "Memória".** A tabela completa está em `compare-h8k.md`.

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

O plano não prevê repetição para "Memória". Pela regra de 21/12 o veredito era falha, e por isso o `z8k` rodou (Task 5b). Desde 22/12 o veredito é "Alerta", e o `h8k` roda a fila de qualidade.

A aceitação do draft fica entre 0,45 e 0,49 nos dois braços.

## l8k (fila de 22/12, 02:53 a 04:06)

| Medida | `t8k` | `l8k` | Razão ou diferença | Limite | Veredito |
| --- | ---: | ---: | ---: | ---: | --- |
| `T_turno` | 5,7 s | 6,4 s | 1,123 × | ≤ 1,10 × | **Alerta** |
| cold TTFT | 332,2 s | 345,3 s | 1,04 × | ≤ 1,10 × | passa |
| decode | 121,9 tok/s | 107,1 tok/s | 0,879 × | ≥ 0,90 × | **Alerta** |
| pico de wired | 81,06 GB | 81,14 GB | +0,08 GB | ≤ +1,0 GB | passa |
| swap Δ | 0,0 GB | 0,0 GB | 0,0 GB | ≤ 0,5 GB | passa |
| needles | 13/13 | 12/13 e 1 cortada | | | |

**Vereditos: `l8k` tem "Alerta" em "Velocidade" e passa em "Memória".** A tabela completa está em `compare-l8k.md`.

| Boot | Braço | Pico de wired | Aceitação do draft |
| --- | --- | ---: | ---: |
| `bl1` | `t8k` | 81,06 GB | 0,481 |
| `l2` | `l8k` | 81,14 GB | 0,453 |
| `l3` | `l8k` | 79,37 GB | 0,442 |
| `bl4` | `t8k` | 79,30 GB | 0,493 |
| `bl5` | `t8k` | 79,32 GB | 0,457 |
| `l6` | `l8k` | 79,46 GB | 0,462 |

- **Custo registrado:** 12% a mais por turno e 12% a menos de decode. O prefill custa 4% a mais. Os dois limites foram passados por cerca de 2 pontos.
- **Causa provável:** o adaptador edita o shared expert das 48 camadas, e o Splash roda esse trecho de novo. O adaptador do `h8k` não toca no shared expert e não tem esse custo. Não medi o `l8k` sem esses tensores, porque o plano proíbe tirá-los.
- **Aceitação do draft:** média de 0,452 no `l8k` e 0,477 no `t8k`. A diferença é do tamanho da variação entre boots do `t8k`.
- **Needle cortada:** um pedido `append` do boot `l3` chegou ao teto de 4096 tokens sem responder. O `t8k` não teve corte. É um caso só.
- **Consequência:** a regra nova permite a fila de qualidade do `l8k`. O usuário ainda não decidiu se ela roda.

## z8k (fila de 22/12, 05:25 a 06:43)

`z8k` passa em "Velocidade" (`T_turno` 1,03 ×, cold TTFT 1,00 ×, decode 0,97 ×) e tem "Alerta" em "Memória" (+2,43 GB). As tabelas estão em `etapa5b-z8k.md` e `compare-z8k.md`.
