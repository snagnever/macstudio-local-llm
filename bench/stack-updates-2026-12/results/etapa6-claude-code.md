# Task 6: Pares do Claude Code (2026-12-07)

> **Ressalva (09/12/2026): parâmetros fora da recomendação dos fabricantes.** Esta etapa usou o teto de saída do harness de 32768 (`harness.py`, `MAX_OUTPUT`), e os pares do Claude Code rodaram sem `CLAUDE_CODE_MAX_OUTPUT_TOKENS` (padrão do Claude Code). O fabricante recomenda até 131 072 tokens na resposta final e 262 144 no raciocínio, em tarefas de agente. A amostragem dos harnesses não foi auditada. Qwen4 em `xhigh` (padrão: `high`) e Inkling em `xhigh` (fabricante: `max`). Os números medidos não mudam; os vereditos do Qwen4 e do Inkling ficam suspensos até o reteste ([plano](../../qwen4-vs-flashnext-2026-12/plan.md)).


**O `q4j` passa na regra "Claude Code" e o `i2sj` falha. O `i2sj` é o mais rápido dos três (wall do par 0.65 × e 0.74 × o do `k2j`), mas deixa 1 das 12 tarefas sem cumprir. O `q4j` cumpre as 12 e gasta cerca do dobro de tokens de saída do `k2j`.**

Tarefas c e d ao mesmo tempo, contexto 131072, Claude Code 2.1.337, Splash 1.7.7. Fila `logs/chain-t6.sh`, com 3 boots por peso e perfil, na ordem do plano. `rc2` é o par simples. `rc2s` é o par com subagents.

## Regra "Claude Code"

A regra pede todas as tarefas cumpridas e wall do par ≤ 1.25 × o do `k2j`.

| perfil | métrica | `k2j` | `q4j` | `i2sj` |
|---|---|---:|---:|---:|
| `rc2` | wall do par, média | 365.4 s | 384.3 s | 236.9 s |
| `rc2` | razão contra o `k2j` | | 1.05 | **0.65** |
| `rc2` | tarefas cumpridas | 6/6 | 6/6 | 6/6 |
| `rc2s` | wall do par, média | 553.1 s | 663.1 s | 410.8 s (2 pares) |
| `rc2s` | razão contra o `k2j` | | 1.20 | **0.74** |
| `rc2s` | tarefas cumpridas | 6/6 | 6/6 | **5/6** |
| | **veredito** | | **passa** | **falha** |

O wall do par é o maior das duas sessões. O `summarize_claude.py` tira da média o par que tem uma tarefa sem cumprir.

## A tarefa que falhou

É a tarefa d do `i2sj` no boot 7 do `rc2s`. O servidor respondeu a todos os requests e a sessão saiu com exit 0.

- **Erro:** para apagar os backups mais antigos, o modelo trocou `tail -n +"$keep"` por `head -n -"$keep"`. O `head` do macOS recusa esse valor (`illegal line count`), e o `rotate.sh` não apaga nada. A lógica está certa para o `head` do GNU.
- **Sem teste do caso:** o modelo tentou testar a remoção, e o modo de permissões da sonda negou os comandos com `mktemp`. Os testes que ele escreveu só cobrem o caso em que nada é apagado.
- **Resposta final:** o modelo disse que os 8 testes passam e não avisou que a remoção ficou sem teste.

As permissões são iguais para os três pesos.

## Outras métricas

| perfil | métrica | `k2j` | `q4j` | `i2sj` |
|---|---|---|---|---|
| `rc2` | warm TTFT p50 / p90 | 0.3 / 0.6 s | 0.2 / 0.7 s | 0.3 / 1.7 s |
| `rc2` | warm tok/s p50 / mín | 99.3 / 41.0 | 155.4 / 68.7 | 110.4 / 35.2 |
| `rc2` | TTFT do primeiro prompt | 18.2 s | 9.2 s | 14.8 s |
| `rc2` | requests | 143 | 177 | 118 |
| `rc2` | tokens de saída por par | 32 500 | 64 327 | 21 442 |
| `rc2s` | warm TTFT p50 / p90 | 0.5 / 3.5 s | 0.2 / 1.3 s | 0.6 / 3.1 s |
| `rc2s` | warm tok/s p50 / mín | 94.3 / 19.5 | 120.4 / 27.4 | 95.6 / 22.4 |
| `rc2s` | TTFT do primeiro prompt | 20.0 s | 9.7 s | 16.4 s |
| `rc2s` | requests, concorrência máxima | 173, 5 | 302, 4 | 160, 5 |
| `rc2s` | tokens de saída por par | 47 513 | 116 939 | 31 504 |

- **Wall por par:**
  - `rc2`: `k2j` 360.8, 363.7 e 371.8 s; `q4j` 357.7, 375.8 e 419.3 s; `i2sj` 264.8, 199.3 e 246.6 s.
  - `rc2s`: `k2j` 483.8, 571.8 e 603.7 s; `q4j` 634.0, 705.2 e 650.0 s; `i2sj` 410.3, 411.2 e 335.7 s (o último é o par com a falha).
- **`q4j`:** decodifica mais rápido que o `k2j`, e o par demora mais porque ele escreve 2.0 × os tokens no `rc2` e 2.5 × no `rc2s`.
- **`i2sj`:** o ganho vem de menos tokens e menos requests. O tok/s p50 fica entre 1 e 11% acima do `k2j`.
- **Erros HTTP:** nenhum nos 1094 requests gravados. Destes, 1073 são turnos do modelo.
- **Espera por memória:** `claim wait 0` em todas as linhas dos 18 logs de boot.
- **Idioma:** nenhuma das 36 respostas finais tem caracteres CJK.

## Desvios

- **Nomes dos arquivos:** o `summarize_claude.py` espera `cc-rc2r<rep>-<tarefa>.json`, e esta fila grava `cc-rc2rc2-<pack>-<posição>-<tarefa>.json`. O resumo roda sobre links com a posição no lugar da rep, uma pasta por peso.
- **Traceback na fila:** cada boot termina com um `FileNotFoundError` do resumo da sonda de velocidade, que não roda neste perfil. Ele não afeta as sessões.

Fontes: `cc-rc2*-{c,d}.json`, `req-rc2*-{c,d}.jsonl`, [claude-k2.json](claude/claude-k2.json), [claude-q4.json](claude/claude-q4.json), [claude-i2s.json](claude/claude-i2s.json).
