# Task 9: 1M de contexto, Splash 1.7.7 contra 1.6.1 (2026-12-08)

**A 1.7.7 passa na regra "1M". O `T_turno` dela é 7.1 s, contra 7.2 s da 1.6.1 no mesmo dia (razão 0.986, limite 1.05).** O perfil `1m` do launcher funciona na 1.7.7 como na 1.6.1.

`k2` (Swift 1.5 `IQ4_XS`), contexto 1000000, prompt de cerca de 995 mil tokens. `cache_probe`, um boot por posição, ordem `k2j`, `k2h`, `k2h`, `k2j`, sem `middle_mutation`. Fila `logs/chain-t9.sh`, das 07:20 às 09:07 (relógio do rig), 4 boots com `rc=0`.

| braço | Splash | reps | `T_turno` | cold TTFT | warm TTFT | hit | decode | wired peak | swap Δ | erros HTTP | needles |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| `k2h` | 1.6.1 | 2 | 7.2 s | 1478.1 s | 2.00 s | 1.00/1.00 | 98.9 | 90.1 GB | 0 | 0 | 7/8 |
| `k2j` | 1.7.7 | 2 | 7.1 s | 1480.0 s | 2.00 s | 1.00/1.00 | 100.3 | 89.2 GB | 0 | 0 | 7/8 |

`decide.py --mode le --threshold 1.05 --ctx 1000000`: **VERDICT: pass.** Os 4 logs de boot não têm `capacity_exhausted`, e a janela inteira fica residente (`resident 1000000`).

- **Needles:** cada versão erra 1 de 8 respostas. O `k2h` `m1p3` (`append`) repete o código de 10% nas posições de 50% e 90%. O `k2j` `m1p4` (`tool_turn`) erra só o de 90%. As duas respostas terminam com `stop`. O mesmo tipo de erro aparece no `k2a` da 1.4.0 a 256K.
- **Contra a splash161:** a 1.6.1 deu 7.0 s e 101.7 tok/s em 1 rep. As 2 reps de hoje confirmam esse valor. O wired peak cai de 97.0 para 90.1 GB, e o run antigo incluía o `middle_mutation`.
- **Linhas `Error` nos logs:** são só os 404 de `/v1/tokenize`, que o Splash não tem. O probe usa o fallback.
- **Servidor do usuário:** voltou às 09:08 na primeira tentativa, com a 1.7.7 e 262144 de contexto.
- **Não medido:** o perfil `512k` na 1.6.1 e na 1.7.7, e a bateria de qualidade a 1M na 1.7.7.

Fontes: `k2j-1000000-t1.0-m1p{1,4}.jsonl`, `k2h-1000000-t1.0-m1p{2,3}.jsonl`.
