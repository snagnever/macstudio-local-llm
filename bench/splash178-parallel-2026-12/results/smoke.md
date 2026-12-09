# Smoke (08/12/2026, 20:23 a 20:41)

As seis execuções da tarefa `a` terminaram com `task_done`, sem erro HTTP e com o snapshot em 96 278 696 KiB.
O Claude Code 2.1.337 funciona com a 1.5.0 e com o mlx-serve 26.10.3, então nenhuma célula sai da fila.

| ordem | célula | tag | wall | contexto no `/status` | `concurrent_requests` | `Done` no servidor / requests no proxy |
|---:|---|---|---:|---:|---:|---|
| 1 | `v178` | `smoke` | 29,3 s | 131072 | 4 | 6 / 6 |
| 2 | `v178c8` | `smoke` | 31,4 s | 131072 | 8 | 6 / 6 |
| 3 | `v177` | `smoke` | 30,3 s | 131072 | 4 | 7 / 7 |
| 4 | `v150` | `smoke` | 35,4 s | 131072 | sem o campo | 6 / 6 |
| 5 | `mlx` | `smoke` | 39,5 s | não se aplica | não se aplica | não se aplica |
| 6 | `v178` | `smoke2` | 31,4 s | 131072 | 4 | 9 / 9 |

No fim, a fila religou o servidor do usuário na 1.7.7 em 27 s.
