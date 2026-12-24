# Etapa 1: smoke do `cv2` e do `chh` a 262144

Data: 23/12/2026. Runtime: oMLX 0.8.8, porta 8000, Lightning MTP ligado. O driver da porta 8585 estava parado. O
Docker Desktop estava aberto (ver [etapa0-preflight.md](etapa0-preflight.md)). Dados:
[`smoke-cv2.json`](smoke-cv2.json), [`smoke-chh.json`](smoke-chh.json), [`pack-cv2.json`](pack-cv2.json) e
[`pack-chh.json`](pack-chh.json).

## Resultado

A regra "Pack" passa nos dois braços (`decide.py load`).

| item | `cv2` | `chh` |
|---|---|---|
| conferência do pack contra o `nch`, 5 itens | passa | passa |
| tensores de experts iguais aos do `nch` | 116 de 116 | 116 de 116 |
| módulos `mxfp4` / 8 bits | 58 / 217 | 58 / 217 |
| chat template igual ao do `nch` | sim | sim |
| `/health`, contexto 262144, níveis `low`, `high`, `max` | passa | passa |
| agulha a 32K (26 508 tokens): `amber-7391` | passa | passa |
| tool call com `tool_choice: "required"` | passa | passa |
| cache da segunda requisição | 24 576 de 26 505 tokens | 24 576 de 26 505 tokens |
| linhas `MTP[` no `server.log`, aceitação | 6 linhas, 51,0% a 84,2% | 6 linhas, 53,7% a 81,8% |
| `sampling_forced` | não conferido | passa |
| `effort_applied` | não conferido | não conferido |

## Medidas do smoke

Uma amostra por medida. Elas não entram nas regras.

| medida | `cv2` | `chh` |
|---|---:|---:|
| tempo da linha, com boot e parada do servidor | 168 s | 172 s |
| carga do modelo | 7,55 s | 9,96 s |
| TTFT frio de 26 508 tokens | 28,61 s | 28,54 s |
| TTFT com cache | 2,38 s | 2,37 s |
| wired no pico | 63,89 GB | 63,60 GB |

## Itens não conferidos

- **`sampling_forced` do `cv2`.** As duas respostas sem sampling, com o mesmo `seed`, diferem entre si. A comparação
  não conclui nada. O `ncx` teve o mesmo resultado na campanha anterior. No `chh` as três respostas são iguais.
- **`effort_applied`.** O `server.log` no nível padrão não cita o effort das requisições.
