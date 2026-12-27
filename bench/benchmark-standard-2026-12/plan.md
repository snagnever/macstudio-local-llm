> Current status: see [campaign.yaml](campaign.yaml).

# Benchmarks padrão do repositório — runbook (2026-12-26)

**Pergunta:** quais destes benchmarks viram padrão do repositório: tool-eval-bench e LiveCodeBench difícil (`lcb-hard`)? O DeepSWE v1.1 roda no rig, e em quanto tempo por tarefa?

**Origem:** pedido do usuário de 26/12. A campanha substitui a ideia `lcb-hard-100` do backlog.

**Mudança de 26/12, com o sim do usuário, antes de qualquer run.** O SWE-sweep saiu, e o piloto da ideia `deepswe-pilot` entrou no lugar. Os motivos estão em [SWE-sweep, fora](#swe-sweep-fora). As regras de decisão não mudaram.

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
| Versão | v3.3.0, commit `6092b2e`, rubrica 24 | dataset `0fe84c3`, já fixado no `bench2.py` | v1.1; fixar o commit na etapa 0 |
| Correção | regras fixas, sem juiz | testes | testes, sem juiz |
| Licença | MIT | conferir na etapa 0 | Apache-2.0 no repositório; conferir as tarefas na etapa 0 |
| Fonte | [repositório](https://github.com/SeraphimSerapis/tool-eval-bench), [método](https://github.com/SeraphimSerapis/tool-eval-bench/blob/main/docs/methodology.md) | [dataset](https://huggingface.co/datasets/livecodebench/code_generation_lite) | [repositório](https://github.com/datacurve-ai/deep-swe), [notas da v1.1](https://deepswe.datacurve.ai/blog/deepswe-v1-1) |

### Limites conhecidos

- **tool-eval-bench.** O Splash está na lista de servidores aceitos. O oMLX e o Sushi não estão, e usam o caminho genérico da OpenAI. Não há cenário em português. Notas só se comparam com a mesma rubrica.
- **`lcb-hard`.** Os problemas terminam em abril de 2025, então a nota serve para comparar braços, não como nível absoluto. O dataset tem testes inválidos. Os 12 problemas difíceis da amostra atual tiveram 63% de acerto em 18 runs, antes da correção do avaliador.
- **DeepSWE, custo.** Cada tarefa tem limite de 3 h e pede 8 GB de RAM. A estimativa para 30 a 40 tarefas é de 20 a 30 h por braço, sem piloto. Ela já passa do limite da regra "Custo", então o destino provável é "sob demanda".
- **DeepSWE, instalação.** Ele pede o Pier mais novo que a 0.3.0. Não foi verificado se as imagens Docker rodam no Mac.
- **DeepSWE, separação.** O card do Qwen4 dá 61,8 para o Qwen4, 58,7 para o Flash-Next base e 42,2 para o Qwen3.8-27B. Não há nota do Swift 1.5.

### SWE-sweep, fora

- **Licença.** O arquivo `LICENSE` diz que código e dados servem só para a revisão do artigo e que a licença pública vem depois.
- **Custo.** Cada tarefa declara 12 h de limite para o agente, 16 vCPUs e 64 GiB. O Docker do rig tem 25,4 GiB (lido em 26/12).
- **Sensibilidade.** A melhor nota publicada é 12,9%. Os 13 repositórios pequenos somam 145 bugs. Com 5% de acerto, são cerca de 7 bugs por braço. Esse número não separa dois modelos locais.
- **Fonte.** [Repositório](https://github.com/facebookresearch/swe-sweep), [site](https://swesweep.com/) e [artigo](https://arxiv.org/abs/2611.35250).

## Braços

| braço | pesos | Splash | effort |
|---|---|---|---|
| Driver (`t8k`) | Flash-Next Swift 1.5 `IQ4_XS`, tabela n-gram `Q8_0` | 1.8.2 | `xhigh` |
| Qwen4 Q8 (`q8h`) | `unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL`, `3260a77` | 1.8.2 | `high` |

O `q8h` é o contraste: ele já fica 7 questões abaixo do driver no LiveCodeBench misto. O sampling é o do fabricante. Um modelo por vez, uma requisição por vez.

## Etapas

| etapa | conteúdo | tempo |
|---|---|---:|
| 0 | versões, licenças, filtro de dificuldade, amostra fixa, testes | sem modelo |
| 1a | tool-eval-bench: `doctor` e `run --short` (15 cenários) nos dois braços | mede o tempo da 1b |
| 1b | `run --seed 42 --hardmode` (112 cenários), 2 vezes por braço | definido pela 1a |
| 2a | `lcb-hard`: 10 problemas por braço | mede o tempo da 2b |
| 2b | `lcb-hard`: 100 problemas por braço, mais uma repetição dos 100 no `t8k` | definido pela 2a |
| 3a | DeepSWE: construir as imagens de 3 tarefas e rodar os testes delas, sem modelo | mede build e correção |
| 3b | DeepSWE: `t8k` nas mesmas 3 tarefas, limite de 3 h cada | até 9 h |

- **A 3b só começa se as 3 imagens e os testes delas rodarem no rig.** Sortear as 3 tarefas uma vez e gravar o `--sample-seed`.
- **O piloto não dá veredito.** Com 3 tarefas e um braço, ele mede só o funcionamento e o tempo. As regras abaixo valem para o tool-eval-bench e o `lcb-hard`.
- **Amostra do `lcb-hard`:** 100 problemas sorteados uma vez com a semente do `bench2.py`. A lista de ids fica num arquivo do repositório. Todo modelo futuro usa a mesma lista.
- **Erros do avaliador:** ler à mão todo problema que os dois braços erram, contra o enunciado, antes de olhar a nota final. Um teste inválido sai da lista para todos os braços.
- **Registro:** cada linha tem `wall_start`, `wall_end`, `prompt_tokens`, `completion_tokens`, effort e versão do benchmark.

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

**Limite do teste.** Com 100 questões e 30 resultados diferentes entre os braços, a menor diferença que a regra "Separação" detecta é 12 pontos (21 contra 9). Diferenças menores contam como ruído.

## Entrega

1. `docs/standard-benchmarks.md`: o que roda, quando, com que versão, effort e sampling, e como comparar.
2. Scripts compartilhados em `tools/`: o filtro de dificuldade no `bench2.py` e um comando único para o tool-eval-bench. Os resultados vão para `bench/<campanha>/results/`.
3. `results/summary.md` com a nota de base do `t8k` e do `q8h` em cada benchmark aprovado.

## Execução

- **Rig:** Mac Studio M4 Max 128 GB. Travar e descarregar o modelo no [painel do rig](http://mac-studio:4002/ui/) antes de cada fila.
- **Instalação do tool-eval-bench:** `uvx --from 'tool-eval-bench @ git+https://github.com/SeraphimSerapis/tool-eval-bench.git@6092b2e53c7447134c1638d4692050a19bab14c8' tool-eval-bench doctor --base-url http://127.0.0.1:8585`.
- **Docker:** medir a memória livre antes da 3b. O driver ocupa cerca de 81 GB de wired a 256K. Usar `--override-memory-mb` e um container por vez.
- **Parar e esperar o usuário se:** o disco livre cair abaixo de 150 GB, o swap crescer mais de 2 GB, o wired passar de 118 GB ou o driver não voltar.

## Tasks

- [x] **1. Filtro.** Feito em 27/12 pela [splash192-quality-2026-12](../splash192-quality-2026-12/plan.md): a v6 tem 350 problemas difíceis. Criar `--lcb-difficulty hard` no `tools/local-llm-bench-m4-32gb/scripts/bench2.py`. Sem a flag, a amostra atual não pode mudar. Escrever o teste antes. Contar de novo os problemas difíceis da v6.
- [ ] **2. Amostra.** A lista está em [`lcb-hard-100.json`](../../tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-100.json). Falta conferir a licença. Nenhum braço rodou os 100 problemas: a splash192-quality-2026-12 parou depois de 15, que não contam. Gravar a lista dos 100 ids e a licença do dataset.
- [ ] **3. tool-eval-bench.** Fixar a versão. Conferir como ele envia effort e sampling ao Splash. Exportar os resultados em JSONL com os campos de tempo e de tokens.
- [ ] **4. Regras.** `scripts/decide.py` com as cinco regras e testes.
- [ ] **5. Filas 1 e 2.** Rodar os pilotos, escrever o tempo previsto neste plano e só então rodar as filas completas.
- [ ] **6. DeepSWE.** Instalar o Pier num ambiente separado, conferir a licença das tarefas e rodar a 3a e a 3b. Se o piloto funcionar, gravar no backlog a ideia do run de 30 a 40 tarefas em dois braços, com o tempo medido.
- [ ] **7. Entrega.** Os três itens da seção "Entrega", o `campaign.yaml` e o `build.py`.

**Depois, fora desta campanha:** o run completo do DeepSWE. O Terminal-Bench Science 0.1 tem o [dataset](https://huggingface.co/datasets/harborframework/terminal-bench-science) oficial ainda privado.
