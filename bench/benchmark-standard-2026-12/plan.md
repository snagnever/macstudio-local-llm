> Current status: see [campaign.yaml](campaign.yaml).

# Benchmarks padrão do repositório — runbook (2026-12-26)

**Pergunta:** quais destes benchmarks viram padrão do repositório: tool-eval-bench e LiveCodeBench difícil (`lcb-hard`)? O DeepSWE v1.1 roda no rig, e em quanto tempo por tarefa?

**Origem:** pedido do usuário de 26/12. A campanha substitui a ideia `lcb-hard-100` do backlog.

**Mudança de 26/12, com o sim do usuário, antes de qualquer run.** O SWE-sweep saiu, e o piloto da ideia `deepswe-pilot` entrou no lugar. Os motivos estão em [SWE-sweep, fora](#swe-sweep-fora). As regras de decisão não mudaram.

**Mudanças de 27/12, antes de qualquer run.** O usuário pediu o preparo com o Splash 1.9.2, a versão dos slots desde 27/12. O preparo mudou mais quatro pontos:

- **Sementes diferentes.** O tool-eval-bench manda a semente ao servidor. Com `--seed 42` nas duas rodadas, a segunda pode ser uma cópia da primeira, e a regra "Repetição" passaria sem medir nada. A rodada 1 usa 42 e a rodada 2 usa 43.
- **Sem piloto do `lcb-hard`.** As 15 respostas do driver já gravadas dão a estimativa de tempo ([Previsão](#previsão-do-lcb-hard)).
- **Ordem do `lcb-hard`.** A rodada 1 do driver vem primeiro. Se ela ficar fora dos limites, o usuário decide se as outras duas valem o tempo.
- **DeepSWE.** O proxy do Pier só abre as portas 80 e 443. O `scripts/deepswe.py` abre também a porta do Splash, e o `scripts/mini-swe-agent.yaml` informa o contexto de 256K, que o agente exige. O caminho até o modelo passou em 27/12 com uma tarefa mínima e um servidor falso, no Docker do MacBook. As 3 tarefas reais não rodaram.

## Por que trocar

A bateria de 264 questões não separa mais os modelos bons ([notas corrigidas de 23/12](../battery-regrade-2026-12/results/regrade-summary.md)):

| suíte | Flash-Next Swift 1.5 (`t8k`, driver) | Qwen4-35B-A3B Q8 (`q8h`) | problema |
|---|---:|---:|---|
| HumanEval | 162 de 164 | 160 de 164 | saturada |
| LiveCodeBench, 50 mistas | 50 de 50 | 43 de 50 | o driver está no teto |
| Tool calls, 20 sessões | 20 de 20 | — | saturada |

Um modelo melhor que o driver não aparece nessas suítes.

## Candidatos

| | tool-eval-bench | `lcb-hard` | DeepSWE v1.1, só o piloto |
|---|---|---|---|
| Mede | tool calls, segurança, recuperação de erro | código difícil, resposta única | trabalho de agente de código em repositórios |
| Tamanho | 69 cenários padrão + 43 Hard Mode | 100 de 350 problemas difíceis da release v6 | 113 tarefas; o piloto usa 3 |
| Versão | v3.3.0, commit `6092b2e`, rubrica 24 | dataset `0fe84c3`, já fixado no `bench2.py` | v1.1, commit `0b9fabb`; Pier 0.3.1, mini-swe-agent 3.1.0 |
| Correção | regras fixas, sem juiz | testes | testes, sem juiz |
| Licença | MIT | dataset `cc`, sem versão, segundo o card; o repositório guarda só os ids | Apache-2.0 no repositório; os projetos das tarefas têm licenças permissivas (`PROVENANCE.md`) |
| Fonte | [repositório](https://github.com/SeraphimSerapis/tool-eval-bench), [método](https://github.com/SeraphimSerapis/tool-eval-bench/blob/main/docs/methodology.md) | [dataset](https://huggingface.co/datasets/livecodebench/code_generation_lite) | [repositório](https://github.com/datacurve-ai/deep-swe), [notas da v1.1](https://deepswe.datacurve.ai/blog/deepswe-v1-1) |

### Limites conhecidos

- **tool-eval-bench.** O Splash está na lista de servidores aceitos. O oMLX e o Sushi não estão, e usam o caminho genérico da OpenAI. Não há cenário em português. Notas só se comparam com a mesma rubrica.
- **`lcb-hard`.** Os problemas terminam em abril de 2025, então a nota serve para comparar braços, não como nível absoluto. O dataset tem testes inválidos. Os 12 problemas difíceis da amostra atual tiveram 63% de acerto em 18 runs, antes da correção do avaliador.
- **DeepSWE, custo.** Cada tarefa tem limite de 3 h e pede 8 GB de RAM. A estimativa para 30 a 40 tarefas é de 20 a 30 h por braço, sem piloto. Ela já passa do limite da regra "Custo", então o destino provável é "sob demanda".
- **DeepSWE, instalação.** As imagens são só `amd64` (conferido em uma tarefa, 0,84 GB comprimida). O Docker do Mac as emula, então os tempos ficam maiores que numa máquina `amd64`. A etapa 3a mostra se elas funcionam.
- **DeepSWE, separação.** O card do Qwen4 dá 61,8 para o Qwen4, 58,7 para o Flash-Next base e 42,2 para o Qwen3.8-27B. Não há nota do Swift 1.5.

### SWE-sweep, fora

- **Licença.** O arquivo `LICENSE` diz que código e dados servem só para a revisão do artigo e que a licença pública vem depois.
- **Custo.** Cada tarefa declara 12 h de limite para o agente, 16 vCPUs e 64 GiB. O Docker do rig tem 25,4 GiB (lido em 26/12).
- **Sensibilidade.** A melhor nota publicada é 12,9%. Os 13 repositórios pequenos somam 145 bugs. Com 5% de acerto, são cerca de 7 bugs por braço. Esse número não separa dois modelos locais.
- **Fonte.** [Repositório](https://github.com/facebookresearch/swe-sweep), [site](https://swesweep.com/) e [artigo](https://arxiv.org/abs/2611.35250).

## Braços

| braço | pesos | Splash | effort |
|---|---|---|---|
| Driver, slot 1/c (`flashnext`; nas campanhas anteriores, `t8k`) | Flash-Next Swift 1.5 `IQ4_XS`, tabela n-gram `Q8_0` | 1.9.2 | `xhigh` |
| Qwen4 base Q8, slot 0/o (`qwen4`; antes, `q8h`) | `unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL`, `3260a77` | 1.9.2 | `high` |

O `q8h` é o contraste: ele já fica 7 questões abaixo do driver no LiveCodeBench misto. O sampling é o do fabricante. Um modelo por vez, uma requisição por vez.

## Etapas

| etapa | conteúdo | fila | tempo |
|---|---|---|---:|
| 0 | versões, licenças, amostra fixa, scripts, testes | — | feito em 27/12 |
| 1a | tool-eval-bench `--short` (15 cenários) nos dois braços | `queue-1-pilot.txt` | feito em 27/12: 54 s e 34 s |
| 1b | `--hardmode` (112 cenários), rodada 1 dos dois braços | `queue-2-first-round.txt` | feito em 27/12: 14 min e 8 min |
| 2a | `lcb-hard`: 100 problemas, rodada 1 do driver | `queue-2-first-round.txt` | feito em 28/12: 7,5 h |
| 1c | `--hardmode`, rodada 2 dos dois braços | `queue-3-tool-eval.txt` | feito em 28/12: 14 min e 8 min |
| 2b | `lcb-hard`: 100 problemas no Qwen4 e a rodada 2 do driver | `queue-4-lcb.txt` | feito em 29/12: 7,6 h e 7,9 h |
| 3a | DeepSWE: as soluções de referência de 3 tarefas, sem modelo | `queue-5-deepswe.txt` | feito em 29/12: 5 min |
| 3b | DeepSWE: o driver nas mesmas 3 tarefas, limite de 3 h cada | `queue-6-deepswe-model.txt` | feito em 29/12: 1,9 h |

- **Depois da 2a:** rodar `decide.py --first-round results/flashnext-lcb-hard-r1.jsonl`. Se o resultado ficar fora dos limites de teto, piso ou custo, não rodar a 2b e perguntar ao usuário. Nesse caso, o `lcb-hard` já não pode virar padrão.
- **A 3b só começa se as 3 imagens e os testes delas rodarem no rig.** O sorteio com `--n-tasks 3 --sample-seed 42` deu `expr-try-catch-errors`, `geo-shapeindex-serialization` e `arktype-json-schema-refs-dependencies`.
- **O piloto não dá veredito.** Com 3 tarefas e um braço, ele mede só o funcionamento e o tempo. As regras abaixo valem para o tool-eval-bench e o `lcb-hard`.
- **Amostra do `lcb-hard`:** 100 problemas sorteados uma vez com a semente do `bench2.py`. A lista de ids fica num arquivo do repositório. Todo modelo futuro usa a mesma lista.
- **Erros do avaliador:** ler à mão todo item que os dois braços erram, contra o enunciado, antes de olhar a nota final. `decide.py --to-read` dá a lista, e `results/invalid-items.json` guarda a leitura. Sem ela, o `decide.py` não decide. Um teste inválido sai da lista para todos os braços.
- **Registro:** cada linha tem `wall_start`, `wall_end`, `prompt_tokens`, `completion_tokens`, effort e versão do benchmark.

### Resultado da 1a e previsão da 1b

A fila 1 rodou em 27/12, sem erro e sem linha repetida. Os tempos são a soma dos cenários, sem a carga do modelo.

| | Flash-Next Swift 1.5, effort `xhigh` | Qwen4-35B-A3B base Q8, effort `high` |
|---|---:|---:|
| Pontos em 15 cenários | 28 de 30 | 29 de 30 |
| Tempo dos 15 cenários | 54 s | 34 s |
| Tempo médio por cenário | 3,6 s | 2,2 s |
| Previsão para 112 cenários | 0,11 h (7 min) | 0,07 h (4 min) |
| Pico de wired | 76,6 GB | 44,9 GB |

As duas previsões ficam abaixo de 8 h, então a fila 2 pode rodar. A previsão supõe que os 43 cenários do Hard Mode levam o mesmo tempo que os 15 do piloto. Eles podem levar mais.

### Resultado da rodada 1 (fila 2)

A fila 2 rodou de 27/12 às 22:02 a 28/12 às 06:24. As três linhas saíram com código 0. Nenhuma linha foi repetida, e nenhum registro tem erro. **Uma rodada não dá o veredito da campanha.**

**tool-eval-bench, 112 cenários, semente 42:**

| | Flash-Next Swift 1.5, effort `xhigh` | Qwen4-35B-A3B base Q8, effort `high` |
|---|---:|---:|
| Pontos | 200 de 224 (89,3%) | 203 de 224 (90,6%) |
| Certos, parciais, errados | 94, 12, 6 | 95, 13, 4 |
| Tempo dos cenários | 0,23 h (14 min) | 0,13 h (8 min) |
| Tokens gerados | 85.418 | 61.864 |
| Pico de wired | 103,1 GB | 59,7 GB |

- **Diferença entre os braços:** dentro do ruído. O Flash-Next Swift 1.5 fica 1,3 ponto percentual abaixo, com intervalo de 95% de -6,7 a +4,0. Ele acerta sozinho 8 cenários, e o Qwen4 acerta sozinho 9 (McNemar, p = 1,0).
- **Riscos para as regras:** nesta rodada, a "Separação" não passa, e o Qwen4 fica acima do teto de 90%. A regra usa a média das duas rodadas.
- **Previsão da 1a:** ficou curta pela metade. Os cenários do Hard Mode levam mais tempo.

**`lcb-hard`, 100 problemas, Flash-Next Swift 1.5, effort `xhigh`:**

| | resultado | limite da regra |
|---|---:|---:|
| Acertos | 80 de 100 (intervalo de 95%: 71% a 87%) | de 10% a 90% |
| Tempo dos problemas | 7,45 h | até 8 h |

- **`decide.py --first-round`:** "inside the limits", código 0.
- **Custo perto do limite.** Um sorteio repetido dos tempos dá de 6,0 h a 9,2 h, e 25% dos sorteios passam de 8 h. A regra usa a rodada mais lenta, então a rodada 2 pode reprovar o `lcb-hard` em "Custo".
- **Respostas cortadas:** 2 dos 20 erros chegaram ao limite de 131.072 tokens (`arc193_d` e `arc195_d`).
- **Memória perto do limite.** O pico de wired foi 115,4 GB, e o limite de parada é 118 GB. O swap não cresceu.
- **Avaliador:** os 20 erros ainda não foram lidos. A leitura espera as respostas do Qwen4, porque a regra pede os itens que os dois braços erram.

### Resultado das duas rodadas (filas 1 a 4)

> **Atualização de 29/12:** o avaliador foi corrigido, e o `lcb-hard` virou padrão numa segunda decisão. Ver
> [Segunda decisão](#segunda-decisão-com-o-avaliador-corrigido). As tabelas desta seção são da primeira decisão.

As quatro filas saíram com código 0, sem linha repetida e sem erro nos registros. O swap não cresceu, e o maior pico de wired foi 115,4 GB. O veredito vem de [`results/decision.md`](results/decision.md), com as regras fixadas antes do run.

| benchmark | destino | regra que falha |
|---|---|---|
| tool-eval-bench | **regressão** | "Teto e piso" e "Separação" |
| `lcb-hard` | **não entra** | "Avaliador": 9 itens inválidos, limite de 5 |

| | Flash-Next Swift 1.5, effort `xhigh` | Qwen4-35B-A3B base Q8, effort `high` | diferença |
|---|---:|---:|---|
| tool-eval-bench, rodadas 1 e 2 | 200 e 203 de 224 pontos | 203 e 204 de 224 pontos | dentro do ruído: -0,9 ponto percentual (95%: -5,2 a +3,4), sem o item inválido |
| tool-eval-bench, tempo de uma rodada | 0,23 h e 0,24 h | 0,13 h e 0,13 h | |
| `lcb-hard`, como o avaliador marcou | 80 e 82 de 100 | 58 de 100 | |
| `lcb-hard`, sem os 9 itens inválidos | 88% de 91 (rodada 1) | 64% de 91 | provavelmente real: 26 contra 4, p < 0,001 |
| `lcb-hard`, tempo de uma rodada | 7,45 h e 7,88 h | 7,58 h | |

### O avaliador do `lcb-hard`

O `bench2.py` compara o texto exato da saída. Dos 13 itens que os três runs erram, 9 são inválidos. [`results/invalid-items.json`](results/invalid-items.json) tem o motivo de cada um, e [`results/item-check.jsonl`](results/item-check.jsonl) tem a contagem dos testes.

- **6 aceitam qualquer resposta válida:** `abc315_e`, `abc396_e`, `arc181_c`, `arc185_c`, `arc190_a` e `arc191_c`. O `arc190_a` tem também um teste com resposta errada.
- **1 aceita erro de 1e-9:** `abc324_f`.
- **2 têm testes que violam as restrições do enunciado:** `3344` e `abc392_f`.
- **4 ficam na lista:** `abc398_g`, `arc184_c`, `arc190_c` e `arc193_d` têm uma só resposta certa, e nada indica teste inválido. As respostas foram cortadas, falharam com erro, estouraram o tempo ou deram outro valor. No `abc398_g`, uma busca exaustiva confirmou os 31 testes com até 12 vértices. Os testes dos outros três não têm essa confirmação.
- **No tool-eval-bench,** 1 dos 5 itens lidos é inválido: o `TC-62` não reconhece a comparação sob certos títulos.
- **Limite da leitura:** ela cobre só os itens que todos os runs erram. Os outros itens podem ter testes inválidos.

**O que mudaria com um avaliador corrigido.** Este cálculo é posterior ao run e não muda o veredito. As regras de `scripts/check_items.py`, sem os testes inválidos, dão estas notas nas mesmas respostas:

| | Flash-Next Swift 1.5 | Qwen4-35B-A3B base Q8 |
|---|---:|---:|
| Acertos em 100 | 88 e 91 | 66 |

A diferença fica em 22 pontos (95%: 12 a 32), e 11% dos itens mudam entre as rodadas. As cinco regras passariam, com a rodada 1 a 2 pontos do teto e a rodada 2 acima dele. Um modelo melhor que o driver quase não teria espaço para mostrar a diferença.

**A escolha do usuário, em 29/12:** corrigir o avaliador no `bench2.py` e decidir de novo com as respostas gravadas, sem novo run no rig.

### Segunda decisão, com o avaliador corrigido

**Esta decisão é posterior aos resultados.** As regras, os limites e as respostas são os mesmos. Mudaram o avaliador (commit `8287b937`) e a leitura dos itens. Ela foi escrita duas vezes em 29/12: a segunda vez veio depois da busca de testes suspeitos, que o usuário aprovou.

- **Avaliador:** 7 problemas têm uma regra tirada do enunciado (`LCB_RULES`), e os testes que violam o enunciado são pulados (`LCB_INVALID_TESTS`): 6 na primeira vez, 30 depois da busca. As regras saíram do `scripts/check_items.py`, que agora usa as do `bench2.py`.
- **Reavaliação:** o [`lcb_regrade.py`](../../tools/local-llm-bench-m4-32gb/scripts/lcb_regrade.py) avaliou de novo as 300 respostas. 25 resultados mudaram, todos de errado para certo e todos nos 9 itens inválidos. Os registros originais não mudaram.
- **Busca de testes suspeitos:** [`scripts/suspect_tests.py`](scripts/suspect_tests.py) roda cada resposta em todos os testes, e [`scripts/check_constraints.py`](scripts/check_constraints.py) checa as entradas contra o enunciado. Um teste só é inválido com prova. A busca não mudou nenhum dos 300 resultados.
- **Item inválido:** o `abc355_e` é interativo e sai da lista dos dois braços.
- **Notas:** 87 e 91 de 99 para o Flash-Next Swift 1.5 e 66 de 99 para o Qwen4-35B-A3B base Q8.
- **Veredito:** [`results/regraded/decision.md`](results/regraded/decision.md) diz **padrão**. As cinco regras passam.
- **Perto dos limites:** a média das duas rodadas do driver é 89,9%, com teto de 90%. A regra lê só a rodada 1. A rodada 2 levou 7,88 h, com limite de 8 h.
- **Leitura:** os 4 itens que nenhuma rodada acerta foram lidos de novo e ficam na lista. Uma busca direta confirmou os testes pequenos dos quatro.
- **Primeira decisão:** `results/decision.md`, `results/decision.json` e `results/invalid-items.json` ficam como estavam.

Para repetir a decisão: `python3 scripts/decide.py --regraded results/regraded`, na pasta da campanha.

### A lista `lcb-hard-100` (fila 7)

Rodou em 29/12, das 16h30 às 16h39, com o sim do usuário. O `3531` substitui o `abc355_e` na lista, que passa a se chamar `lcb-hard-100`.

- **Escolha:** o próximo problema do mesmo sorteio sem defeito conhecido. O anterior, `abc326_d`, aceita várias respostas.
- **Checagem antes do run:** as 43 respostas esperadas estão certas, conferidas com uma solução de referência, e uma busca completa confirmou essa solução em 3.000
  casos pequenos. Os testes 7 e 24 violam as restrições e são pulados.
- **Resultado:** três respostas certas, duas do Flash-Next Swift 1.5 (31 s e 59 s) e uma do Qwen4-35B-A3B base Q8 (65 s).
- **Notas:** 88 e 92 de 100 contra 67 de 100. `scripts/baseline.py` escreve [`results/lcb-hard-100-baseline.json`](results/lcb-hard-100-baseline.json).
- **A decisão não muda.** Ela continua com os 99 itens das filas 2 e 4.

### Resultado da fila 5 (DeepSWE, soluções de referência)

Rodou em 29/12, das 12h05 às 12h10, com o sim do usuário. **As três soluções passam em todos os testes.** As imagens `amd64`, os testes e o avaliador
funcionam neste Mac. Registros: [`deepswe-oracle.jsonl`](results/deepswe-oracle.jsonl) e [`deepswe-oracle-memory.json`](results/deepswe-oracle-memory.json).

| tarefa | testes novos | testes antigos | tempo dos testes | tempo total | imagem | pico do container |
|---|---:|---:|---:|---:|---:|---:|
| `geo-shapeindex-serialization` (Go) | 24 de 24 | 599 de 599 | 50 s | 77 s | 3,68 GB | 0,39 GB |
| `expr-try-catch-errors` (Go) | 79 de 79 | 66265 de 66265 | 136 s | 145 s | 3,71 GB | 0,28 GB |
| `arktype-json-schema-refs-dependencies` (TypeScript) | 25 de 25 | 1679 de 1679 | 60 s | 81 s | 5,24 GB | 2,63 GB |

- **Medida do container:** uma amostra a cada 5 s, então um pico curto pode faltar.
- **Disco:** o Docker conta 6,4 GB de imagens no total, porque elas dividem camadas, e mais 1,1 GB de cache de build.
- **Memória do Docker:** a máquina virtual foi de 0,7 GB para 16,4 GB e não devolveu a memória depois da última tarefa. O limite dela é 27,9 GB (26 GiB).
- **Swap:** zero.

### Memória da fila 6

**Como estava escrita, a fila 6 não cabia.** O driver chegou a 115,4 GB no `lcb-hard`. Com os 27,9 GB do Docker, a soma passa dos 137,4 GB da máquina.

| opção | pior caso da soma | efeito |
|---|---:|---|
| Sem limite | 143 GB, mais o macOS | não cabe |
| **`--max-memory 88G` no Splash (escolhida)** | cerca de 135 GB, com 10 GB para o macOS | menos cache de conversas antigas; os pesos (71,6 GB) e uma conversa de 262144 tokens (cerca de 10 GB) cabem |
| Contexto menor | depende do cache, não do contexto | muda o que o agente pode fazer |
| Máquina virtual do Docker menor | cerca de 125 GB com 8 GB | reinicia o Docker e para os containers do usuário |

- O limite não muda o que o modelo recebe: contexto, effort, sampling e pesos são os mesmos.
- **Risco:** a conta dos 10 GB do macOS é uma estimativa. O `scripts/docker_memory.py` mede durante a fila, e a regra de parada continua: swap com mais de 2 GB
  ou wired acima de 118 GB.
- **Aprovação:** o usuário respondeu "Rodar o piloto" em 29/12, à pergunta sobre o piloto de até 9 h.

### Resultado da fila 6 (DeepSWE, o driver)

Rodou em 29/12, das 12h22 às 14h16, com código 0 e nenhuma linha repetida. **O piloto funciona no rig: 38 minutos por tarefa, em média, e nenhum
problema de servidor.** O Flash-Next Swift 1.5 (effort `xhigh`) resolve 1 das 3 tarefas. Com 3 tarefas, essa nota não diz nada sobre o nível do modelo
(intervalo de 95%: 1% a 91%).

| tarefa | resultado | testes novos | testes antigos | tempo do agente | tempo total | turnos | tokens de saída | maior contexto |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `geo-shapeindex-serialization` (Go) | **resolvida** | 24 de 24 | 599 de 599 | 34,6 min | 37,6 min | 159 | 117.826 | 202.244 |
| `expr-try-catch-errors` (Go) | não resolvida | 76 de 79 | 66265 de 66265 | 42,5 min | 45,6 min | 251 | 198.925 | 234.469 |
| `arktype-json-schema-refs-dependencies` (TypeScript) | não resolvida | 23 de 25 | 1679 de 1679 | 29,0 min | 30,7 min | 157 | 126.390 | 234.980 |

Registros: [`deepswe-flashnext.jsonl`](results/deepswe-flashnext.jsonl), [`deepswe-flashnext-memory.json`](results/deepswe-flashnext-memory.json) e o código que o
modelo entregou em cada tarefa, em [`deepswe-patches/`](results/deepswe-patches/).

**As duas falhas são do modelo.** O enunciado pede os dois casos, e a solução de referência passa neles:

- **`expr-try-catch-errors`:** o parser recusa um operador depois de `try(...)`, como em `try(items[0], 0) + try(items[1], 10)`. São 3 testes.
- **`arktype-json-schema-refs-dependencies`:** um `$ref` recursivo dentro de `anyOf` rejeita um valor válido. São 2 testes. O enunciado avisa desse caso.

**Servidor:** 568 pedidos, nenhum com falha. O cache cobriu 99,5% dos tokens de entrada, e o decode médio foi 122 tok/s. Os três agentes entregaram o trabalho
antes do limite de 3 h. No `expr-try-catch-errors`, o agente resumiu a conversa uma vez, porque ela chegou perto do limite de contexto.

**Memória:**

| medida | pico |
|---|---:|
| Wired do Mac | 97,2 GB (limite de parada: 118 GB) |
| Máquina virtual do Docker | 35,8 GB |
| Soma das duas no mesmo momento | 128,1 GB de 137,4 GB |
| Swap | zero |
| Maior container (`geo`, durante os testes do agente) | 8,56 GB (limite: 8,59 GB) |
| Imagens e cache de build no disco | 10,2 GB e 4,9 GB |

- **O `--max-memory 88G` bastou.** Sem ele, o driver chega a 115,4 GB, e a soma não cabe.
- **A máquina virtual passou do limite dela (27,9 GB) nesta medida.** O `ps` conta mais que a memória do Linux, e a causa não foi examinada. A conta da
  seção [Memória da fila 6](#memória-da-fila-6) usou o limite, então o pior caso real era maior.
- **O macOS retomou memória da máquina virtual:** ela caiu de 35,8 GB para menos de 8 GB na última tarefa. Na fila 5, ela não caiu.

**Limites do piloto:**

- **Emulação:** as imagens são `amd64`, e o agente tem 30 s por comando. 11 dos 604 comandos passaram desse tempo (6 no `geo`, 4 no `expr`, 1 no `arktype`). O
  efeito na nota não foi medido.
- **Uma rodada e um modelo:** o ruído e a separação entre modelos não foram medidos.

**Previsão para um run maior,** com a média de 38 minutos por tarefa:

| tarefas | um braço | dois braços |
|---:|---:|---:|
| 12 | 7,6 h | 15 h |
| 30 | 19 h | 38 h |
| 40 | 25 h | 51 h |

A previsão supõe o mesmo tempo para o segundo modelo, e três tarefas dão uma média incerta. Com 30 tarefas ou mais, o DeepSWE passa das 8 h da regra "Custo".
Pelas regras, ele seria no máximo "sob demanda". A ideia `deepswe-two-arms` do backlog guarda esse run.

### Previsão das filas 3 e 4

Escrita antes do run das duas filas.


| fila | conteúdo | tempo dos itens | com carga e resfriamento |
|---|---|---:|---:|
| 3 | tool-eval-bench, rodada 2 dos dois braços | 22 min | cerca de 40 min |
| 4 | `lcb-hard` no Qwen4 | 6 h a 8 h (12 questões da bateria mista) | 14 h a 16 h no total da fila |
| 4 | `lcb-hard`, rodada 2 do Flash-Next Swift 1.5 | cerca de 7,5 h (6,0 h a 9,2 h) | |

### Previsão do `lcb-hard`

Escrita antes do run. O resultado está na seção [Resultado da rodada 1](#resultado-da-rodada-1-fila-2).


A campanha [splash192-quality-2026-12](../splash192-quality-2026-12/plan.md) parou depois de 15 dos 100 problemas, com o driver no Splash 1.8.2. Essas respostas não contam aqui, mas mostram dois riscos:

| | driver, 15 primeiros problemas da lista | limite da regra |
|---|---:|---:|
| Acertos | 13 de 15 (87%) | até 90% |
| Tempo | 373 s por problema, ou 10,3 h para 100 | até 8 h |

Três dos 15 problemas levaram mais de 20 minutos cada. Com 15 respostas, a incerteza é grande: o intervalo de 95% do tempo vai de cerca de 3 h a 18 h. Nas 12 questões difíceis da bateria mista, o driver acertou todas nas duas versões do Splash, com as notas corrigidas. O Qwen4 levou de 227 s a 275 s por questão nessas 12.

## Regras de decisão (fixadas antes do run)

| regra | passa se |
|---|---|
| **Teto e piso** | nenhum braço acima de 90% nem abaixo de 10% |
| **Separação** | diferença pareada entre `t8k` e `q8h` com intervalo de 95% que não inclui zero |
| **Repetição** | no máximo 15% dos itens mudam de resultado entre dois runs do mesmo braço |
| **Custo** | no máximo 8 h por braço, uma noite |
| **Avaliador** | no máximo 5% dos itens com teste ou regra inválida |

| resultado | destino |
|---|---|
| Passa em todas | **padrão:** todo modelo ou quant novo roda este benchmark |
| Falha só em "Separação" ou em "Teto e piso" | **regressão:** roda só para achar quebras, como o HumanEval |
| Falha em "Custo" | **sob demanda:** só para candidatos a driver |
| Falha em "Repetição" ou "Avaliador" | não entra |

O HumanEval fica como regressão em qualquer resultado.

**Como o `decide.py` calcula cada regra** (escrito em 27/12, antes do run):

- **Nota:** no tool-eval-bench, os pontos sobre o máximo: 2 para certo, 1 para parcial, 0 para errado. Ela é a média das duas rodadas. No `lcb-hard`, a parte de respostas certas da rodada 1.
- **Separação:** diferença por item entre os braços, com bootstrap de 5000 sorteios (`difference_paired` do `tools/bench/stats.py`).
- **Repetição:** o pior dos braços que têm duas rodadas.
- **Custo:** a soma dos tempos dos itens de uma rodada, na rodada mais lenta.
- **Ordem dos destinos:** "Repetição" e "Avaliador" vêm antes de "Custo", e "Custo" vem antes de "Separação" e "Teto e piso".

**Limite do teste.** Com 100 questões e 30 resultados diferentes entre os braços, a menor diferença que a regra "Separação" detecta é 12 pontos (21 contra 9). Diferenças menores contam como ruído.

## Entrega

1. `docs/standard-benchmarks.md`: o que roda, quando, com que versão, effort e sampling, e como comparar.
2. Scripts compartilhados em `tools/` (prontos): o filtro de dificuldade no `bench2.py` e o `tools/bench/tool_eval.py`. Os resultados vão para `bench/<campanha>/results/`.
3. `results/summary.md` com a nota de base do `t8k` e do `q8h` em cada benchmark aprovado.

## Execução

- **Quem executa:** uma sessão do app do Claude na conexão SSH `macstudio`, ligada à sessão do MacBook ([regra](../../AGENTS.md#long-work-on-the-rig-a-desktop-session-on-the-rig-not-a-headless-agent)).
- **Rig:** Mac Studio M4 Max 128 GB. Rodar `rig hold benchmark-standard-2026-12` antes da primeira fila. Depois da última, rodar `rig release benchmark-standard-2026-12` e `rig load flashnext-concise`. Esta campanha não compara velocidade, então o serviço de embeddings pode ficar ligado.
- **Fila:** `python3 tools/bench/run_queue.py --campaign bench/benchmark-standard-2026-12 bench/benchmark-standard-2026-12/scripts/queue-1-pilot.txt`. Uma linha interrompida por `rig pause --now` continua de onde parou, menos no DeepSWE.
- **Acompanhamento:** a [página ao vivo](../../tools/scripts/rig-live/README.md) mostra o progresso. No `lcb-hard`, os dois braços usam `--live-text`, e ela mostra também o texto das respostas. O efeito dessa opção na velocidade não foi medido em respostas com mais de 1.536 tokens. Os braços usam a mesma opção, e nenhuma regra compara velocidade.
- **Instalação do tool-eval-bench:** os dois comandos estão no início do [`tool_eval.py`](../../tools/bench/tool_eval.py).
- **Instalação do DeepSWE, só antes da 3a:**

  ```bash
  uv venv --python 3.13 ~/.local/opt/pier && uv pip install --python ~/.local/opt/pier/bin/python datacurve-pier==0.3.1
  ```

  ```bash
  git clone https://github.com/datacurve-ai/deep-swe ~/.local/opt/deep-swe && git -C ~/.local/opt/deep-swe checkout 0b9fabbb63b9104d678fe965e1632f2dd9eaa2ea
  ```

- **Docker:** medir a memória livre antes da 3b. O driver chegou a 87,6 GB de wired na bateria do Splash 1.9.2, e a máquina virtual do Docker pode usar até 25,4 GB. Roda um container por vez.
- **Parar e esperar o usuário se:** o disco livre cair abaixo de 150 GB, o swap crescer mais de 2 GB, o wired passar de 118 GB ou o driver não voltar.

## Tasks

- [x] **1. Filtro.** Feito em 27/12 pela [splash192-quality-2026-12](../splash192-quality-2026-12/plan.md): `--lcb-difficulty hard` no `bench2.py`. A v6 tem 350 problemas difíceis.
- [x] **2. Amostra.** A lista está em [`lcb-hard-100.json`](../../tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-100.json). O card do dataset diz `cc`, sem versão.
- [x] **3. tool-eval-bench.** O [`tool_eval.py`](../../tools/bench/tool_eval.py) fixa o commit, grava um registro por cenário e continua um run interrompido. Conferido com um servidor falso: effort, sampling, semente e limite de tokens chegam ao servidor.
- [x] **4. Regras.** `scripts/decide.py`, com testes.
- [x] **5. Filas 1 a 4.** As filas 1 e 2 estão prontas desde 28/12. As filas 3 e 4 rodaram em 28 e 29/12, a pedido do usuário.
- [x] **6. DeepSWE.** A 3a e a 3b rodaram em 29/12 ([fila 5](#resultado-da-fila-5-deepswe-soluções-de-referência), [fila 6](#resultado-da-fila-6-deepswe-o-driver)). O run de 30 a 40 tarefas em dois braços está no backlog, com o tempo medido: `deepswe-two-arms`.
- [x] **7. Entrega.** Feita em 29/12, depois da correção do avaliador: [`docs/standard-benchmarks.md`](../../docs/standard-benchmarks.md) e [`results/summary.md`](results/summary.md). O piloto do DeepSWE entrou no mesmo dia, e a campanha fechou.

**Depois, fora desta campanha:** o run maior do DeepSWE (`deepswe-two-arms` no backlog). O Terminal-Bench Science 0.1 tem o [dataset](https://huggingface.co/datasets/harborframework/terminal-bench-science) oficial ainda privado.
