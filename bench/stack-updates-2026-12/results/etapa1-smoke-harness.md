# Etapa 1 — smoke dos harnesses (06/12/2026)

**Os quatro harnesses novos cumprem a tarefa `b` no `k2` com o Splash 1.7.7. Nenhum sai da matriz da Task 7.**
O OpenCode 2.4.5 falhou na primeira passada e passou depois de uma mudança no adaptador.

Não é um teste de harness: é a conferência de que cada versão nova fala com o servidor antes da matriz
(Review Focus 2). Servidor: `RIG_SPLASH_TAG=1.7.7 rig-server.sh start k2` (braço `rc2`, 131072). Sessões pelo
`run_session.py` da harness-delivery, pack `smoke-k2j`, tarefa `b`, 1 rep.

| Harness | Versão | `task_done` | Wall | Observação |
|---|---|---|---:|---|
| Claude Code | 2.1.337 | sim | 27,5 s | cópia limpa do binário (ver [etapa1-smoke.md](etapa1-smoke.md)) |
| OpenCode | 2.4.5 | sim | 53,9 s | segunda passada, com `--standalone` |
| `dsh` | 0.2.2-rc.5 | sim | 28,3 s | config por `--patch`, DeepSeek Search desligada |
| Pi | 1.8.0 | sim | 19,7 s | `--no-mcp` |

## OpenCode 2.4.5

Na primeira passada (14:50), a sessão saiu com exit 1 em 0,6 s: `Unrecognized flag: --pure`. A 2.4 tirou o
`--pure` e roda as sessões num serviço compartilhado em segundo plano, a não ser que `--standalone` peça um
servidor próprio. O adaptador agora passa `--standalone` a partir da 2.4 e `--pure` antes dela
(`test_opencode_24_drops_pure_and_runs_standalone`, commit `b823bf2`). A segunda passada (fila `chain-t1o`,
depois da Task 2) cumpriu a tarefa. O registro da segunda passada substitui o da primeira.

## Lista `--drop` da Task 7

Vazia: `claude`, `opencode`, `pi` e `dsh` entram na matriz.

Fontes: [harness-smoke/sessions/](harness-smoke/sessions/).
