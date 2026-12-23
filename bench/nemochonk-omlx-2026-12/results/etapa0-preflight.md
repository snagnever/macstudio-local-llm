# Etapa 0: pré-voo no rig

Data: 22/12/2026, 21:46 a 21:50 (horário do rig). Rig: Mac Studio M4 Max 128 GB (`Mac16,9`), macOS 26.6.2.

## Código

- A sessão roda no próprio rig. O `ssh vitor@mac-studio` do plano não é usado.
- Worktree: `~/LocalProjects/local-llms/.claude/worktrees/bench+nemochonk-omlx-2026-12`, no commit `2fe6fd907`. O plano
  previa `~/LocalProjects/macstudio-local-llm-nemochonk`. O `~/LocalProjects/macstudio-local-llm` e o
  `~/LocalProjects/local-llms` usam o mesmo repositório git, então a branch só pode ter um worktree.
- `pgrep -fl "queue.sh|start.sh"` não devolveu nada. Nenhuma outra fila usa o rig.

## Runtime

| item | valor |
|---|---|
| oMLX | 0.8.8, wheel com o SHA-256 do plano, em `~/.local/opt/qwen38/omlx-v0.8.8/` |
| MLX | `mlx` 0.32.5, `mlx-metal` 0.32.5 |
| `mlx-lm` | 0.32.3.dev8+g0d4d3d04f |
| `mlx-vlm` | 0.8.1 |
| `sysctl iogpu.wired_limit_mb` | 124518 |

Kernels nativos (`native_kernel_status()`):

```
{'attention': {'available': True, 'import_error': None}, 'lowbit': {'available': True, 'import_error': None},
 'oqh': {'available': True, 'import_error': None}, 'quant_matmul': {'available': True, 'import_error': None},
 'sparse_index': {'available': True, 'import_error': None}}
```

Os cinco kernels carregam. A condição de parada 1 da seção "Execução" não ocorreu.

## Pack

- Revisão `a4c320e9bbdc8185075ba58cf82cf51c6d71ca73`, a requantização de 22/12. O recibo do download fica em
  [`etapa0-download.json`](etapa0-download.json).
- O `PACK_BYTES` antigo (58472963532) somava o `.gitattributes`, de 1570 bytes. O `check_pack` não conta arquivos
  ocultos, então o download da revisão antiga terminaria com a saída 67. O valor novo, 58472961943, é a soma dos
  arquivos visíveis da revisão nova, lida da API do Hugging Face.

## Estado do rig antes do smoke

| item | valor |
|---|---|
| disco livre | 423 GB antes do download |
| swap usado | 511,56 MB de 2048 MB |
| wired | 75,3 GB, com o driver `t8k` carregado na porta 8585 |
| portas 8000 e 11234 | livres |
| Docker Desktop | ligado, com um contêiner do MCP `sharp-search` |

O smoke do `ncx` não cabe com o driver carregado: 75,3 GB de wired mais 58,5 GB do pack passam do limite de 118 GB.
O `smoke.sh` sozinho não para a porta 8585; só o `queue.sh` faz isso.
