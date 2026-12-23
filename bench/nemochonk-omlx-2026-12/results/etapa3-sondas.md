# Etapa 3: contexto longo, tool calls e pt-BR do `ncx` (fase `c`)

Data: 2026-12-22 e 2026-12-23, das 23:57 às 00:33.

| regra | resultado | medida |
|---|---|---|
| Contexto longo | passa | 8/8 a 131072 e 8/8 a 262144 (16/16) |
| Tool calls | passa | 20/20 sessões em `fp0`, 100 turnos, zero turnos só de thinking |
| Idioma | passa | 0 vazamentos em 30 respostas |
| Memória | passa | wired no pico 71,4 GB, swap sem mudança, zero recusas |

- O `reasoning_only.py` conta 0 turnos só de thinking em 100 linhas de `toolcall/ncx-fp0.jsonl`.
- O jundot/omlx#6638 (texto cortado antes do marcador de tool call) não aparece nas 20 sessões.
- Eu li 10 das 30 respostas em pt-BR. As 10 estão em português e respondem ao pedido.
- O aviso da fase `b` (resposta só de thinking no `middle_mutation`) não se repete nas sondas de tool call.

## Correção no `decide.py`

O `decide.py` esperava 16 perguntas por faixa e marcava "Contexto longo" como sem dados. A sonda tem 8 perguntas por faixa, 16 no total, igual ao registro do `t8k` em `flashnext-ngram-q8-2026-12/results/longctx/`. Eu mudei `LONGCTX_QUESTIONS` para 8 e ajustei os testes.
