# Etapa 1 — smoke dos braços novos (06/12/2026)

**Os três pesos sobem no Splash 1.7.7 e aceitam o esforço `xhigh`. O `k2h` da 1.6.1 sobe com `--offline`
depois de um boot da 1.7.7, e o snapshot `0142554` fica do mesmo tamanho. O Claude Code 2.1.337 cumpre a
tarefa `a` em 28,4 s.** Para isso, a campanha precisou de duas correções: fixar o draft dos packs novos e
usar uma cópia limpa do binário do Claude Code.

Rig: Mac Studio M4 Max, 128 GB. Horas do relógio do rig. Filas `chain-t1`, `chain-t1b` e `chain-t1c`.

## Starts

"Start" é o tempo entre o início do servidor e o `/health` (linhas `sampler + servidor` e `pronto` da fila).
O cold é o cenário `cold` do `cache_probe` a 32768.

| # | Braço | Runtime | Start | Draft que o log mostra | Cold TTFT | Decode | Needles |
|---|---|---|---:|---|---:|---:|---|
| 1 | `k2j` (primeiro start da 1.7.7) | 1.7.7 | 46 s | `incoai/Qwen3.8-Flash-Next-DFlash2` | 33,1 s | 113,0 tok/s | certas |
| 2 | `k2h`, `--offline`, depois da 1.7.7 | 1.6.1 | 23 s | `incoai/Qwen3.8-Flash-Next-DFlash2` | 33,2 s | 106,2 tok/s | certas |
| 3 | `k2j` (segundo start) | 1.7.7 | 27 s | `incoai/Qwen3.8-Flash-Next-DFlash2` | 33,1 s | 110,9 tok/s | certas |
| 4 | `q4j` | 1.7.7 | 17 s | `RadixArk/Qwen4-35B-A3B-Dflash2` | 16,3 s | 194,5 tok/s | certas |
| 4 | `i2sj` | 1.7.7 | 21 s | `incoai/Inkling-2-Mini-DFlash2` | 24,4 s | 115,8 tok/s | certas |

- **Review Focus 1:** o segundo start do `k2j` (27 s) fica abaixo de 2 × o start do `k2h` (46 s). A Task 2
  pode começar.
- **Registro de instalação:** cada troca de versão reescreve o registro do modelo. A 1.7.7 mostra
  `Updating ...: the GGUF metadata adapter changed`, e a 1.6.1 mostra `Reinstalling ...: invalid resolved
  model record`. O custo fica dentro dos starts acima. Na Task 2, que alterna as versões, os starts ficaram
  entre 21 e 27 s.
- **Bug da 1.6.1 que apagava snapshot:** o snapshot `0142554` mede 96.278.696 KiB antes e depois de cada
  start, da Task 0 ao fim da Task 2. Ele não voltou.

## Primeiro start do `q4j` e do `i2sj`: exit 69

No primeiro smoke (`smoke4` e `smoke5`), o `q4j` e o `i2sj` saíram com exit 69 em 2 min. O Splash 1.7.7
escolhe o draft certo, mas com `--offline` ele não resolve o draft: o cache tem o commit fixo e não tem
`refs/main`. O `splash_pack` agora passa `--draft-model` e `--draft-revision` para `q4` e `i2s` em todos os
braços (`j` e `rc`), com as revisões da tabela de pesos do plano (commit `51f342f`). O segundo smoke
(`smoke4b` e `smoke5b`) passou. O plano previa a correção só para o `i2s` e por `FLASHNEXT_SPLASH_XARGS`; o
ledger registra o desvio.

## Esforço `xhigh` (Step 5)

| Peso | `POST /v1/chat/completions`, `reasoning_effort: xhigh` | `POST /v1/messages`, `output_config.effort: xhigh` |
|---|---|---|
| `k2` | 200 | 200 |
| `q4` | 200 | 200 |
| `i2s` | 200 | 200 |

Nenhum peso recusa `xhigh` (Review Focus 4).

## Claude Code 2.1.337 (Step 6)

O primeiro `rc1` (`smoke6`) parou no timeout de 1828 s sem nenhum request. O binário do cask
`claude-code@latest` 2.1.337 ficava preso em `_dyld_start`: a pasta do Caskroom tinha quarentena `0381`,
sem o bit de aprovação do usuário, e o Gatekeeper esperava uma aprovação de primeiro uso que nenhuma sessão
gráfica respondia. Tirar o atributo do arquivo e da pasta não resolveu. Uma cópia byte a byte do mesmo
arquivo (mesmo SHA-256, assinatura válida da Anthropic) roda.

Com o pedido do usuário, a pasta do Caskroom foi trocada por uma pasta limpa com os mesmos bytes. A
campanha usa a cópia em `~/.local/opt/harness/claude-2.1.337/claude` (`CLAUDE_BIN` e `HARNESS_BIN_CLAUDE`).
O `brew upgrade` tinha apagado o `2.1.292` do Caskroom, que o `claude remote-control` do usuário executa; uma
cópia foi devolvida ao mesmo caminho, sem reiniciar o `remote-control`.

| Run | Runtime | Tarefa | Start | `task_done` | Wall | Requests |
|---|---|---|---:|---|---:|---:|
| `smoke6b` | 1.7.7 | `a` | 24 s | sim | 28,4 s | 8 |
| referência da splash161 (`rc1smoke5`) | 1.6.1 | `a` | — | sim | 38,4 s | — |

## Parser do log da 1.7.7 (Step 7)

O `parse_splash_log` lê as linhas da 1.7.7 sem mudança. Duas fixtures novas vêm do `smoke6b`:

- `tests/fixtures/splash-177-log.txt`: 3 linhas `Started` e 3 `Done`. O
  `test_parse_splash_log_reads_177_lines` confere tokens de entrada, cache, saída, TTFT e tok/s dos 3 requests.
- `tests/fixtures/splash-177-session-log.txt` e `req-rc1smoke6b-a.jsonl`: o log da sessão inteira e o JSONL
  do proxy `request_log.py`. O `test_parse_splash_log_counts_match_proxy` confere 8 requests nas duas fontes,
  com os mesmos tokens na mesma ordem.

As linhas `Done` da 1.7.7 terminam em `· N tok/cycle`; a regex do parser não ancora o fim, então elas casam.
O log do smoke não tem linha `Retry`; o `test_parse_splash_log_ignores_retry` cobre essa linha com um texto
sintético.

Fontes: [k2j-32768-t1.0-smoke1.jsonl](k2j-32768-t1.0-smoke1.jsonl),
[k2h-32768-t1.0-smoke2.jsonl](k2h-32768-t1.0-smoke2.jsonl), [k2j-32768-t1.0-smoke3.jsonl](k2j-32768-t1.0-smoke3.jsonl),
[q4j-32768-t1.0-smoke4b.jsonl](q4j-32768-t1.0-smoke4b.jsonl), [i2sj-32768-t1.0-smoke4b.jsonl](i2sj-32768-t1.0-smoke4b.jsonl),
[cc-rc1smoke6b-a.json](cc-rc1smoke6b-a.json), [req-rc1smoke6b-a.jsonl](req-rc1smoke6b-a.jsonl).
