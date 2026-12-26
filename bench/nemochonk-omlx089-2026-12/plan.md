> Current status: see [campaign.yaml](campaign.yaml).

# oMLX 0.8.9 contra 0.8.8 no NemoChonk-Nano

**Pergunta:** o NemoChonk-Nano deve passar do oMLX 0.8.8 para o 0.8.9 no rig?

O teste compara as duas versões com o mesmo pack, os mesmos ajustes e a mesma amostragem. Ele não compara o modelo com o driver Flash-Next: um ganho de 9% levaria o decode a 128K de 88 para 96 tok/s, contra 119 do driver.

## O que muda na 0.8.9

- **Decode com `min_p` e MTP** ([jundot/omlx#6834](https://github.com/jundot/omlx/pull/6834)). O PR mede +8,6% e +9,5% num M5 Ultra, com packs oQ2e e oQ2h. O autor não mediu chips M1 a M4. O rig tem um M4 Max e usa o pack oQ4e.
- **Saída diferente.** O mesmo PR muda o arredondamento dos pesos do roteador de experts. Por isso o teste repete tool calls e contexto longo.
- **Thinking.** A 0.8.9 reconhece um bloco `[THINK]` aberto no prompt ([#6764](https://github.com/jundot/omlx/pull/6764)) e deixa o modelo raciocinar antes de uma saída estruturada ([#6785](https://github.com/jundot/omlx/pull/6785)). Este teste não mede essas correções.
- **Prefill.** O Prefill Accelerator V2 exige uma segunda máquina e ainda não aceita o NemoChonk ([#6823](https://github.com/jundot/omlx/pull/6823), aberto). O teste mede o prefill só para detectar piora.

## Braços

| braço | runtime | resto |
|---|---|---|
| `nch` | oMLX 0.8.8 (controle) | `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e9`, effort `high`, Lightning MTP, `temperature 1.0`, `top_p 1.0`, `top_k 0`, `min_p 0.005` |
| `n89` | oMLX 0.8.9 | igual |

As duas versões e o pack já estão no rig. O teste não baixa nada.

## Medida de decode

O `cache_probe.py` gera cerca de seis respostas quentes curtas por contexto. O decode delas variou de 81 a 95 tok/s numa mesma medida, e isso esconde um ganho de 3%. O `scripts/decode_ab.py` usa mais texto:

- quatro blocos, na ordem `nch`, `n89`, `n89`, `nch`, cada um com um servidor novo;
- em cada bloco, a 32K e a 128K: uma requisição fria e 16 respostas de até 1024 tokens (8 tarefas, 2 repetições) sobre o contexto em cache;
- um aquecimento antes da medida, porque a 0.8.9 monta uma cabeça de draft na primeira requisição com `min_p`.

A razão é a média geométrica, por tarefa, do decode novo sobre o antigo. O intervalo de 95% vem de um bootstrap das respostas dentro de cada tarefa.

## Regras de decisão (fixadas antes do run)

| regra | a 0.8.9 passa se |
|---|---|
| **Carga** | o smoke da `nemochonk-omlx-2026-12` passa em todos os itens |
| **Memória** | wired no pico ≤ 110 GB, swap Δ ≤ 0,5 GB, zero recusas por memória, e pico nos blocos de decode no máximo 3 GB acima da 0.8.8 |
| **Decode** | a 128K, razão ≥ 1,03 e limite inferior do intervalo > 1,0 |
| **Prefill e cache** | cold TTFT a 128K no máximo 5% maior, `cached_tokens` mediano ≥ 90% do prompt e zero erros |
| **Tool calls** | ≥ 19 de 20 sessões certas e zero turnos só de thinking |
| **Contexto longo** | 16/16 a 131072 e a 262144 |

| veredito | quando | ação |
|---|---|---|
| `adopt` | passa em tudo | propor a troca do launcher para a 0.8.9 |
| `keep` | falha só em Decode | manter a 0.8.8, salvo se o usuário precisar das correções de thinking |
| `reject` | falha em Prefill e cache, Tool calls ou Contexto longo | manter a 0.8.8 |
| `stopped` | falha em Carga ou Memória | a fila para; manter a 0.8.8 |

- **Falha em Tool calls ou em Contexto longo:** rodar a mesma sonda no `nch` antes de culpar a versão. O controle no effort `high` não tem medida de contexto longo.
- **A troca do launcher fica com o usuário.** Depois dela, a bateria de 264 questões precisa rodar na 0.8.9 antes de uma comparação com as notas da 0.8.8.

## Restrições

- Um modelo por vez. A fila para o driver da porta 8585 e o religa no fim.
- Nunca apagar nem mover nada em `~/rig-drivers/`.
- Parar o oMLX no fim de cada linha ([#6895](https://github.com/jundot/omlx/issues/6895)). O `run-candidate.sh` já faz isso.
- Uma requisição por vez ([#6613](https://github.com/jundot/omlx/issues/6613)).
- A fila para com disco livre < 150 GB, swap Δ > 2 GB ou wired > 118 GB (`guard.sh`).

## Execução

O tempo estimado é de cerca de 2 h, com o driver parado. Smoke, tool calls e contexto longo somam 20 min nas medidas da `nemochonk-variants-2026-12`. O tempo dos blocos de decode é uma estimativa.

No rig, a partir da pasta da campanha:

```bash
mkdir -p logs && nohup caffeinate -i bash scripts/start.sh > logs/start.log 2>&1 < /dev/null &
```

`touch logs/STOP` encerra a fila depois da linha atual. O `start.sh` espera outra fila do rig terminar.

- [x] **Step 1:** escrever os scripts, as regras e os testes.
- [x] **Step 2:** com o OK do usuário, mudar o status para `running` e iniciar a fila.
- [x] **Step 3:** ler `results/rules.json` e `results/tables.md`, e as sessões de tool call que falharem.
- [x] **Step 4:** escrever `results/summary.md`, fechar o `campaign.yaml` e commitar os resultados.
- [ ] **Step 5** (não se aplica: o veredito é `keep`)**:** se o veredito for `adopt` e o usuário aceitar, trocar a versão em `tools/scripts/rig-drivers/serve-nemochonk.sh` e no card do modelo, e fixar a 0.8.9 na `nemochonk-stress-2026-12`.

## Arquivos

| arquivo | papel |
|---|---|
| `scripts/run-arm.sh` | `nch` e `n89`, pelo `run-candidate.sh` |
| `scripts/decode_ab.py`, `decode-block.sh` | a sonda de decode e um bloco dela |
| `scripts/smoke.sh`, `toolcall.sh`, `longctx.sh` | as sondas das campanhas anteriores, com estes braços |
| `scripts/decide.py` | aplica as regras; grava `results/rules.json` e `results/tables.md` |
| `scripts/queue.txt`, `start.sh` | a fila e o início dela |
| `tests/test_nemochonk_omlx089.py` | testes |
