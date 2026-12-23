# Etapa 2: velocidade do `ncx` (fase `b`)

Data: 2026-12-22, das 22:38 às 23:44. Braço `ncx`: NemoChonk-Nano oQ4e-mtp (revisão `a4c320e9`), oMLX 0.8.8, effort `xhigh`, Lightning MTP ligada, uma requisição por vez. Controle `t8k`: medidas de outro dia, não repetidas.

## Resultado

A regra "Velocidade" falha. O `T_turno` do `ncx` é 28% maior que o do `t8k` a 128K e 42% maior a 256K. A regra "Memória" passa.

| contexto | `T_turno` `ncx` | `T_turno` `t8k` | razão | cold TTFT `ncx` | cold TTFT `t8k` | prefill frio | decode frio | decode quente `ncx` | decode `t8k` | wired no pico |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 32768 | 6,60 s | sem medida | | 28,2 s | sem medida | 965 tok/s | 94,3 tok/s | 96,1 tok/s | sem medida | 63,98 GB |
| 131072 | 7,41 s | 5,8 s | 1,278 | 136,0 s | 158,1 s | 923 tok/s | 88,8 tok/s | 88,0 tok/s | 119,3 tok/s | 65,85 GB |
| 262144 | 8,35 s | 5,9 s | 1,416 | 294,4 s | 332,2 s | 872 tok/s | 79,3 tok/s | 80,6 tok/s | 126,3 tok/s | 71,40 GB |

- O `ncx` perde no decode: 88,0 contra 119,3 tok/s a 128K e 80,6 contra 126,3 tok/s a 256K.
- O `ncx` ganha no cold TTFT: 14% menor a 128K e 11% menor a 256K.
- O TTFT do `tool_turn` com cache é 1,27 s a 32K, 1,59 s a 128K e 2,00 s a 256K.
- O decode do `ncx` cai 16% de 32K para 256K.
- O `ncx` usa 9,8 GB a menos de wired que o `t8k` (71,4 contra 81,2 GB). O swap não muda. O servidor não recusa nenhuma requisição.

Os gates do `summarize_driver.py` passam nas três faixas: zero HTTP 4xx/5xx, agulhas certas e hit ≥ 0,90 em `append` e `tool_turn`. Cada faixa tem 9 registros.

## Cache

| cenário | 32768 | 131072 | 262144 |
|---|---:|---:|---:|
| `identical` | 27.238 de 27.239 | 125.542 de 125.543 | 256.606 de 256.607 |
| `append` | 26.624 de 28.265 | 124.928 de 126.569 | 256.000 de 257.633 |
| `tool_turn` | 27.238 de 28.281 | 125.542 de 126.585 | 256.606 de 257.649 |
| `middle_mutation` | 12.288 de 27.262 | 61.440 de 125.566 | 126.976 de 256.639 |

Tamanho da pasta do cache SSD por boot (`du -sk`): 0,78 GB no smoke, 2,09 GB a 32K, 7,98 GB a 128K e 15,54 GB a 256K.

## Evento: resposta só de thinking

O cenário `middle_mutation` termina com `finish_reason: length` a 32K e a 128K. O modelo gasta os 4096 tokens em thinking (16.875 e 14.962 caracteres) e não responde. A 256K o mesmo cenário responde certo com 912 tokens. Este cenário não entra nos gates. A regra "Tool calls" da fase `c` conta turnos só de thinking, então este evento é um aviso para essa regra.

## Não conferido

- A velocidade do `t8k` é de outro dia. As razões de 1,278 e 1,416 ficam acima da margem de 5% do plano.
- O sampling forçado do servidor e o effort `max` seguem sem conferência direta ([etapa1-smoke.md](etapa1-smoke.md)). Os registros gravam `top_p 0.95` e `top_k 20` da requisição, não o sampling que o servidor aplica.
- O jundot/omlx#6834 (decode +9% com `min_p`) não está na 0.8.8. Um ganho de 9% não fecha a diferença: 88,0 tok/s viram 95,9 contra 119,3.

## Consequência

Pelo plano, um braço que falha só em "Velocidade" é candidato a segundo modelo, não a driver. A fila segue para a fase `c`.
