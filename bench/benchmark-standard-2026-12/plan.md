> Current status: see [campaign.yaml](campaign.yaml).

# Benchmarks padrão do repositório — runbook (2026-12-26)

**Pergunta:** quais destes três benchmarks viram padrão do repositório: tool-eval-bench, LiveCodeBench difícil (`lcb-hard`) e SWE-sweep?

**Origem:** pedido do usuário de 26/12. A campanha substitui a ideia `lcb-hard-100` do backlog.

## Por que trocar

A bateria de 264 questões não separa mais os modelos bons ([notas corrigidas de 23/12](../battery-regrade-2026-12/results/regrade-summary.md)):

| suíte | Flash-Next Swift 1.5 (`t8k`, driver) | Qwen4-35B-A3B Q8 (`q8h`) | problema |
|---|---:|---:|---|
| HumanEval | 162 de 164 | 160 de 164 | saturada |
| LiveCodeBench, 50 mistas | 50 de 50 | 43 de 50 | o driver está no teto |
| Tool calls, 20 sessões | 20 de 20 | — | saturada |

Um modelo melhor que o driver não aparece nessas suítes.

## Candidatos

| | tool-eval-bench | `lcb-hard` | SWE-sweep |
|---|---|---|---|
| Mede | tool calls, segurança, recuperação de erro | código difícil, resposta única | achar e corrigir bugs num repositório, sem dica |
| Tamanho | 69 cenários padrão + 43 Hard Mode | 100 de 350 problemas difíceis da release v6 | 100 repositórios, 4.068 bugs |
| Versão | v3.3.0, commit `6092b2e`, rubrica 24 | dataset `0fe84c3`, já fixado no `bench2.py` | commit `3cd65a2` (03/12) |
| Correção | regras fixas, sem juiz | testes | testes escondidos; uma regressão zera a tarefa |
| Licença | MIT | conferir na etapa 0 | **só para revisão do artigo** |
| Fonte | [repositório](https://github.com/SeraphimSerapis/tool-eval-bench), [método](https://github.com/SeraphimSerapis/tool-eval-bench/blob/main/docs/methodology.md) | [dataset](https://huggingface.co/datasets/livecodebench/code_generation_lite) | [repositório](https://github.com/facebookresearch/swe-sweep), [site](https://swesweep.com/), [artigo](https://arxiv.org/abs/2611.35250) |

### Limites conhecidos

- **tool-eval-bench.** O Splash está na lista de servidores aceitos. O oMLX e o Sushi não estão, e usam o caminho genérico da OpenAI. Não há cenário em português. Notas só se comparam com a mesma rubrica.
- **`lcb-hard`.** Os problemas terminam em abril de 2025, então a nota serve para comparar braços, não como nível absoluto. O dataset tem testes inválidos. Os 12 problemas difíceis da amostra atual tiveram 63% de acerto em 18 runs, antes da correção do avaliador.
- **SWE-sweep, licença.** O arquivo `LICENSE` diz que código e dados servem só para a revisão do artigo e que a licença pública vem depois. A etapa 3 espera essa licença ou uma decisão do usuário.
- **SWE-sweep, custo.** Cada tarefa declara 12 h de limite para o agente, 16 vCPUs e 64 GiB. O Docker do rig tem 25,4 GiB (lido em 26/12).
- **SWE-sweep, sensibilidade.** A melhor nota publicada é 12,9%. Os 13 repositórios pequenos abaixo somam 145 bugs. Com 5% de acerto, são cerca de 7 bugs por braço. Esse número não separa dois modelos locais.
- **SWE-sweep, instalação.** Ele pede uma revisão do Harbor posterior à 0.23. O rig tem a 0.8.0, que outras campanhas usam. Instalar num ambiente separado.

Repositórios pequenos do SWE-sweep, com o número de bugs: dateutil 10, click 13, isort 11, arrow-py 4, pendulum 9, pint 13, mpmath 16, networkx 18, dayjs 11, luxon 14, gin 11, echo 6, testify 9. Os Dockerfiles deles não fixam x86_64. O build em ARM não foi testado.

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
| 3a | SWE-sweep: agente `oracle` em dateutil, click e gin, sem modelo | mede build e correção |
| 3b | SWE-sweep: `t8k` nos mesmos 3 repositórios, limite de 2 h cada | até 6 h |

- **A etapa 3 só começa com a licença resolvida.** A 3b só começa se o `oracle` fizer 100% nos 3 repositórios.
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

- [ ] **1. Filtro.** Criar `--lcb-difficulty hard` no `tools/local-llm-bench-m4-32gb/scripts/bench2.py`. Sem a flag, a amostra atual não pode mudar. Escrever o teste antes. Contar de novo os problemas difíceis da v6.
- [ ] **2. Amostra.** Gravar a lista dos 100 ids e a licença do dataset.
- [ ] **3. tool-eval-bench.** Fixar a versão. Conferir como ele envia effort e sampling ao Splash. Exportar os resultados em JSONL com os campos de tempo e de tokens.
- [ ] **4. Regras.** `scripts/decide.py` com as cinco regras e testes.
- [ ] **5. Filas 1 e 2.** Rodar os pilotos, escrever o tempo previsto neste plano e só então rodar as filas completas.
- [ ] **6. SWE-sweep.** Ler a licença de novo. Se ela permitir o uso, rodar a 3a e a 3b.
- [ ] **7. Entrega.** Os três itens da seção "Entrega", o `campaign.yaml` e o `build.py`.

**Depois, fora desta campanha:** [deepswe-pilot](../backlog.yaml) continua no backlog como teste de agente. O Terminal-Bench Science 0.1 tem o [dataset](https://huggingface.co/datasets/harborframework/terminal-bench-science) oficial ainda privado.
