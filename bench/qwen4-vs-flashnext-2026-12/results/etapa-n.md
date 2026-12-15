# Etapa N — Flash-Next com limite de 2400 s (pedido do usuário, 14/12)

Fila de 14/12, 18:53 a 21:26, só com o `k2k` (Flash-Next: Swift 1.5 125B MoE, GGUF IQ4_XS, esforço `xhigh`, Splash 1.7.8). Duas linhas, as duas com rc 0. O GUARD não disparou. O servidor do usuário voltou na porta 8585 às 21:26.

**Resultado: com 2400 s, o Flash-Next faz 4 de 6 páginas que rodam. Na Etapa D, com 1200 s, foi 1 de 6. O Qwen4 Q6 fez 6 de 6 com 1200 s.** O limite maior ajuda, mas não explica tudo. 3 das 5 sessões que terminaram acabaram antes de 1200 s.

## Por que esta etapa

Na Etapa D, 5 das 7 respostas quebradas do `k2` bateram no limite de 1200 s do OpenCode com o arquivo pela metade: `gear-city` r1–r3 e `rafflesia` r2 e r3. As respostas do `q6h` terminaram dentro do limite. A pergunta: as respostas do `k2` funcionam quando têm tempo?

## Configuração

- Mesmo braço, perfil, Splash, OpenCode e prompts da Etapa D. A única mudança é `specialist.py --limit-s 2400`.
- `gear-city` e `rafflesia`, 3 reps cada (`scripts/queue-n.txt`).
- As respostas estão em `results/specialist/<tarefa>/k2-t2400-r<N>/`. As respostas da Etapa D, os pares cegos e os walls do `rules.py` não mudam.
- Os tokens de saída vêm das linhas "Done" do log do Splash, na janela de cada sessão (`splash_usage.py`). Eles estão em `results/specialist/stage-n-usage.json`. Numa sessão cortada por timeout, o pedido em andamento não conta. Por isso o número é um piso.
- "Roda" quer dizer: o `page_check.py` não acha erro de console, e os 4 quadros (0, 1, 2 e 4 s) mudam e mostram a cena.

## `gear-city`

| resposta | wall | timeout | tokens de saída | erros de console | quadros | roda? |
|---|---:|---|---:|---|---|---|
| `k2` r1 (1200 s) | 1200.1 s | sim | ≥ 91212 | `TypeError` (`reading 'set'`) | parados | não |
| `k2` r2 (1200 s) | 1200.1 s | sim | ≥ 118665 | `TypeError` (`.build is not a function`) | carregamento | não |
| `k2` r3 (1200 s) | 1200.1 s | sim | ≥ 100843 | `TypeError` (`clubCenters is not iterable`) | parados | não |
| `k2` r1 (2400 s) | 1271.7 s | não | 133074 | 0 | cena inteira, em movimento | **sim** |
| `k2` r2 (2400 s) | 1028.0 s | não | 102925 | `ReferenceError` (`MATglassDark is not defined`) | presa em "Assembling the machine…" | não |
| `k2` r3 (2400 s) | 2400.0 s | sim | ≥ 216797 | — | o Chrome trava nas 5 aberturas (90 s cada, 2 tentativas) | não |
| `q6h` r1–r3 (1200 s) | 383 / 1140 / 1159 s | não | 47522 / 126665 / 159689 | 0 | em movimento | sim (3/3) |

- O r3 de 2400 s bateu no novo limite no meio de uma correção. A última mensagem do modelo diz que a lista `gears` nunca é preenchida. O log da sessão tem outros erros antes: `export named 'G'` e `TAU is not defined`.

## `rafflesia`

| resposta | wall | timeout | tokens de saída | erros de console | quadros | roda? |
|---|---:|---|---:|---|---|---|
| `k2` r1 (1200 s) | 1059.8 s | não | 76226 | 0 | em movimento | sim |
| `k2` r2 (1200 s) | 1200.1 s | sim | ≥ 106797 | 0 | parados depois de 1 s | não |
| `k2` r3 (1200 s) | 1200.0 s | sim | ≥ 110870 | `TypeError` (`Assignment to constant variable`) | parados depois de 1 s | não |
| `k2` r1 (2400 s) | 1232.6 s | não | 98760 | 0 | em movimento | **sim** |
| `k2` r2 (2400 s) | 1191.2 s | não | 80021 | 0 | em movimento | **sim** |
| `k2` r3 (2400 s) | 1143.9 s | não | 115651 | 0 | em movimento | **sim** |
| `q6h` r1–r3 (1200 s) | 637 / 208 / 474 s | não | 77891 / 18799 / 54754 | 0 | em movimento | sim (3/3) |

- Os quadros de 4 s mostram só a abertura das animações, que duram 90 s a 3 min: título e fundo escuro. O `page_check` diz que a página roda, não se a animação é boa.

## Resumo

| | `k2` com 1200 s (Etapa D) | `k2` com 2400 s (Etapa N) | `q6h` com 1200 s (Etapa D) |
|---|---:|---:|---:|
| páginas que rodam | 1/6 | **4/6** | 6/6 |
| timeouts | 5/6 | 1/6 | 0/6 |
| wall mediano | 1200.1 s | 1211.9 s | 555.4 s |
| sessões acima de 1200 s | — | 3/6 | 0/6 |

## Leitura

- **O limite de 1200 s pesa contra o Flash-Next.** Com 2400 s, 3 respostas a mais rodam. Duas delas (`gear-city` r1 e `rafflesia` r1) passaram de 1200 s e teriam sido cortadas na Etapa D.
- **O limite não explica tudo.** Das 5 sessões de 2400 s que terminaram, 3 acabaram antes de 1200 s. Com 3 reps por tarefa, parte da melhora é variação entre amostras.
- **O `gear-city` segue difícil para o Flash-Next.** Com 2400 s, 1 de 3 roda. Uma resposta tem erro de JavaScript, e a outra trava o Chrome.
- **O Qwen4 Q6 segue mais rápido nas mesmas tarefas.** Ele roda 6 de 6 dentro de 1200 s, com metade do wall mediano do Flash-Next.
- **O fim das sessões é o mesmo da Etapa D.** 5 das 6 sessões de 2400 s terminaram com o erro do OpenCode `image input is not supported`. O modelo grava o arquivo, renderiza uma prévia PNG e tenta ler o PNG. O servidor é só texto e recusa, então a sessão para antes da autoconferência. A Etapa D registra o mesmo caso (`etapa-d.md`, "Por que as duas linhas do SVGBench deram rc 1"). Desligar a modalidade de imagem no OpenCode pode mudar esse resultado nos dois braços.

## Efeito na decisão

Nenhum. Os pares cegos e o `rules.py` usam as respostas da Etapa D, e esta etapa não as troca. A Etapa N mostra que o 3D ruim do Flash-Next na Etapa D vem em parte do limite de 1200 s. O Qwen4 Q6 continua à frente no 3D: ele roda tudo com o limite menor e em menos tempo.
