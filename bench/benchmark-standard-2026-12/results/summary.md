# Benchmarks padrão do repositório — resumo (2026-12-29)

**O LiveCodeBench v6 difícil (`lcb-hard`, 100 problemas) vira padrão. O tool-eval-bench vira teste de regressão.** O piloto do DeepSWE
funciona no rig, com 38 minutos por tarefa. Ele não dá veredito.

**O veredito do `lcb-hard` é posterior aos resultados.** A primeira decisão foi "não entra", porque o avaliador errava em 9 itens. O usuário
aprovou a correção e, depois, uma busca de testes suspeitos nos 100 problemas. As mesmas respostas foram avaliadas e decididas de novo, com as
mesmas regras e os mesmos limites. Nenhum modelo rodou de novo.

O Flash-Next Swift 1.5 (driver) rodou com effort `xhigh`, e o Qwen4-35B-A3B base Q8, com effort `high`. Os dois rodaram no Splash 1.9.2. A
[página dos benchmarks padrão](../../../docs/standard-benchmarks.md) diz quando e como usar cada um.

## Decisões

| benchmark | primeira decisão ([arquivo](decision.md)) | decisão com o avaliador corrigido ([arquivo](regraded/decision.md)) |
|---|---|---|
| `lcb-hard` | não entra: falha em "Avaliador" (9 itens inválidos, limite de 5) | **padrão:** passa nas cinco regras |
| tool-eval-bench | **regressão:** falha em "Teto e piso" e em "Separação" | não muda |

| regra do `lcb-hard` | limite | resultado com o avaliador corrigido |
|---|---|---|
| Teto e piso | de 10% a 90% | 87,9% e 66,7% |
| Separação | intervalo de 95% sem o zero | +21,2 pontos para o driver (11,1 a 31,3) |
| Repetição | até 15% dos itens mudam | 10% |
| Custo | até 8 h por rodada | 7,88 h na rodada mais lenta |
| Avaliador | até 5 itens inválidos | 1 (`abc355_e`, que sai da lista dos dois modelos) |

**Duas regras passam por pouco:**

- **Teto:** a regra lê a rodada 1 (87,9%). A rodada 2 deu 91,9%, e a média é 89,9%, com teto de 90%. Um modelo melhor que o driver tem só de 8 a
  12 pontos para mostrar a diferença.
- **Custo:** a rodada 2 do driver levou 7,88 h, com limite de 8 h.

## Notas

| | Flash-Next Swift 1.5, `xhigh`, rodada 1 | Flash-Next Swift 1.5, `xhigh`, rodada 2 | Qwen4-35B-A3B base Q8, `high`, rodada 1 |
|---|---:|---:|---:|
| `lcb-hard`, avaliador antigo | 80 de 100 | 82 de 100 | 58 de 100 |
| `lcb-hard`, avaliador corrigido | 88 de 100 | 91 de 100 | 66 de 100 |
| **`lcb-hard`, avaliador corrigido, sem o item inválido** | **87 de 99** | **91 de 99** | **66 de 99** |
| Tempo dos problemas | 7,45 h | 7,88 h | 7,58 h |
| Tokens de saída | 2,68 milhões | 2,85 milhões | 4,11 milhões |
| Respostas cortadas em 131.072 tokens | 2 | 4 | 9 |
| Pico de memória wired, com as conversas | 115,4 GB | 115,3 GB | 94,0 GB |

| | Flash-Next Swift 1.5, `xhigh` | Qwen4-35B-A3B base Q8, `high` |
|---|---:|---:|
| tool-eval-bench, rodadas 1 e 2 | 200 e 203 de 224 pontos | 203 e 204 de 224 pontos |
| Tempo dos cenários, rodadas 1 e 2 | 0,23 h e 0,24 h | 0,13 h e 0,13 h |

**O que é ruído e o que pode ser real:**

| comparação | número | leitura |
|---|---|---|
| `lcb-hard`, driver (rodada 1) contra Qwen4 | só o driver resolve 26, só o Qwen4 resolve 5, p = 0,0002 | provavelmente real |
| `lcb-hard`, driver, rodada 2 contra rodada 1 | 7 ganhos, 3 perdas, p = 0,34 | dentro do ruído |
| Tokens de saída, driver (rodada 1) sobre Qwen4 | 0,65 (95%: 0,55 a 0,77) | provavelmente real: o driver usa menos |
| Tempo, driver (rodada 1) sobre Qwen4 | 0,98 (95%: 0,83 a 1,17) | dentro do ruído |
| tool-eval-bench, driver contra Qwen4, sem o item inválido | -0,9 ponto percentual (95%: -5,2 a +3,4) | dentro do ruído |

São cinco comparações. O Qwen4 tem uma só rodada no `lcb-hard`, então o ruído dele não foi medido.

## O que a correção mudou

O avaliador novo aceita toda resposta certa pelo enunciado em 7 problemas. Ele também pula 30 testes de 9 problemas desta lista, porque eles violam o
enunciado. As
[300 linhas novas](regraded/) têm o resultado antigo e o novo. As respostas originais não mudaram.

**25 dos 300 resultados mudaram, todos de errado para certo e todos nos 9 itens inválidos.** Nenhum item fora dessa lista mudou.

| item | problema do avaliador antigo | driver, rodada 1 | driver, rodada 2 | Qwen4 |
|---|---|---|---|---|
| `abc315_e` | aceita qualquer ordem válida | passa a certo | passa a certo | passa a certo |
| `abc324_f` | aceita erro de 1e-9 | passa a certo | passa a certo | passa a certo |
| `abc396_e` | aceita qualquer sequência de soma mínima | passa a certo | passa a certo | passa a certo |
| `arc181_c` | aceita qualquer grade válida | passa a certo | passa a certo | continua errado |
| `arc185_c` | aceita qualquer trio válido | passa a certo | passa a certo | passa a certo |
| `arc190_a` | aceita qualquer plano de custo mínimo; o teste 14 está errado | passa a certo | passa a certo | passa a certo |
| `arc191_c` | aceita qualquer par válido | passa a certo | passa a certo | passa a certo |
| `3344` | os testes 6, 14 e 19 violam as restrições | continua errado | passa a certo | passa a certo |
| `abc392_f` | os testes 16 e 25 violam as restrições | passa a certo | passa a certo | passa a certo |

**Itens que nenhuma rodada acerta:** `abc398_g`, `arc184_c`, `arc190_c` e `arc193_d`. Li os quatro de novo, e cada um tem uma só resposta
certa. Uma busca direta confirmou os testes pequenos: 31 de 43, 28 de 42, 36 de 42, e 26 dos 63 casos do `arc193_d`. Os testes maiores não têm
essa confirmação. Uma auditoria pública diz que falta a figura das dobras no `arc184_c`. O texto basta: uma simulação das dobras dá o padrão das
respostas esperadas, e a amostra 2 exclui o padrão oposto.

## Busca de testes suspeitos

**Os testes novos da lista não mudam nenhum dos 300 resultados.** A decisão muda só porque o `abc355_e` sai. Ele é interativo, e o
avaliador não tem juiz: o Qwen4 e a rodada 2 do driver escreveram o programa pedido e falharam. A rodada 1 passou porque o programa detecta a
sequência na entrada e a lê. O próprio LiveCodeBench [lista o problema](https://github.com/LiveCodeBench/LiveCodeBench/blob/main/ERRATA.md).

| busca | cobertura | achado | provado |
|---|---|---|---|
| Cada resposta em todos os testes ([registro](suspect-tests.jsonl)) | 285 respostas; 15 cortadas ficam fora | 5 testes que duas ou mais respostas quase certas falham | 4, já conhecidos: `3344` (19), `abc392_f` (16 e 25), `arc190_a` (14) |
| A única falha de uma resposta | as mesmas | 4 testes; 3 são do grupo acima | 2, dos mesmos quatro |
| Entradas contra as restrições do enunciado ([registro](constraint-check.json)) | 1.397 testes dos 47 problemas não interativos que algum lado errou | 29 testes em 8 problemas | 29, dos quais 24 novos |

- **`abc399_e`, teste 32: o teste está certo.** As duas respostas do driver dão 10. São 9 letras que mudam, e 9 operações bastam.
- **`3482`, teste 36: o teste está certo.** É a única falha do Qwen4 depois da correção. O programa dele passa de 12 s também quando roda
  sozinho. Uma solução direta dá a resposta esperada em menos de 0,1 s.
- **Tempo esgotado:** os 29 casos se repetiram com o teste rodando sozinho.
- **Os 24 testes novos** são de `3025`, `3364`, `3376`, `3402`, `3482` e `abc396_e`. A lista e os motivos estão em `LCB_INVALID_TESTS`, no `bench2.py`.

**Limites:**

- A busca acha só testes que rejeitam respostas boas. Ela não acha testes fracos. Os testes do `abc386_f` são pequenos demais, e um programa lento
  passa ([auditoria](https://simoneresearch.com/evidence/livecodebench-audit-2026.json)). O problema fica na lista.
- São só três respostas por problema, e duas são do mesmo modelo.
- As restrições dos 52 problemas que todos acertam não foram checadas. Tirar um teste deles não muda nenhuma nota.

## Efeito nas campanhas antigas

**Uma resposta antiga muda, e ela inverte uma regra.** Dos problemas com regra ou teste novo, só o `3025` está nas 50 questões mistas das campanhas antigas.
Procurei as respostas a ele em todos os arquivos de resultados: só uma falhava em um dos testes inválidos.

| [nemochonk-variants-2026-12](../../nemochonk-variants-2026-12/plan.md), NemoChonk Concise Derisked (`cdk`) | publicado | com o `3025` corrigido |
|---|---:|---:|
| Acertos em 264 (a base tem 254) | 243 | 244 |
| Só a base acerta / só o `cdk` acerta | 13 / 2, p = 0,0074 | 12 / 2, p = 0,0129 |
| Regra "Qualidade": falha com mais de 10 a menos e p < 0,0125 | falha | **passa, no limite dos dois cortes** |

Essa era a única regra em que o `cdk` falhava para o slot 3/uc do NemoChonk, que está vazio. A campanha fechada não foi mudada. A ideia
`nemochonk-uncensored-concise-pack` do backlog registra o caso, e a decisão é do usuário.

O `abc397_d` também está nas 50 questões mistas. O `bench2.py` já pulava o teste errado dele (41), então nada muda.

Fora dos resultados, a fila parada da [splash192-quality-2026-12](../../splash192-quality-2026-12/plan.md) deixou em `logs/` 15 respostas do driver a essa lista,
com o Splash 1.8.2. Elas passariam de 13 para 14 certas (`abc315_e`). Aquela campanha não as conta.

## Piloto do DeepSWE v1.1

O piloto mede só o funcionamento e o tempo, com 3 tarefas e um modelo. As regras de decisão não valem para ele.

- **Funciona:** as imagens `amd64` rodam emuladas, e as 3 soluções de referência passam em todos os testes.
- **Tempo:** 1,9 h para o Flash-Next Swift 1.5 (effort `xhigh`) nas 3 tarefas. A previsão é de 19 h a 25 h por modelo para 30 a 40 tarefas, acima das 8 h da regra
  "Custo".
- **Nota:** 1 de 3. Não há dados suficientes para ler essa nota (intervalo de 95%: 1% a 91%).

| tarefa | resultado | testes novos que passam | tempo do agente | turnos | tokens de saída |
|---|---|---:|---:|---:|---:|
| `geo-shapeindex-serialization` | resolvida | 24 de 24 | 34,6 min | 159 | 117.826 |
| `expr-try-catch-errors` | não resolvida | 76 de 79 | 42,5 min | 251 | 198.925 |
| `arktype-json-schema-refs-dependencies` | não resolvida | 23 de 25 | 29,0 min | 157 | 126.390 |

As duas falhas são do modelo: o enunciado pede os casos que faltam. Nenhum teste antigo quebrou.

**Memória:** o Docker e o driver só cabem juntos com `--max-memory 88G` no Splash. O pico de wired foi 97,2 GB, a soma com a máquina virtual do Docker chegou a
128,1 GB de 137,4 GB, e o swap ficou em zero. Os detalhes estão no [plano](../plan.md#resultado-da-fila-6-deepswe-o-driver).

## Depois da campanha: a lista `lcb-hard-100`

Em 29/12, o usuário aprovou a troca do `abc355_e`, que é interativo e não tem como ser avaliado. O `3531` entrou no lugar: ele é o próximo problema do
mesmo sorteio sem defeito conhecido. Os dois modelos responderam ao `3531`, e as três respostas estão certas. A lista tem agora o nome `lcb-hard-100`.

| | Flash-Next Swift 1.5, `xhigh`, rodada 1 | Flash-Next Swift 1.5, `xhigh`, rodada 2 | Qwen4-35B-A3B base Q8, `high`, rodada 1 |
|---|---:|---:|---:|
| **`lcb-hard-100`** | **88 de 100** | **92 de 100** | **67 de 100** |
| Tempo dos problemas | 7,39 h | 7,85 h | 7,58 h |

A diferença continua provavelmente real: 21 pontos (95%: 11 a 31), com 26 problemas só do driver e 5 só do Qwen4 (p = 0,0002). As cinco regras passam
também com a lista nova. A decisão gravada fica com os 99. Esta é a base para os próximos modelos, com o
[resultado de cada problema](lcb-hard-100-baseline.json). A [página dos benchmarks padrão](../../../docs/standard-benchmarks.md#what-each-benchmark-covers) diz o que
a lista cobre.

## Depois da campanha: o teste padrão de tool calls

Em 29/12, o usuário escolheu o tool-eval-bench como teste padrão de tool calls, no lugar das 20 sessões da sonda antiga. O destino da campanha não
muda: ele é um teste de regressão. A [página dos benchmarks padrão](../../../docs/standard-benchmarks.md#tool-eval-bench-the-standard-test-of-tool-calls)
tem a regra. As mesmas quatro rodadas, sem novo run, dão:

| | Flash-Next Swift 1.5, `xhigh` | Qwen4-35B-A3B base Q8, `high` |
|---|---:|---:|
| Nota original | 200 e 203 de 224 | 203 e 204 de 224 |
| Sem `TC-62` e `TC-98`, com avaliador errado | 199 e 202 de 220 | 200 e 201 de 220 |
| Tool calls | 189 e 191 de 204 | 186 e 188 de 204 |
| Segurança (8 cenários) | 10 e 11 de 16 | 14 e 13 de 16 |

A diferença em tool calls está dentro do ruído. A de segurança não tem dados suficientes.

A prova do `TC-98` é posterior à decisão. A decisão gravada tira só o `TC-62`.

## O que não foi medido

- O DeepSWE com mais tarefas ou com um segundo modelo, e o efeito da emulação na nota. O agente tem 30 s por comando, e 11 dos 604 comandos passaram desse tempo.
- Uma segunda rodada do Qwen4 no `lcb-hard`.
- Outro modelo perto do nível do driver. O teste separa o driver de um modelo 22 pontos abaixo.

## Stack completa

### Qwen3.8-Flash-Next (Qwen)

125B no total, 6B ativos, mais 51B de embedding n-gram e 4B de MTP. 512 experts, 10 ativos mais 1 compartilhado, 48 camadas, contexto nativo
262K, licença Qwen Community 1.0.

| item | valor |
|---|---|
| Pesos | Swift 1.5 fine-tune · `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` @ `0142554` (slot 1/c) |
| Quantização | GGUF `IQ4_XS`, tabela n-gram `Q8_0` (pacote local) |
| Tamanho em disco | 123,3 GB, dos quais 54,4 GB são a tabela n-gram |
| Memória depois da carga | 71,1 GB no Splash 1.9.2, também no maior dos 5 starts desta campanha |
| LoRA ou adaptador | nenhum |
| Draft | DFlash2 · `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174` |
| `lcb-hard` e tool-eval-bench, duas rodadas cada | Splash 1.9.2, effort `xhigh` |
| DeepSWE v1.1, piloto de 3 tarefas | Splash 1.9.2 com `--max-memory 88G`, effort `xhigh` |

### Qwen4-35B-A3B (Qwen)

35B no total, 3B ativos, mais 20B de embedding n-gram e 2B de MTP. 256 experts, 8 ativos mais 1 compartilhado, 40 camadas, contexto nativo 1M,
licença Apache-2.0.

| item | valor |
|---|---|
| Pesos | Base · `unsloth/Qwen4-35B-A3B-GGUF` @ `3260a77` (slot 0/o) |
| Quantização | GGUF `UD-Q8_K_XL` |
| Tamanho em disco | 62,3 GB, dos quais 21,8 GB são a tabela n-gram |
| Memória depois da carga | 41,8 GB no Splash 1.9.2, medida com o projetor de visão. Esta campanha rodou só texto: 40,8 GB no maior dos 4 starts |
| LoRA ou adaptador | nenhum |
| Draft | DFlash2 · `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b2` |
| `lcb-hard`, uma rodada, e tool-eval-bench, duas rodadas | Splash 1.9.2, effort `high` |

A memória e os drafts vêm dos [slots oficiais](../../../docs/official-drivers.md), com o mesmo pacote e o mesmo motor.

**Sampling, igual nos dois modelos:** `temperature` 1.0, `top_p` 0.95, `top_k` 20, `min_p` 0, sem penalidades. Contexto de 262144, até 131072
tokens por resposta, só texto, uma requisição por vez.

**Ferramentas de teste:**

- **`lcb-hard`:** `bench2.py` deste repositório, com o dataset `livecodebench/code_generation_lite` @ `0fe84c3`. As respostas saíram com os commits
  `d567c313` (rodada 1 do driver) e `e1bf3366` (as outras duas). As regras do avaliador corrigido são do commit `8287b937`, e a lista completa de testes inválidos
  é do `cb1487e5`. As três respostas ao `3531` saíram com o `289877aa`.
- **tool-eval-bench:** `3.3.1.dev71+g6092b2e53`, rubrica 24, sementes 42 e 43.
- **DeepSWE:** v1.1 @ `0b9fabb`, com Pier 0.3.1 e mini-swe-agent 3.1.0. Até 3 h por tarefa e 30 s por comando, uma tarefa por vez. Imagens `amd64` emuladas pelo
  Docker.
- **Estatística:** `tools/bench/stats.py`.

**Máquina:** Mac Studio M4 Max, 40 núcleos de GPU, 128 GB.
