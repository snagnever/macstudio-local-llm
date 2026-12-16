# Task 2: velocidade e memória a 256K (2026-12-16)

**Veredito: as regras "Velocidade", "Memória" e "Gates" passam.** O `compare.py` imprimiu `VERDICT: pass`.

Fila: `logs/chain-speed.log`, 18:16 a 19:40, ordem `c t t c c t`, 6 boots com `rc=0`. Tabela do `compare.py`: [compare.md](compare.md).

| regra | condição | `k2k` | `t8k` | razão ou diferença | veredito |
|---|---|---:|---:|---:|---|
| `T_turno` | ≤ 1,05 × | 5,9 s | 5,6 s | 0,949 | passa |
| cold TTFT | ≤ 1,05 × | 332,2 s | 332,2 s | 1,000 | passa |
| decode | ≥ 0,95 × | 117,2 tok/s | 126,3 tok/s | 1,078 | passa |
| pico de wired | ≤ +1,0 GB | 81,36 GB | 81,22 GB | −0,14 GB | passa |
| swap Δ | ≤ 0,5 GB | 0,0 GB | 0,0 GB | — | passa |
| boots | 3 | 3 | 3 | — | passa |

O decode maior do `t8k` não prova um ganho: as respostas têm tamanhos diferentes, e há 3 boots por braço.

## Por boot

| boot | `MLXCore` aberto | cold TTFT (s) | TTFT do `tool_turn` (s) | decode warm, mediana (tok/s) | pico de wired (GB) | cenários | corretos |
|---|---|---:|---:|---:|---:|---|---|
| `k2k` c1 | sim | 333,206 | 1,532 | 123,9 | 81,36 | 5, com `middle_mutation` | 5/5 |
| `t8k` t2 | sim | 332,178 | 1,529 | 121,8 | 81,22 | 5, com `middle_mutation` | 5/5 |
| `t8k` t3 | sim | 332,153 | 1,532 | 131,9 | 79,35 | 4 | 4/4 |
| `k2k` c4 | não | 332,177 | 1,543 | 117,2 | 79,31 | 4 | 4/4 |
| `k2k` c5 | não | 332,148 | 1,531 | 114,7 | 79,31 | 4 | 4/4 |
| `t8k` t6 | não | 332,217 | 1,531 | 120,9 | 79,49 | 4 | 3/4, 1 truncado |

## Evento: fim do `MLXCore` no meio da fila

O `MLXCore` (PID 86912) usava 100% de um núcleo de CPU. O usuário mandou encerrá-lo, e a sessão que abriu esta campanha
enviou SIGTERM às 19:08:14, entre os boots `t3` e `c4`. A fila não foi tocada. Os boots `c1`, `t2` e `t3` rodaram com o
processo, e os boots `c4`, `c5` e `t6` rodaram sem ele. Os braços não ficaram equilibrados: 2 de 3 no `t8k`, 1 de 3 no `k2k`.

| comparação | razão `T_turno` | razão cold TTFT | razão decode | wired `t8k` − `k2k` | regras |
|---|---:|---:|---:|---:|---|
| todos os boots | 0,949 | 1,000 | 1,078 | −0,14 GB | passam |
| só com `MLXCore` (c1 contra t2, t3) | 0,982 | 0,997 | 1,023 | −0,14 GB | passam |
| só sem `MLXCore` (c4, c5 contra t6) | 0,967 | 1,000 | 1,049 | +0,18 GB | passam |

- **Cold TTFT do mesmo braço, com e sem o processo:** `t8k` 332,178 e 332,153 s contra 332,217 s; `k2k` 333,206 s contra
  332,177 e 332,148 s. A maior diferença é de 0,3%.
- **Velocidade:** as três condições passam em todas as 49 combinações de boots dos dois braços.
- **Memória:** passa com o processo e sem ele. Nas 49 combinações, ela só falha (+1,9 GB) quando o `t2` entra e o `c1` sai. A
  causa é o cenário, não o `MLXCore`: só o primeiro boot de cada braço roda o `middle_mutation`, um segundo prefill
  inteiro, e o pico dele é ~2 GB maior nos dois braços. O `t3` rodou com o `MLXCore` e ficou em 79,35 GB, o nível dos boots sem ele.
- **Conclusão:** o veredito não depende do evento. As linhas "só com" e "só sem" têm 1 ou 2 boots por braço, e não 3.

## Gates a 256K

O `summarize_driver.py` só aplica os gates de needle, hit e HTTP a 32K e 128K (`GATE_CTX`). A 256K ele aplica só o
de swap. Por isso, o `gates passa` do `compare.md` não cobre os outros três. Conferidos à mão, com o critério do script:

- **HTTP:** zero erros nos 26 pedidos.
- **Hit:** 1,00 em `append` e `tool_turn`, nos dois braços.
- **Needles:** `k2k` 13/13; `t8k` 12/13. O `append` do `t6` chegou ao teto de 4096 tokens ainda no thinking, sem
  resposta. O script separa esse caso de uma needle errada e não o reprova.

No registro truncado, o fim do thinking lista "Record 000348...", "Record 000349..." e assim por diante. É um caso em 13, e
nenhum no `k2k`. A amostra não mostra se a tabela tem relação com ele. A Task 3 mede isso com teto de 131072 tokens.
Esse registro tem decode de 188,8 tok/s. Sem ele, as razões são 0,966 (`T_turno`) e 1,058 (decode), e as regras passam.

## Tabela e SSD por boot (`status.json`)

A última amostra do `/status` sai a cada 5 s, então o fim do boot pode faltar. A capacidade do cache é de 2.097.152
linhas nos dois braços, com 0 descartes e 0 erros de leitura.

| boot | linhas no cache | leitura do SSD (MB) | hit prefill | hit decode | estágio de decode p50 / p95 / máx (ms) | gap de decode p50 / p95 / máx (ms) |
|---|---:|---:|---:|---:|---|---|
| `k2k` c1 | 98.321 | 8,9 | 0,995 | 0,719 | 0,512 / 2,048 / 3,87 | 32,8 / 65,5 / 56,6 |
| `t8k` t2 | 74.274 | 12,6 | 0,994 | 0,720 | 0,256 / 1,024 / 2,57 | 32,8 / 65,5 / 54,6 |
| `t8k` t3 | 54.555 | 9,3 | 0,990 | 0,711 | 0,256 / 1,024 / 2,96 | 32,8 / 65,5 / 53,6 |
| `k2k` c4 | 51.634 | 4,6 | 0,989 | 0,691 | 0,512 / 1,024 / 2,22 | 65,5 / 65,5 / 55,1 |
| `k2k` c5 | 71.156 | 6,4 | 0,989 | 0,690 | 0,512 / 1,024 / 2,61 | 65,5 / 65,5 / 55,8 |
| `t8k` t6 | 62.254 | 10,6 | 0,989 | 0,793 | 0,256 / 1,024 / 2,67 | 65,5 / 65,5 / 57,2 |

O Splash arredonda p50 e p95 para o limite superior de uma faixa; por isso, eles podem passar do máximo.

Cada linha lida custa 170 bytes no `t8k` e 90 no `k2k`. A leitura total por boot não passa de 12,7 MB, e nenhum gap de
decode tem `ssd_read` como causa.

O `run-candidate.sh` avisou, nos 6 boots, que a memória não assentou em 120 s antes do boot.
