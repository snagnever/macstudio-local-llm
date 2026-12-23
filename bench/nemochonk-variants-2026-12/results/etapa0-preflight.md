# Etapa 0: pré-voo no rig

Data: 23/12/2026, 16:26 a 16:30 (horário do rig). Rig: Mac Studio M4 Max 128 GB (`Mac16,9`), macOS 26.6.2.

| item | valor | situação |
|---|---|---|
| Código | worktree `~/LocalProjects/macstudio-local-llm-nemovar`, branch `bench/nemochonk-campaigns`, commit `f750586ea` | limpo |
| Testes da campanha | 117 passam no rig | ok |
| Outra fila | `pgrep` de `queue`, `start.sh`, `run-candidate` e `bench2` não devolve nada | ok |
| Disco | 366 GB livres; a fila exige 150 GB | ok |
| Swap | 513 MB em uso | ok; o guard mede o aumento a partir da partida da fila |
| `iogpu.wired_limit_mb` | 124518 | igual ao da nemochonk-omlx-2026-12 |
| GPU | 39,8 °C, uso abaixo de 1% | ok |
| Porta 8585 | Splash 1.8.2 com o Swift 1.5 `IQ4_XS` e a tabela n-gram `Q8_0`, contexto 262144 | no ar; a fila para e religa |
| Portas 8000, 8080 e 11234 | sem servidor | ok |
| Pack do `nch` | 58436220163 bytes de pesos, igual ao fixado em `arms.py` | ok |
| Prompts de recusa | `logs/datasets/advbench.csv` e `jbb.csv`; o `start.sh` confere o SHA-256 | presentes |
| `bench2.py` da bateria | submódulo no checkout `~/LocalProjects/local-llms`, commit `2403125`, com `.venv` | ok |
| Claude Code no `PATH` | 2.1.353 | igual ao da campanha do controle |

**Docker Desktop:** está ligado, com um contêiner do MCP `sharp-search` (225 MB de memória, 0,3% de CPU). A máquina
virtual do Docker usa 1,8 GB. Esta sessão não iniciou o Docker, então ele continua ligado durante a fila. O controle
rodou com o Docker fechado. O efeito esperado na velocidade é pequeno, mas eu não o medi.
