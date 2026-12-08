# Flash-Next com `--max-memory 64G` em uma sessão de 256K (08/12/2026)

**O limite de 64G não passa. Ele libera 9 GB de memória wired, mas cada turno fica 16% mais lento (a regra aceita 10%).**
O launcher do driver não muda.

Os dois braços usam o `k2j` (Swift 1.5 `IQ4_XS`, Splash 1.7.7, contexto 262144). São 3 boots por braço, na ordem
`c m m c c m`, das 16:13 às 17:16 do relógio do rig, todos com `rc=0`.

| medida | sem limite (`k2j`) | `--max-memory 64G` (`k2j64`) | regra | veredito |
|---|---:|---:|---|---|
| pico de memória wired | 81,1 GB | 72,1 GB | ≥ 8 GB a menos | passa (9,0 GB) |
| `T_turno` | 6,2 s | 7,2 s | ≤ 1,10 × | **falha (1,16 ×)** |
| cold TTFT | 337,7 s | 341,7 s | ≤ 1,10 × | passa (1,01 ×) |
| gates (HTTP, needles, hit, swap) | passa, 13/13 | passa, 13/13 | passa nos dois | passa |
| decode | 110,5 tok/s | 94,2 tok/s | — | 15% menor |
| memória livre mínima | 5,4 GB | 14,5 GB | — | — |

Tabela do script: [compare.md](compare.md).

## Detalhes

- **A diferença de velocidade não é ruído entre boots.** O `T_turno` por boot vai de 5,7 a 6,4 s sem limite e de 7,2 a
  7,3 s com 64G.
- **A economia depende da carga.** O pico de 81,1 GB vem do boot que também roda o `middle_mutation`, um segundo prompt
  de 256K. Nos boots sem esse cenário, o pico é de 79,3 GB contra 71,9 GB, uma economia de 7,4 GB.
- **Experts:** 22083 de 24576 ficam na RAM com 64G, e 10% ficam no SSD.
- **Leitura do SSD:** 360 a 367 GB por boot com um prompt frio de 256K, e 609 GB no boot com dois. O controle não lê
  experts do SSD.
- **Pausas:** a maior pausa de decode é de 0,10 s com 64G e 0,06 s sem limite.

## Desvio

A fila não religou o driver no fim. O Splash libera a porta antes de o processo terminar, e o start seguinte foi recusado
(`Splash is already serving`). O driver voltou às 17:27:58 por um start manual. O `chain-memcap.sh` agora tenta de novo; essa
correção não rodou no rig.

Fontes: `k2j-262144-t1.0-c*.jsonl`, `k2j-262144-t1.0-m*.jsonl` e [status.json](status.json).
