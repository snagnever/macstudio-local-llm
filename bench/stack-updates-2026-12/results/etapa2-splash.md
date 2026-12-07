# Etapa 2 — validação curta do Splash 1.7.7 (06/12/2026)

**Nenhum bug anterior voltou, e a 1.7.7 passa nas quatro regras do Splash. O launcher passa para a 1.7.7.**
Com um stream, a 1.7.7 empata com a 1.6.1 (`T_turno` 1,017 × a 32K e 1,000 × a 256K). Com duas sessões de
256K, o pior stream fica 14% mais rápido. Os turnos de tool refazem 4 a 5 vezes menos prefill (#947
corrigido). Sob `--max-memory 64G`, a 1.7.7 tem mais gaps curtos que a 1.6.1, todos dentro do gate.

Todos os braços usam o `k2`. Tag `j` = 1.7.7 (`k2j`), tag `h` = 1.6.1 (`k2h`). Fila `logs/chain-t2.sh`, de 15:05
às 20:38 do relógio do rig, um boot por posição, todos com `rc=0`.

## Bugs anteriores

| Bug | Voltou? | Medida | Fonte |
|---|---|---|---|
| Duas sessões de 256K até 65% mais lentas, espera por memória de 30 s (1.6.0) | não | pior stream 0,86 × o da 1.6.1; `claim_wait` 0 s nos 4 boots | [claims-t2.md](claims-t2.md), `k2c2LL-262144-*` |
| Gaps de 48 a 88 s sob 64G (1.5.0) | não | maior gap 5,86 s; p99 0,50 s | [churn-177.jsonl](churn-177.jsonl) |
| Update apaga o snapshot de outro commit (1.6.1) | não | o `k2h` sobe com `--offline` depois de cada boot da 1.7.7; o snapshot `0142554` fica em 96.278.696 KiB | [etapa1-smoke.md](etapa1-smoke.md), `logs/chain-t2.log` |
| Linha de log que o parser do Claude Code não lê (1.6.1) | não | o parser lê o log da 1.7.7; 8 requests iguais aos do proxy | [etapa1-smoke.md](etapa1-smoke.md#parser-do-log-da-177-step-7) |
| Tool calls quebradas (#883, #899, #862) | não | `fp0` 25/25 turnos; nenhum turno da 1.7.7 com JSON inválido ou tool como texto | `toolcall/k2j-fp*-t2.jsonl` |
| Cada turno de tool refaz o prefill da resposta anterior (#947) | corrigido | tokens sem cache por turno, p50: 57 contra 112 (`fp0`), 44,5 contra 202 (`fp1`) | `toolcall/*-t2.jsonl` |
| Decode de MoE mais lento em M4 (#898) | não | decode 110,8 contra 112,4 tok/s a 32K; 111,3 contra 110,4 a 256K | [decide-t2.md](decide-t2.md) |

## Step 1: contrato e restart

`api_contract.py --version 1.7.7` no `k2j` a 32768: C1 a C6 e C8 passam. **C7 falha, igual à 1.6.1**: a C7
espera que o turno seguinte reuse os tokens da resposta depois do corte do thinking, mas o cache cobre só
320 dos 332 tokens do primeiro prompt. A [etapa1 da splash161](../../splash161-2026-11/results/etapa1-contrato.md)
registra o mesmo valor (320) na 1.5.0, na 1.6.0 e na 1.6.1. Não é um bug que voltou.

`engine_restart.py`: o veredito do script é `pass: false`, mas por uma mudança de comportamento, não por um
bug. A 1.6.1 devolvia 503 com `Retry-After` durante o restart do engine. A 1.7.7 segura o pedido e o refaz
dentro do servidor (log: `Retry · request 1/2 · after the engine restart`). O stream termina (`done: true`,
4103 chunks, sem erro), o pedido é servido em menos de 2 × o tempo de boot e o contexto fica em 32768. Os
checks `engine_recovering` e `retry_after` falham porque o cliente nunca vê o 503.

Fontes: [contract-177.jsonl](contract-177.jsonl), [engine-restart-177.json](engine-restart-177.json).

## Step 2: um stream

`cache_probe`, um boot por posição: a 32768 `h j j h`, a 262144 `j h h j`. Os segundos boots de cada braço
pulam o `middle_mutation`.

| Braço | Contexto | `T_turno` | Cold TTFT | Warm TTFT | Hit | Decode | Wired peak | Swap Δ | Erros HTTP | Needles |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| `k2h` | 32K | 6,0 s | 33,1 s | 1,50 s | 0,96/0,96 | 112,4 | 78,1 GB | 0 | 0 | 9/9 |
| `k2j` | 32K | 6,1 s | 33,1 s | 1,50 s | 0,96/0,96 | 110,8 | 77,0 GB | 0 | 0 | 9/9 |
| `k2h` | 256K | 6,2 s | 337,2 s | 1,60 s | 1,00/1,00 | 110,4 | 82,5 GB | 0 | 0 | 9/9 |
| `k2j` | 256K | 6,2 s | 337,9 s | 1,60 s | 1,00/1,00 | 111,3 | 81,4 GB | 0 | 0 | 9/9 |

Razão `T_turno(k2j) / T_turno(k2h)`: **1,017** a 32K e **1,000** a 256K. `decide.py`: VERDICT pass. A 1.7.7
usa cerca de 1 GB a menos de memória wired. Tabela completa em [decide-t2.md](decide-t2.md).

## Step 3: duas sessões

`k2c2LL` a 262144, ordem `h j j h`, `/status` a cada 5 s.

| Boot | Versão | s1 | s2 | Pior stream | Warm TTFT da tool, s1 / s2 | Decode somado | Aux p50 | Wired peak | Needles |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| `h1` | 1.6.1 | 15,1 s | 17,1 s | 17,1 s | 1,59 / 4,09 s | 77,2 | 2,44 s | 94,9 GB | 4/5, 5/5 |
| `j2` | 1.7.7 | 14,8 s | 15,1 s | 15,1 s | 1,59 / 4,06 s | 85,0 | 2,78 s | 89,7 GB | 5/5, 4/5 |
| `j3` | 1.7.7 | 14,9 s | 11,6 s | 14,9 s | 1,59 / 1,79 s | 90,5 | 2,95 s | 89,9 GB | 5/5, 5/5 |
| `h4` | 1.6.1 | 15,0 s | 17,8 s | 17,8 s | 1,59 / 4,06 s | 75,3 | 2,73 s | 94,6 GB | 5/5, 5/5 |

- **Média do pior stream:** 17,45 s na 1.6.1, 15,0 s na 1.7.7. Razão **0,860**.
- **`claim_wait`:** 0 s nos 4 boots ([claims-t2.md](claims-t2.md)).
- **Decode somado:** 11% a 20% maior na 1.7.7, com 5 GB a menos de memória wired.
- **Needles:** os dois needles errados são do modelo. No `h1`, o `middle_mutation` do s1 parou por `length` em
  4096 tokens. No `j2`, o `tool_turn` do s2 respondeu uma conta errada. Nenhum erro HTTP, nenhum stall.
- **Gate "no overlap" do `summarize_parallel.py`:** falha nos 4 boots, nas duas versões, como na splash161.
  A regra do plano usa só o pior stream.
- **Chamadas auxiliares:** p50 de 2,44 a 2,73 s na 1.6.1 e de 2,78 a 2,95 s na 1.7.7. Elas não entram na regra.

## Step 4: pressão de memória

`serving_load.py churn` de 15 min, 3 sessões, 131072, `--max-memory 64G`. As duas versões subiram com 64G.

| Versão | Requests | Sem resposta | Maior gap | p99 gap | Gaps > 5 s | TTFT mediano | Decode mediano (cliente) | Reservas negadas |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1.6.1 | 225 | 3 (400) | 3,85 s | 0,47 s | 0 | 6,1 s | 45,6 tok/s | 5.474 |
| 1.7.7 | 225 | 3 (400) | 5,86 s | 0,50 s | 1 | 6,1 s | 41,9 tok/s | 10.166 |

- **Respostas 400:** as 3 de cada versão são `context_length_exceeded` na rodada 75. O cliente cresce o prompt
  a cada rodada e passa de 131072 tokens antes do fim dos 15 min. A splash161 teve as mesmas 3 respostas na
  1.6.1 e não as contou como falha do servidor. O `summarize_load.py` marca `stall=fail` por causa delas.
- **Causas dos gaps (`decode_gap_causes`):** na 1.7.7, 330 gaps de `prefill_unit` somam 190 s, contra 218 gaps
  e 116 s na 1.6.1. A 1.7.7 intercala mais o prefill de uma sessão com o decode das outras. Ela tem 2 gaps de
  `claim_wait` (1,3 s no total) e 1 de `ssd_read`; a 1.6.1 tem 0 e 7.
- **Reservas de memória negadas:** quase o dobro na 1.7.7. A pressão do sistema ficou `normal` nas duas.

## Step 5: tool calls e prefill por turno

`toolcall-probe.sh` com 5 sessões por perfil, 4 turnos por sessão, `--max-tokens 2048`.

| Versão | `fp0` sessões | `fp1` sessões | Turnos só de raciocínio | Sem cache por turno, p50 / p90 (`fp0`) | (`fp1`) |
|---|---:|---:|---:|---:|---:|
| 1.6.1 | 5/5 | 3/5 | 0 | 112 / 280 | 202 / 826 |
| 1.7.7 | 5/5 | 2/5 | 0 | 57 / 65 | 44,5 / 52,7 |

- **Falhas no `fp1` (frequency penalty 1):** na 1.6.1, um turno com argumentos de tool que não são JSON e um
  turno sem tool, os dois parados por `length`. Na 1.7.7, um turno sem tool parado por `length` e duas sessões
  que não gravaram o valor final certo. São falhas do modelo com penalidade alta, e a regra aceita 1 sessão
  a menos.
- **Prefill por turno:** a 1.7.7 reprocessa 57 tokens por turno na mediana, contra 112 na 1.6.1, e o p90 cai de
  280 para 65. É o efeito esperado da correção da #947.

## Vereditos

| Regra | Medida | Veredito |
|---|---|---|
| **Sem bug de volta** | zero erros HTTP do servidor (as 400 do churn são do gerador); `k2h` sobe com `--offline`; parser lê o log; tool calls `fp0` 5 = 5, `fp1` 2 ≥ 3 − 1 | **passa** |
| **Velocidade** | `T_turno` 1,017 a 32K e 1,000 a 256K (≤ 1,03) | **passa** |
| **Duas sessões** | pior stream 0,860 (≤ 1,10); `claim_wait` máximo 0 s (≤ 5 s) | **passa** |
| **Stall** | maior gap 5,86 s (≤ 10); p99 0,50 s (≤ 5); todo request respondido, menos os 3 do limite de contexto | **passa** |
| **Prefill por turno** | p50 57 contra 112 tokens (só registro) | — |
| **Trocar o launcher** | as quatro regras passam | **passa** |

O Step 7 troca o binário padrão do `serve-flashnext-splash.sh` para a 1.7.7. A 1.6.1 fica como rollback por
`FLASHNEXT_SPLASH_BIN`.
