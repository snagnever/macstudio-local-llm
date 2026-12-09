# Etapa 4 — tool calls, contexto longo e idioma (07/12/2026)

> **Ressalva (09/12/2026): parâmetros fora da recomendação dos fabricantes.** (1) A sonda limitou cada turno a `--max-tokens 2048`, em todos os braços. As falhas "turno cortado sem tool" foram cortes em 2048 (`k2j` 5, `q4j` 8, `i2sj` 5 no `fp1`), e a única falha do `q4j` no `fp0` (s13) também. (2) O `fp1` (`frequency_penalty` 1) está fora da recomendação de todos os fabricantes. O NO-GO do Qwen4 em "Tool calls" e em "Idioma" vem do `fp1`: 7/20 contra 12/20 do `k2j`, e CJK só no `fp1`. No `fp0` o `q4j` fez 19/20 contra 20/20 do `k2j`, o que passa na regra (≥ `k2j` − 1), sem mistura de idioma. O veredito do Qwen4 fica suspenso até o reteste ([plano](../../qwen4-vs-flashnext-2026-12/plan.md)). O contexto longo usou `max-tokens` 4096, e os três braços fizeram 16/16, então não muda veredito. Os números medidos não mudam.


**O `i2sj` passa em "Tool calls" e em "Contexto longo". O `q4j` passa em "Contexto longo" e falha em "Tool
calls": 7 de 20 sessões certas com frequency penalty 1, contra 12 do `k2j`.** Sem penalidade, o `q4j` acerta 19
de 20. O `q4j` também mistura caracteres CJK no texto, só com a penalidade.

Todos os braços usam o Splash 1.7.7. Fila `logs/chain-t4.sh`.

## Tool calls

`toolcall-probe.sh` a 65536, 20 sessões por perfil, 4 turnos por sessão, `--max-tokens 2048`. `fp0` = sem
penalidade, `fp1` = frequency penalty 1.

| Braço | `fp0` sessões certas | `fp1` sessões certas | `fp1`: turno cortado sem tool | `fp1`: resposta final incompleta | Turnos só de thinking com `stop` |
|---|---:|---:|---:|---:|---:|
| `k2j` | 20/20 | 12/20 | 5 | 3 | 0 |
| `q4j` | 19/20 | **7/20** | 8 | 5 | 0 |
| `i2sj` | 20/20 | 13/20 | 5 | 2 | 0 |

- **Turno cortado sem tool:** o turno chega a 2048 tokens dentro do raciocínio e não chama a tool. Com `fp1`, o
  raciocínio quase sempre vira uma lista de palavras soltas. Os três pesos fazem isso. O erro do `q4j` em `fp0`
  (s13) também é um corte em 2048 tokens, sem lista de palavras.
- **Variação do `fp1` no mesmo peso:** o `k2` acertou 11/20 na 1.5.0, 16/20 na 1.6.1
  ([splash161](../../splash161-2026-11/results/etapa6-qualidade.md)) e 12/20 aqui, na 1.7.7. A amostra não separa
  uma piora da 1.7.7 de ruído.
- **Bug #978 (o turno fecha dentro do raciocínio, com `stop`):** não apareceu. O `reasoning_only.py` conta 0 nas
  120 sessões.
- **`exit 2` da sonda:** o `q4j` e o `i2sj` saem com 2 porque a última sessão (s20) errou. O servidor não falhou.
  As 20 sessões de cada perfil estão nos JSONL.

## Contexto longo

`longctx_probe.py`, 8 perguntas por contexto, num servidor de 262144.

| Braço | 131072 | 262144 | Total |
|---|---:|---:|---:|
| `q4j` | 8/8 | 8/8 | 16/16 |
| `i2sj` | 8/8 | 8/8 | 16/16 |

**Uma perda de cache no `q4j`:** a quarta pergunta a 131072 refez o prefill inteiro (118.642 tokens, 76 s). O log
mostra `cached 0 · KV matched 118,560 tokens past the last state`: o KV estava no cache, mas o servidor não tinha
um estado recorrente para retomar. Aconteceu em 1 das 14 perguntas que podiam reusar o prompt. O `i2sj` reusou
o cache nas 14.

## Idioma

Sessões com caracteres Han, Hangul ou Kana no último texto salvo. Nas sessões cortadas, o texto é o do turno
que falhou.

| Braço | `fp0` | `fp1`, resposta ou raciocínio | `fp1`, só na resposta |
|---|---:|---:|---:|
| `k2j` | 0/20 | 0/20 | 0 |
| `q4j` | 0/20 | 8/20 | 4 |
| `i2sj` | 0/20 | 0/20 | 0 |

No pior caso (s15), a resposta tem 1.371 caracteres CJK. O veredito final da regra "Idioma" soma a bateria
(etapa 5) e a matriz (etapa 7).

## Vereditos

| Regra | `q4j` | `i2sj` |
|---|---|---|
| **Tool calls** (≥ `k2j` − 1 em `fp0` e `fp1`; zero turnos só de thinking) | **falha** (19 ≥ 19; 7 < 11) | **passa** (20 ≥ 19; 13 ≥ 11) |
| **Contexto longo** (16/16) | **passa** | **passa** |
| **Idioma** nestas sondas (taxa ≤ a do `k2` + 0,01) | **falha** (8/40 contra 0/40) | **passa** (0/40) |

Fontes: `toolcall/*-v177.jsonl`, [cjk-v177.jsonl](toolcall/cjk-v177.jsonl) (contagem de caracteres CJK por sessão, sem o texto), `longctx/*.jsonl`.
