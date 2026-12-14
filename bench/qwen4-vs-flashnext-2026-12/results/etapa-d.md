# Etapa D — tarefas de especialista e julgamento cego

Fila de 10/12, 10:02 a 18:41, com o `q6h` (pack `q6`) contra o `k2k` (pack `k2`). 19 linhas com rc 0 e 2 com rc 1 (as duas do SVGBench). O GUARD não disparou.

**Status: os dois vereditos estão gravados.** O usuário julgou os 40 pares em 14/12: os 36 de `results/specialist/pairs/` e os 4 do stunt-car (Etapa L). A seção "Os dois vereditos" compara os dois juízes.

## Resumo

- **3D:** o `q6h` vence ou empata em 8 de 9 pares (Claude) e leva 307 s na mediana, contra 548 s do `k2`. Os 3 `gear-city` do `k2` quebraram com erro de JavaScript, e 2 deles bateram no limite de 1200 s.
- **Animação:** o `k2` vence. O `q6h` vence ou empata em 11 de 27 pares (0.407). No SVGBench, o `k2` cumpre 56.1% dos requisitos e o `q6h` 50.3%.
- **Contexto longo:** empate na qualidade. Os três braços acertam 4/4 no ferry (262144 e 393216) e 10/10 no repo-QA. O `q6h` responde o primeiro prompt frio em metade do tempo.
- **Visão:** empate. Os dois acertam os 6 recibos e os 2 esboços. O `q6h` leva 1.65 s por item, contra 2.35 s.
- **Especialista:** a regra dá falso nas 4 categorias, porque a guarda de idioma falha no `q6h` (Etapa B). A Etapa L testa o LoRA de idioma.

## Linhas da fila

| linha | rc | wall | nota |
|---|---|---:|---|
| `gear-city`, `horse`, `rubik`, `rafflesia`, `gandalf-lion` (× `k2`, `chosen`) | 0 | 528–3619 s | 3 reps cada |
| `svgbench-k2`, `svgbench-chosen` | **1** | 5185 s, 4285 s | 21 de 25 tarefas; ver abaixo |
| `long-{k2,chosen,lq}-{262k,393k}` | 0 | 112–812 s | ferry e repo-QA |
| `vision-fixtures`, `vision-k2`, `vision-chosen` | 0 | 4–68 s | recibos a 520 px |

### Por que as duas linhas do SVGBench deram rc 1

1. **4 tarefas não rodaram.** A fila pediu o slug `stunt-car-fire-ring`, que não casa com nenhuma pergunta do SVGBench. O prompt diz "circle of fire", e o token `ring` não casa. O slug do benchmark é `stunt-car` (pergunta 6). Rodaram 21 tarefas por braço. A Etapa L roda as 4 tarefas `stunt-car` nos dois braços (`queue-l.txt`).
2. **O OpenCode sai com 1 depois de gravar o arquivo.** O modelo renderiza uma prévia PNG com o Chrome e depois lê o PNG. O OpenCode manda a imagem ao servidor, que é só texto e recusa (`image input is not supported`). A sessão acaba ali. O arquivo já está gravado (`file_ok` em todas as 72 rodadas), mas é o rascunho de antes da autoconferência. Isso aconteceu em 25 de 36 rodadas do `k2` e em 23 de 36 do `q6`, nas tarefas próprias e no SVGBench. As condições são iguais para os dois braços. Não rodei de novo.

### Limite de tempo

O `specialist.py` corta a sessão em 1200 s. Os 3 `gear-city` do `k2` e 2 `rafflesia` do `k2` bateram no limite. O arquivo existia nos 5 casos. Por isso a mediana de wall do `k2` nessas tarefas é um piso, não o valor real.

## Capturas (`page_check.py`)

Rodei o `page_check.py` nas 72 saídas (0 falhas). As 21 respostas do SVGBench usam a rubrica `tasks/rubrics/svgbench.md` (um `<svg>` e nenhum recurso externo). As 42 passam.

| tarefa | rubrica | erros de console |
|---|---|---|
| `gandalf-lion` | 6/6 passam | 0 |
| `gear-city` | 6/6 passam | 3 (`k2` r1–r3: `TypeError`; a página fica preta ou presa no carregamento) |
| `horse` | 6/6 passam | 0 |
| `rafflesia` | 6/6 passam | 1 (`k2` r3) |
| `rubik` | `canvas: true` falha nas 6 | 1 (`k2` r3) |

O item `canvas: true` do `rubik` falha nos dois braços. Os dois montam o cubo sem `<canvas>` ou não montam. O item não separa os braços.

## Julgamento cego de Claude (`results/specialist/claude-verdicts.json`)

36 pares: 5 tarefas × 3 reps e 21 do SVGBench. Três subagentes novos julgaram os pares. Cada um leu só as pastas `pairs/pair-NN` e o prompt ou os requisitos da tarefa. Os pares 01–15 foram julgados pelo prompt, pelos quadros de 0, 1, 2 e 4 s e pelo `check.json`. Nos pares do SVGBench, o juiz marcou cada requisito nos dois lados, de forma estrita, e decidiu pela contagem e, no empate, pela imagem. O detalhe está em `claude-verdicts-detail.json`. O commit `95c3eef7` gravou os vereditos antes da leitura da chave.

**Nota sobre o cego:** a sessão supervisora viu um resumo do `page_check` por braço antes de montar os pares. Por isso ela sabia que os `gear-city` com erro eram do `k2`. Ela não julgou nenhum par. Os juízes não viram esse resumo.

### Resultado depois da chave

| categoria | tarefa | `q6h` vence | `k2` vence | empate |
|---|---|---:|---:|---:|
| 3D | `gear-city` | 3 | 0 | 0 |
| 3D | `horse` | 2 | 1 | 0 |
| 3D | `rubik` | 2 | 0 | 1 |
| animação | `gandalf-lion` | 1 | 2 | 0 |
| animação | `rafflesia` | 2 | 1 | 0 |
| animação | SVGBench (21) | 7 | 13 | 1 |

- Falhas de execução decidiram 7 dos 15 pares das tarefas próprias. Num lado, a página fica preta, presa no carregamento ou sem o objeto principal. Do lado do `k2`, isso aconteceu em 5 pares: 3 `gear-city`, 1 `rafflesia` e 1 `rubik`. Do lado do `q6h`, em 2 pares: 1 `rubik` e 1 `rafflesia`, este sem erro de console.
- **SVGBench, requisitos cumpridos:** `k2` 106/189 (0.561), `q6h` 95/189 (0.503). Nenhum lado desenhou a canga com correntes da vaca. Nenhum lado acertou a barraca de frutas com 4 frutas, a placa "Fresh Fruit" e as pedras do calçamento.
- Este SVGBench não compara com o `scores.json` da harness-matrix. Lá, outro juiz deu as notas, com o arquivo final da sessão. Aqui, a sessão parou na autoconferência (acima).

## Os dois vereditos

O usuário julgou os 40 pares numa página de julgamento com os mesmos rótulos A/B. Os vereditos estão em `results/specialist/pairs/verdicts-user.json` (36 pares) e em `results/specialist/pairs-stunt/verdicts-user.json` (4 pares de stunt-car, Etapa L). O valor `empate` conta como empate no `rules.py`.

### Contagem depois da chave

| grupo | pares | usuário: `q6h` / `k2` / empate | Claude: `q6h` / `k2` / empate | `q6h` vence ou empata (usuário / Claude) |
|---|---:|---|---|---|
| 3D (`gear-city`, `horse`, `rubik`) | 9 | 6 / 1 / 2 | 7 / 1 / 1 | 0.889 / 0.889 |
| animação (`gandalf-lion`, `rafflesia`, SVGBench) | 27 | 14 / 11 / 2 | 10 / 16 / 1 | 0.593 / 0.407 |
| stunt-car (Etapa L, fora do `rules.py`) | 4 | 0 / 2 / 2 | 1 / 3 / 0 | 0.5 / 0.25 |
| total | 40 | 20 / 14 / 6 | 18 / 20 / 2 | 0.65 / 0.5 |

Por tarefa, o usuário deu ao `q6h` os 3 `gear-city` e os 3 `rafflesia`. Ele deu ao `k2` 2 de 3 `gandalf-lion` e as 4 `fruit-stall` do SVGBench.

### Onde os juízes divergem

Os dois juízes concordam em 24 dos 40 pares (22 de 36 e 2 de 4). Nos 16 pares restantes:

| par | tarefa | usuário | Claude |
|---|---|---|---|
| pair-01 | `gandalf-lion` | `k2` | `q6h` |
| pair-03 | `gandalf-lion` | `q6h` | `k2` |
| pair-07 | `horse` | empate | `q6h` |
| pair-10 | `rafflesia` | `q6h` | `k2` |
| pair-18 | SVGBench `cow-plowing-v2` | `q6h` | empate |
| pair-19 | SVGBench `cow-plowing-v3` | `q6h` | `k2` |
| pair-20 | SVGBench `dolphin` | empate | `q6h` |
| pair-21 | SVGBench `dolphin-animated` | `q6h` | `k2` |
| pair-23 | SVGBench `dolphin-hoop-fish-animated` | `q6h` | `k2` |
| pair-26 | SVGBench `dolphin-hula-hoop-fish-animated` | `k2` | `q6h` |
| pair-27 | SVGBench `dolphin-hula-hoop-fish-v1` | `q6h` | `k2` |
| pair-32 | SVGBench `fruit-stall-v2` | `k2` | `q6h` |
| pair-34 | SVGBench `rubber-ducky` | empate | `k2` |
| pair-35 | SVGBench `rubber-ducky-animated` | `q6h` | `k2` |
| stunt pair-01 | SVGBench `stunt-car` | empate | `k2` |
| stunt pair-03 | SVGBench `stunt-car-v2` | empate | `q6h` |

A maior parte da divergência fica no SVGBench. O juiz de Claude contou requisitos de forma estrita. O usuário julgou a imagem inteira. Em 8 dos 16 pares divergentes, o usuário deu ao `q6h` um par que Claude deu ao `k2` ou ao empate.

### Observações do usuário

- pair-04: A mostra só uma tela preta.
- pair-05: B dá o erro "Scene error: Uncaught TypeError: (intermediate value).add(...).build is not a function".
- pair-06: A não carregou.
- pair-10: os dois são muito bons, mas A não tem som.
- pair-11: B não funcionou. pair-12, pair-13 e pair-15: A não funcionou.

Essas falhas casam com os quadros do rig: quadros pretos ou quase parados nos mesmos lados. Então elas vêm das respostas, não da página de julgamento.

### Efeito na decisão (`rules.py`, `results/rules.json`)

| categoria | usuário | Claude | `category_win` | especialista |
|---|---:|---:|---|---|
| 3D | 0.889 | 0.889 | passa | falso (guarda de idioma) |
| animação | 0.593 | 0.407 | falha (Claude abaixo de 0.5) | falso |
| contexto longo | auto | auto | passa | falso (guarda de idioma) |
| visão | auto | auto | passa | falso (guarda de idioma) |

- Nenhuma regra mudou. Com os dois juízes presentes, o `category_win` exige que os dois passem. Em animação, o usuário passa e Claude não, então a categoria falha.
- Só com o veredito do usuário, o `q6h` passaria em animação. A decisão de especialista continua falsa nas 4 categorias por causa da guarda de idioma (Etapa B). Com o LoRA, a guarda ficou no limite (Etapa M).
- O wall mediano de animação no `rules.json` é 197.0 s / 259.3 s. Ele inclui as 4 tarefas de stunt-car da Etapa L. A tabela da seção "Regras" acima tem os valores da Etapa D.

## Contexto longo (`ferry_probe.py`, `repo_qa.py`)

| braço | ferry 262144 (prompt ~126K) | ferry 393216 (prompt ~253K) | repo-QA 393216 (prompt ~291K) | prefill frio do repo-QA |
|---|---|---|---|---:|
| `k2` | 4/4, 161.7 s frio | 4/4, 333.4 s | 10/10 | 360.8 s |
| `q6h` | 4/4, 80.6 s | 4/4, 168.9 s | 10/10 | 184.9 s |
| `lqh` | 4/4, 80.1 s | 4/4, 167.7 s | 10/10 | 182.6 s |

- As perguntas seguintes reusam o cache (≥ 122880 tokens em cache) e levam 1 a 9 s.
- O `k2` passou da janela nativa de 262144 com o YaRN do Splash, e acertou tudo.
- O `k2` pensa mais: a mediana de tokens de saída é 224 a 283 no `k2`, contra 104 a 134 no `q6h` e no `lqh`.

## Visão (`vision_probe.py`, Splash com `--mmproj`)

| braço | recibos com total certo | item recall | esboços (rótulos) | wall mediano por item |
|---|---|---|---|---:|
| `k2` | 6/6 | 1.0 | 1.0 | 2.35 s |
| `q6h` | 6/6 | 1.0 | 1.0 | 1.65 s |

As imagens de 520 px corrigem o corte da Etapa A. Os dois braços leem os recibos inteiros.

## Regras (`rules.py`, escolhido `q6h`, chave lida)

| categoria | ganha na categoria | vence ou empata | wall mediano `q6h` / `k2` | especialista |
|---|---|---:|---|---|
| 3D | passa | 0.889 (Claude) | 307 s / 548 s | falso (guarda de idioma) |
| animação | falha | 0.407 (Claude) | 208 s / 270 s | falso |
| contexto longo | passa | 1.0 (auto, empates) | 174.5 s / 347.4 s | falso (guarda de idioma) |
| visão | passa | 1.0 (auto, empates) | 1.65 s / 2.35 s | falso (guarda de idioma; 0.7 s < troca de 43.6 s) |

- O `auto_outcomes.py` (novo) grava `specialist/auto-outcomes.json` para contexto longo e visão, que não têm pares cegos. Cada pergunta é empate quando os dois braços acertam.
- **Correção no `rules.py`:** as pastas do `specialist.py` e a chave dos pares usam o nome do pack (`k2`, `q6`), e as regras comparavam com o nome do braço (`k2k`, `q6h`). As regras davam `null` sem dados. Agora elas comparam os dois nomes pelo `PACK_OF` (teste `test_specialist_rules_accept_pack_names`).
- Sem a guarda de idioma, o `q6h` seria especialista em 3D e em contexto longo: o tempo ganho (241 s e 173 s) passa o custo da troca (43.6 s).

## Arquivos

- `results/specialist/<tarefa>/<pack>-r<N>/`: a resposta (`index.html` ou `out.svg`), `record.json` e `check.json`. Os quadros PNG ficam no disco do rig e fora do git (`results/specialist/.gitignore`), porque o `page_check.py` os gera de novo.
- `results/specialist/pairs/`: `index.json`, `verdicts-user.json` (veredito do usuário) e, por par, `A/` e `B/` com o `check.json` e os quadros, mais `sheet.png` (A em cima, B embaixo).
- `logs/pairs-key.json` e `logs/pairs-key-stunt.json`: as chaves. Elas ficam no disco do rig, fora do git (`logs/` é ignorado).
