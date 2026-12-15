# Etapa O — tarefas 3D com a visão ligada (pedido do usuário, 15/12)

Fila de 15/12, 05:46 a 12:27. Os dois braços rodaram com o projetor de visão:

- `k2k`: Flash-Next (Swift 1.5 125B MoE, GGUF IQ4_XS, esforço `xhigh`).
- `q6h`: Qwen4-35B-A3B (Unsloth UD-Q6_K_XL, esforço `high`, sampling do fabricante, draft DFlash2).

Todas as linhas terminaram com rc 0, e o GUARD não disparou. O servidor do usuário voltou na porta 8585 às 12:27. Ele usa o Splash 1.7.8, a mesma seleção (`f5a6a098`) e `--language-only`, e o `/v1/models` diz `"vision": false`.

**Resultado: com a visão ligada, o erro de imagem some (0 de 18 sessões). O Flash-Next faz 8 de 9 páginas que rodam, contra 5 de 9 na Etapa D. O Qwen4 Q6 faz 9 de 9, contra 8 de 9 na Etapa D. As sessões ficam mais longas: o Flash-Next bate no limite de 2400 s em 4 de 9, o Qwen4 Q6 em 1 de 9.**

## Por que esta etapa

Na Etapa D, o servidor era só texto. O modelo gravava a página, renderizava uma prévia PNG e tentava ler o PNG. O servidor recusava a imagem (`image input is not supported`), e o OpenCode encerrava a sessão antes da autoconferência. A pergunta: com a visão ligada, o resultado do 3D muda?

## Configuração

- Mesmo perfil (`agente`), esforço, sampling, OpenCode 2.4.5 e prompts da Etapa D. Splash 1.7.8 nos dois braços.
- O servidor sobe sem `--language-only` e com `--offline`, `--model-dir` e `--mmproj`. O wrapper `scripts/splash-vision.sh` troca esses argumentos. O `run-arm.sh` liga o wrapper com `ARM_VISION=1`. A configuração diária não muda.
- Projetores: `mmproj-Swift-1.5-Qwen3.8-Flash-Next-BF16.gguf` (0.91 GB) e `mmproj-F16.gguf` do Qwen4 (0.90 GB), dos snapshots já baixados.
- Limite de 2400 s por sessão nos dois braços (`--limit-s 2400`). Na Etapa D era 1200 s.
- `gear-city`, `horse` e `rubik`, 3 reps por braço (`scripts/queue-o.txt`). As respostas estão em `results/specialist/<tarefa>/<k2|q6>-vis-r<N>/`.
- Antes do 3D, um teste de fumaça (`tasks/smoke-image.md`). Cada modelo desenha um círculo vermelho, renderiza o PNG e lê o PNG. Os dois leram e responderam "The image shows a red circle on a white background." (Flash-Next em 34.7 s, Qwen4 Q6 em 26.9 s). O portão (`smoke-gate`) passou.
- "Roda" quer dizer: o `page_check.py` não acha erro de console que quebre a página, e os quadros (0, 1, 2 e 4 s) mostram a cena.

## Por sessão

| tarefa | resposta | wall | timeout | leituras de PNG | erro de imagem | erros de console | roda? |
|---|---|---:|---|---:|---|---|---|
| `gear-city` | `k2` r1 | 2063.6 s | não | 16 | 0 | 0 | sim (cidade pequena, com neblina) |
| `gear-city` | `k2` r2 | 2400.1 s | sim | 0 | 0 | `SyntaxError` (`Unexpected token '<'`), `ReferenceError` (`THREE is not defined`) | **não** (tela preta) |
| `gear-city` | `k2` r3 | 2400.1 s | sim | 11 | 0 | 0 | sim |
| `gear-city` | `q6` r1 | 574.6 s | não | 0 | 0 | 0 | sim |
| `gear-city` | `q6` r2 | 438.6 s | não | 0 | 0 | 0 | sim |
| `gear-city` | `q6` r3 | 1170.5 s | não | 18 | 0 | 0 | sim |
| `horse` | `k2` r1 | 2400.4 s | sim | 1 | 0 | 0 | sim |
| `horse` | `k2` r2 | 2400.1 s | sim | 2 | 0 | 0 | sim |
| `horse` | `k2` r3 | 1895.1 s | não | 21 | 0 | 0 | sim |
| `horse` | `q6` r1 | 144.8 s | não | 0 | 0 | 0 | sim |
| `horse` | `q6` r2 | 2400.1 s | sim | 1 | 0 | 0 | sim |
| `horse` | `q6` r3 | 116.1 s | não | 0 | 0 | 0 | sim |
| `rubik` | `k2` r1 | 548.9 s | não | 8 | 0 | 0 | sim |
| `rubik` | `k2` r2 | 502.2 s | não | 3 | 0 | 0 | sim |
| `rubik` | `k2` r3 | 1567.3 s | não | 4 | 0 | 0 | sim |
| `rubik` | `q6` r1 | 224.7 s | não | 0 | 0 | 0 | sim |
| `rubik` | `q6` r2 | 378.2 s | não | 0 | 0 | 0 | sim |
| `rubik` | `q6` r3 | 496.2 s | não | 10 | 0 | 0 | sim |

- "Leituras de PNG" conta as chamadas `Read <arquivo>.png` no log da sessão. O Flash-Next leu PNG em 8 de 9 sessões. O Qwen4 Q6 leu em 3 de 9. Nas outras 6, ele terminou sem prévia.
- Numa sessão cortada por timeout, o arquivo é o último que o modelo gravou. As 5 sessões com timeout ainda têm página que roda, menos a `gear-city` `k2` r2.
- O item `canvas: true` da rubrica do `rubik` falha nas 6 respostas, como na Etapa D. Os dois braços montam o cubo com CSS 3D, sem `<canvas>`.

## Comparação com a Etapa D

| | `k2` Etapa D (1200 s, sem visão) | `k2` Etapa O (2400 s, com visão) | `q6` Etapa D (1200 s, sem visão) | `q6` Etapa O (2400 s, com visão) |
|---|---:|---:|---:|---:|
| páginas que rodam | 5/9 | **8/9** | 8/9 | **9/9** |
| sessões com erro de imagem | 6/9 | 0/9 | 5/9 | 0/9 |
| timeouts | 3/9 | 4/9 | 0/9 | 1/9 |
| wall mediano | 548.4 s | 2063.6 s | 307.4 s | 438.6 s |
| sessões acima de 1200 s | — | 7/9 | — | 1/9 |

- Na Etapa D, o erro de imagem encerrava as sessões de `horse` e `rubik` cedo, entre 184 e 806 s. Sem o erro, o modelo segue conferindo e corrigindo. Por isso o wall sobe nos dois braços.
- O `gear-city` do Flash-Next foi 0 de 3 na Etapa D, 1 de 3 na Etapa N (2400 s, sem visão) e 2 de 3 aqui.
- Esta etapa muda duas coisas ao mesmo tempo: a visão e o limite de 2400 s. A Etapa N isola o limite só no `gear-city` e no `rafflesia` do Flash-Next. Para o `horse` e o `rubik`, não separo os dois efeitos.

## Memória e velocidade

Os números vêm do amostrador de memória (`*-mem.jsonl`) e das linhas "Done" do log do Splash. Cada linha da fila tem 3 reps.

| braço | wired depois do boot, D → O | wired máximo, D → O | memória livre mínima em O | maior entrada em O | tok/s mediano, D → O |
|---|---|---|---:|---:|---|
| Flash-Next | 76.1 → 77.0 GB | 79.9–87.6 → 88.5–98.4 GB | 0.06 GB | 186205 tokens | 101–130 → 99–117 |
| Qwen4 Q6 | 36.4 → 37.4 GB | 38.9–43.6 → 40.6–45.5 GB | 50.6 GB | 146146 tokens | 138–183 → 133–141 |

- O projetor custa cerca de 0.9 GB de memória wired nos dois braços. É o tamanho do arquivo.
- Os picos sobem porque as sessões ficam mais longas e o contexto cresce. O maior pedido do Flash-Next tem 186K tokens de entrada, contra 127K na Etapa D.
- No Flash-Next, a memória livre chegou a 0.06 GB, mas a swap ficou parada em 0.79 GB. O RSS do processo do servidor não mostra isso, porque o GGUF fica mapeado e conta como wired: o RSS máximo foi 11.5 GB.
- O tok/s mediano conta pedidos com pelo menos 1000 tokens de saída. Ele cai um pouco nos dois braços. Os contextos são maiores, então a comparação não isola a visão.
- Os números por linha e por sessão estão em `results/specialist/stage-o-usage.json`.

## Pares cegos

- 9 pares em `results/specialist/pairs-o/` (3 `gear-city`, 3 `horse`, 3 `rubik`). Cada par junta a resposta do Flash-Next e a do Qwen4 Q6 da mesma tarefa e rep.
- Cada par tem `A/` e `B/`, com o `check.json` limpo e os 4 quadros, mais `sheet.png` (A em cima, B embaixo). Os PNG ficam fora do git, como na Etapa D. O `page_check.py` e a folha os geram de novo.
- A chave está em `logs/pairs-key-o.json`, fora do git. Semente 1215. Não li o conteúdo da chave para julgar.
- O par do teste de fumaça (`smoke-image`) saiu da pasta e da chave.

## Efeito na decisão

Nenhum. O `rules.json` não muda, como o pedido define. A Etapa O mostra três coisas:

- **Parte do 3D ruim do Flash-Next na Etapa D vem do servidor só texto e do limite de 1200 s.** Com visão e 2400 s, ele roda 8 de 9.
- **O Qwen4 Q6 segue mais rápido.** Ele roda 9 de 9 com wall mediano de 439 s. O Flash-Next precisa de 2064 s na mediana e bate no limite em 4 de 9.
- **Ligar a visão não custa memória relevante (0.9 GB),** mas deixa as sessões mais longas. Se o usuário quiser a visão no uso diário, o limite de tempo do OpenCode precisa subir junto.

## Arquivos

- `scripts/splash-vision.sh`, `scripts/run-arm.sh` (`ARM_VISION`), `scripts/queue-o.txt`, `scripts/vision_smoke.py`, `tasks/smoke-image.md`, `tests/test_stage_o.py` (commit aeafc0e3).
- `results/specialist/<tarefa>/<k2|q6>-vis-r<N>/`: `index.html`, `record.json`, `check.json`.
- `results/specialist/smoke-image/<k2|q6>-vis-r1/`: a resposta do teste de fumaça.
- `results/specialist/stage-o-usage.json`: walls, leituras de PNG, erros de imagem, memória e tok/s.
- `results/specialist/pairs-o/`: pares cegos (`index.json` e `A/`, `B/` por par).
