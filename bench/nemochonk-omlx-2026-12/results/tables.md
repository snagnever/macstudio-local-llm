# Regras de decisão: `ncx` contra o `t8k`

Veredito: **second-model**

| regra | resultado | detalhe |
|---|---|---|
| Carga | passa | `{"failed": [], "unverified": ["effort_max", "sampling_forced"]}` |
| Memória | passa | `{"wired_peak_gb": 71.4, "swap_delta_gb": 0.0, "refused": 0}` |
| Velocidade | falha | `{"t_turno_ratio": {"131072": 1.278, "262144": 1.416}}` |
| Tool calls | passa | `{"sessions": 20, "right": 20, "thinking_only": 0, "out_total": 7848}` |
| Contexto longo | passa | `{"right": {"131072": 8, "262144": 8}}` |
| Qualidade | passa | `{"right": {"gpqa": 45, "livecodebench": 47, "humaneval": 143}, "total": 235, "control_total": 236, "loss": {"gpqa": -2, "livecodebench": 1, "humaneval": 2}}` |
| Idioma | passa | `{"leaks": 0, "answers": 30, "rows": 30}` |
| Claude Code | passa | `{"tasks": {"a": {"task_done": true, "wall_s": 59.7}, "b": {"task_done": true, "wall_s": 53.6}}}` |

| contexto | `T_turno` s | controle s | razão | cold TTFT s | decode quente tok/s | gates |
|---:|---:|---:|---:|---:|---:|---|
| 32768 | 6.603 | — | — | 28.2 | 96.1 | passa |
| 131072 | 7.41 | 5.8 | 1.278 | 136.0 | 88.0 | passa |
| 262144 | 8.352 | 5.9 | 1.416 | 294.4 | 80.6 | passa |
