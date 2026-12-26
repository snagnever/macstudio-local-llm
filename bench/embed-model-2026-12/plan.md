> Current status: see [campaign.yaml](campaign.yaml).

# Modelo de embedding rápido para a rota `embed` do rig — plano (2026-12-25)

**Pergunta:** qual modelo de embedding, em qual engine, substitui o nomic v1.5 na rota `embed` com boa busca em português,
inglês e código, sem deixar o driver diário mais lento?

**Primeiro candidato:** EmbeddingGemma 2 (só texto, Q8_0, 310 MB) no `llama-server` b11609, porta 8589.

**Autorização do usuário, em 25/12:** o teste, com os downloads e o tempo no rig. O LM Studio pode voltar se tiver desempenho
tão bom quanto o das outras opções, então ele entra no teste. As mudanças de serviço no rig continuam a exigir um sim à parte.

## Estado em 2026-12-25

- A rota `embed` do [roteador](../../tools/scripts/rig-router/config.yaml) aponta para o nomic v1.5 no LM Studio, porta
  1234. O LM Studio está parado, e a rota devolve erro 500. Ela não tem outro modelo de reserva.
- O arquivo do nomic (Q4_K_M, 84 MB) continua no rig, na pasta do LM Studio.
- O repositório não tem nenhuma medida de embedding. O [card do nomic](../../docs/models/nomic-embed-text-v1.5.md) diz isso.
- **Clientes:** não achei nenhum. O log do LM Studio, de 06/12 a 25/12, tem 5 chamadas de embedding, todas com textos de teste.
  O OpenCode só lista o nome do nomic. A busca nos projetos do MacBook e do rig não achou outro uso.
- **O que não consegui ver:** o log do roteador (exige `sudo`), aplicativos com configuração fora dessas pastas e outros
  aparelhos da tailnet.

## Engines instalados

Verificado no rig em 25/12, só com leitura: código, `--help` e textos do binário.

| Engine | `/v1/embeddings` | Modelos que aceita | Consequência |
|---|---|---|---|
| llama.cpp b11609 | sim, com `--embedding` | GGUF: nomic, ModernBERT, Qwen3, EmbeddingGemma 2 | roda os cinco modelos deste plano |
| oMLX 0.8.8 e 0.8.9 | sim | MLX: BERT, XLM-R, ModernBERT, Qwen3, EmbeddingGemma 2 | não tem o nomic; exige chave fora de `127.0.0.1` |
| mlx-serve 26.10.3 | sim | MLX: BERT, Gemma 3, Qwen3, EmbeddingGemma 2 ([documentação](https://github.com/ddalcu/mlx-serve/blob/main/docs/models.md), da versão atual) | recusa embedding em GGUF; não lista ModernBERT |
| LM Studio 0.4.24 | sim, na porta 1234 | GGUF (llama.cpp 2.37.0) e MLX (1.11.0) | a trava já o ignora e a rota já existe; não escolhe o pooling |
| Splash 1.8.2 | **não** | — | o servidor não tem essa rota |

O teste começa no llama.cpp por três motivos: roda todos os candidatos, aceita o arquivo do nomic que já está no rig, e a opção
`--embedding` limita o servidor a embeddings. Essa opção permite uma exceção exata na trava dos launchers.

## Candidatos

| | EmbeddingGemma 2 | Harrier v1 0.6B | Qwen3-Embedding 0.6B | Granite 311M r2 | nomic v1.5 (referência) |
|---|---|---|---|---|---|
| Criador | Google | Microsoft | Qwen | IBM | Nomic |
| Parâmetros | 270M (só texto) | 596M | 596M | 312M | 137M |
| Dimensões | 768 | 1024 | 1024 | 768 | 768 |
| Entrada máxima (tokens) | 8.192 | 32.768 | 32.768 | 32.768 | 2.048 |
| Licença | Apache 2.0 | MIT | Apache 2.0 | Apache 2.0 | Apache 2.0 |
| Idiomas | mais de 100 | 94, com português | mais de 100 | 52 com reforço, com português | inglês |
| Pooling | mean | last | last | cls | mean |
| Prefixo da pergunta | `task: search result \| query: ` | `Instruct: <tarefa>\nQuery: ` | `Instruct: <tarefa>\nQuery:` | nenhum | `search_query: ` |
| Prefixo do documento | `title: none \| text: ` | nenhum | nenhum | nenhum | `search_document: ` |
| GGUF do teste | [ggml-org](https://huggingface.co/ggml-org/embeddinggemma-2-GGUF) Q8_0 | [mradermacher](https://huggingface.co/mradermacher/harrier-oss-v1-0.6b-GGUF) Q8_0 | [Qwen](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF) Q8_0 | [mykor](https://huggingface.co/mykor/granite-embedding-311m-multilingual-r2-GGUF) Q8_0 | Q4_K_M, já no rig |
| Revisão do GGUF | `6ea3e3a309d1` | `d79decec1ab9` | `370f27d7550e` | `4413a1d4c63e` | não registrada |
| Disco | 310 MB | 639 MB | 639 MB | 347 MB | 84 MB |
| Peso para MLX | [bf16](https://huggingface.co/mlx-community/embeddinggemma-2-bf16), 1,49 GB com imagem e áudio | [original](https://huggingface.co/microsoft/harrier-oss-v1-0.6b), 1,19 GB | [bf16](https://huggingface.co/mlx-community/Qwen3-Embedding-0.6B-bf16), 1,19 GB | [original](https://huggingface.co/ibm-granite/granite-embedding-311m-multilingual-r2), 0,62 GB, só oMLX | — |

Busca em código no EmbeddingGemma 2 usa outro prefixo na pergunta: `task: code retrieval | query: `.

**Notas publicadas** ([resultados do MTEB](https://github.com/embeddings-benchmark/results), lidos em 25/12, pesos sem
quantização, nota principal de cada tarefa):

| | EmbeddingGemma 2 | Harrier 0.6B | Qwen3 0.6B | Granite 311M | nomic v1.5 |
|---|---:|---:|---:|---:|---:|
| Português: Belebele, média dos 3 pares | 0,934 | 0,936 | 0,939 | 0,910 | **0,606** |
| Inglês: média de SciFact, NFCorpus, FiQA e ArguAna | 0,535 | 0,566 | 0,560 | 0,497 | 0,486 |
| Código: CosQA | **0,513** | 0,398 | 0,365 | 0,354 | 0,261 |
| Código: CodeSearchNet | 0,908 | 0,886 | 0,910 | 0,869 | 0,806 |

- Os quatro candidatos passam o nomic com folga em português. O Belebele não separa um candidato do outro.
- O EmbeddingGemma 2 vem primeiro porque lidera no CosQA, iguala os outros em português e tem o menor download. O ponto fraco
  é o inglês do FiQA (0,323).
- O Granite é o único sem prefixo. Um cliente não consegue errar esse passo.

**Fora da lista:** jina v5 small e OpenEmbed (licença não comercial), DenseOn (treinado e medido em inglês, 512 tokens),
Granite 97M (abaixo do 311M nas quatro linhas da tabela), Harrier 27B e Qwen3-Embedding 8B (grandes demais ao lado do driver).

## Teste

O driver diário fica ligado o tempo todo. A trava só age quando um launcher inicia, então o teste não muda nenhum launcher. O
usuário não usa o driver durante as medidas. Um candidato roda por vez:

```bash
llama-server --embedding --host 127.0.0.1 --port 8589 --model <arquivo.gguf> --alias <nome> \
  --pooling <mean|last|cls> -c 8192 -b 8192 -ub 8192 --parallel 4 --kv-unified --cache-ram 0 --offline --no-ui
```

O contexto é 8.192 para todos (2.048 no nomic). Uma janela de 32K gasta memória sem necessidade. O `llama-server` recusa uma
entrada maior que `-ub`, por isso `-ub` tem o tamanho do contexto.

**Ajuste de 25/12, antes da medida de qualidade:** sem `--cache-ram 0`, o Harrier e o Qwen3 chegaram a 11 GB. O `llama-server`
guarda até 8 GB de prompts antigos na RAM, o que não serve para embeddings. Com a opção, o Qwen3 fica em 1,2 GB e a velocidade
não cai. Todos os modelos usam a mesma opção, e a medida de velocidade foi refeita.

1. **Conferência, por candidato.** Dimensão certa, norma 1, nenhum valor NaN. O vetor de um texto sozinho e o do mesmo texto
   em um lote têm cosseno ≥ 0,999. Uma entrada de 8.000 tokens responde (2.000 no nomic).
2. **Qualidade.** nDCG@10 por busca exata, com o prefixo de cada card:

   | Grupo | Dados | Perguntas | Documentos |
   |---|---|---:|---:|
   | Português | [Quati](https://huggingface.co/datasets/MTEB-BR/Quati), escrito por brasileiros: as passagens avaliadas e outras sorteadas | 50 | 5.000 |
   | Português | [NanoBEIR-pt](https://huggingface.co/datasets/hakari-bench/NanoBEIR-pt), traduzido: MSMARCO, NQ e SciFact | 150 | cerca de 13.000 |
   | Inglês | [NanoBEIR-en](https://huggingface.co/datasets/hakari-bench/NanoBEIR-en): os mesmos três | 150 | 12.997 |
   | Código | [CosQA](https://huggingface.co/datasets/mteb/cosqa) | 500 | 20.604 |

   A nota de português é a média de Quati e NanoBEIR-pt.
3. **Velocidade, driver parado.** 200 perguntas de até 32 tokens, uma por vez: p50 e p95. Lotes de 32 textos de cerca de 250
   tokens por 20 s: tokens/s.
4. **Memória.** `footprint` do processo depois do load e o pico depois dos lotes. Registrar também a memória wired e o swap.
5. **Efeito no driver**, só com os dois melhores que passaram nas etapas 1 a 4. Se um deles falhar aqui, entra o próximo. Um
   prompt novo de 8K tokens e 512 tokens de resposta na porta 8585, 8 repetições por condição, em ordem alternada: (A) sem
   embedding, (B) embedding carregado e parado, (C) 2 perguntas por segundo, (D) indexação em lote sem pausa. Medir tokens/s,
   primeiro token e a latência das perguntas em C.
6. **Outros engines**, só com o vencedor. Repetir 1 a 5 no LM Studio, com o mesmo GGUF, e no mlx-serve 26.10.3 (oMLX 0.8.9 se o
   vencedor for o Granite). O LM Studio não informa os tokens, então a comparação entre engines usa textos por segundo.

Um script em `scripts/`, só com a biblioteca padrão e o `numpy` do ambiente do oMLX, faz as medidas. O MacBook converte os
dados para JSONL. Cada registro em `results/` tem `wall_start`, `wall_end` e `prompt_tokens`. Os textos ficam fora do git.

## Regra de decisão

Os limites são propostas minhas, fixadas antes do teste. O rig não tem medida anterior de embedding. Um candidato passa se
cumprir **todos**:

| Item | Limite |
|---|---|
| Português contra o nomic | o intervalo de 95% da diferença (bootstrap pareado por pergunta) fica acima de 0 |
| Inglês e código contra o nomic | o limite inferior do intervalo fica acima de −0,02 |
| Latência de uma pergunta, driver parado | p95 ≤ 50 ms |
| Latência de uma pergunta, driver gerando | p95 ≤ 200 ms |
| Lote | ≥ 5.000 tokens/s |
| Memória do processo, no pico | ≤ 2 GB |
| Driver com embedding parado (B) | perda de decode ≤ 3% |
| Driver com 2 perguntas por segundo (C) | perda de decode ≤ 5% e primeiro token ≤ 10% mais lento |

- **Vencedor:** a maior média dos três grupos (português, inglês, código). Se o intervalo da diferença entre os dois primeiros
  inclui 0, vence o de maior velocidade em lote.
- **Indexação (D):** não elimina ninguém. Se a perda de decode passar de 30%, a regra de uso será indexar só com o driver
  parado.
- **Engine:** fica o llama.cpp, com duas exceções. O mlx-serve ou o oMLX vence se passar em tudo e tiver pelo menos 1,5 vez a
  velocidade em lote. O **LM Studio** vence se empatar com o melhor engine, porque ele já tem a rota e a exceção na trava.
- **Empate do LM Studio:** passa em tudo, tem pelo menos 90% da velocidade em lote, o p95 é no máximo 10% ou 2 ms pior, e a média
  de nDCG@10 fica a menos de 0,01. A memória dele conta todos os processos do aplicativo.
- **Ninguém passa:** o nomic volta no `llama-server`, com o arquivo que já está no rig.

O resumo dá o intervalo de cada diferença e o número de comparações, como pede o [AGENTS.md](../../AGENTS.md).

## Regra de parada

- **Parar um candidato:** falha na conferência depois de duas tentativas, ou memória acima de 4 GB.
- **Parar tudo:** o swap cresce mais de 1 GB, o driver dá erro ou cai, ou o tempo total no rig passa de 3 horas.
- Parar encerra só o servidor de embedding que o teste iniciou, pelo número do processo.

## Segundo teste: EmbeddingGemma 2 no Neural Engine

**Autorização do usuário, em 25/12:** "rode um teste da neural engine", com 1,00 GB de download e o driver reservado para as
medidas. **Pergunta:** o Neural Engine indexa ao lado do driver sem deixá-lo mais lento? No `llama-server`, a indexação em lote
tira 48% do decode do driver.

**Pacote:** [junmo-k/embeddinggemma-2-ane](https://huggingface.co/junmo-k/embeddinggemma-2-ane), revisão `97558c0a567b`, Core ML
em fp16, só a parte de texto (0,69 GB). Cada tamanho de entrada é uma função do pacote, de 64 a 8.192 tokens. O braço
`gemma2@ane` usa um servidor de teste nosso, em `scripts/`, na porta 8589. Ele carrega ao iniciar as funções de até 512 tokens, que
bastam para a medida de velocidade, e carrega as maiores quando um texto precisa delas.

**Regra, escrita em 25/12 antes de qualquer medida. Ela não muda depois.**

| # | Item | Limite |
|---|---|---|
| 1 | Load | o self-test do pacote passa em cada função usada, com cosseno ≥ 0,999. Se falhar, o teste para. O modelo não é consertado |
| 2 | Qualidade contra o `gemma2@llama` | o limite inferior do intervalo de 95% da diferença da média de nDCG@10 fica acima de −0,02 |
| 3 | Velocidade, driver parado | p95 de uma pergunta ≤ 50 ms e lote ≥ 5.000 tokens/s |
| 4 | Memória | ≤ 2 GB, com a soma do footprint e da parte `(neural)`. O resumo dá as duas partes, no pico e depois de parado |
| 5 | Driver, mediana de 8 repetições | embedding parado: perda de decode ≤ 3%. Com 2 perguntas por segundo: perda de decode ≤ 5%, primeiro token ≤ 10% mais lento e p95 de uma pergunta ≤ 200 ms |
| 6 | Driver com lote sem pausa | perda de decode ≤ 5% e primeiro token ≤ 10% mais lento |

- **"Indexar ao lado do driver":** passam os itens 1, 2, 4 e 6, e o lote ao lado do driver faz ≥ 5.000 tokens/s.
- **"Trocar o `llama-server`":** passam todos os itens, e o lote com o driver parado tem pelo menos 1,5 vez a velocidade do
  `llama-server`, medida no mesmo período.
- Os dois vereditos exigem um servidor mantido por nós. Por isso, a decisão é do usuário.
- O item 4 vale para a etapa `speed`, como nos outros braços. A memória com todas as funções carregadas entra no resumo como
  informação.
- **Parar:** o self-test falha, o swap cresce mais de 1 GB, o driver dá erro, ou as medidas passam de 90 minutos no rig, sem contar
  a compilação do modelo.

## Downloads e disco

| Etapa | Tamanho |
|---|---:|
| Quatro GGUF em Q8_0 | 1,94 GB |
| Peso MLX, só do vencedor | até 1,49 GB |
| Dados de teste | menos de 0,1 GB |
| **Total** | **até 3,5 GB** |

O rig tem 1,0 TB livre. Depois da decisão, os pesos que perderam podem sair, com o sim do usuário.

## Colocar em serviço

Um pull request separado, depois do resultado:

1. **Pesos.** O arquivo do vencedor vai para `~/rig-drivers/embed/weights/`, com uma linha no `manifest.tsv` e a mesma proteção
   dos outros.
2. **Launcher.** `serve-embed.sh`, com a porta, o modelo e o pooling fixos. Ele confere a porta e a versão do engine. Ele não
   chama `refuse_second_model`, porque precisa iniciar com um driver ligado.
3. **Trava.** `refuse_second_model`, em [lib.sh](../../tools/scripts/rig-drivers/lib.sh), passa a ignorar só este comando:

   ```text
   ^[0-9]+ [^ ]*/llama-server --embedding --host 127\.0\.0\.1 --port 8589( |$)
   ```

   Testei o padrão com cinco linhas: ele ignora o servidor certo e mantém a recusa para outra porta, para um `llama-server`
   sem `--embedding` e para o oMLX. O pull request leva esses casos para `tools/tests/test_rig_drivers.py`. Se vencer outro
   engine, a exceção precisa do caminho exato do modelo, porque ele não tem uma opção como `--embedding`.
4. **Endereço e porta.** `127.0.0.1:8589`. O roteador roda no mesmo Mac, e os clientes da tailnet entram pela porta 4000. A 8589
   estava livre em 25/12 e não aparece no repositório.
5. **Início depois de um reboot.** Um LaunchAgent do usuário `vitor`, com `RunAtLoad` e `KeepAlive`, sem `sudo`. O rig faz login
   automático de `vitor`, o FileVault está desligado e o Mac religa depois de uma queda de energia. Testar com um reboot,
   combinado com o usuário.
6. **Roteador.** `embed` passa para `http://127.0.0.1:8589/v1` com o nome do novo modelo, em `config.yaml`, no README e nos
   testes. O usuário roda `sudo bash install.sh`. O LiteLLM recusa o parâmetro `dimensions` para este nome, e o
   `llama-server` não o trata: um cliente que quer vetores menores corta e normaliza por conta própria.
7. **Índices.** Todo índice feito com o nomic perde a validade. **O EmbeddingGemma 2 e o Granite também têm 768 dimensões, então
   um índice antigo não dá erro: ele só devolve resultados ruins.** Cada cliente apaga o índice e indexa de novo com os
   prefixos do novo modelo. O servidor não põe os prefixos.
8. **Benchmarks.** O serviço ocupa memória e GPU. Toda campanha o desliga antes de medir (`launchctl bootout`) e o religa depois.
9. **Documentos.** Card novo em `docs/models/`, mudança de status no card do nomic e a porta 8589 no README dos launchers.

**Voltar atrás:** `sudo bash install.sh rollback` no roteador e `launchctl bootout` no serviço.

## Decisões do usuário

1. Qual engine e modelo entram em serviço, depois do resultado.
2. Que uso a rota terá (notas em português, documentos, código)? Sem resposta, os três grupos têm o mesmo peso.
3. Quer o nomic no `llama-server` até o teste acabar? Não exige download nem indexar de novo, mas exige os passos 2 a 6 acima.
