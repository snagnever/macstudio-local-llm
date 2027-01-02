> Current status: see [campaign.yaml](campaign.yaml).

# Modelos e Engines para usar as Neural Engine ao invés de GPU: plano (2026-12-26)

**Pergunta:** quais modelos pequenos e quais engines fazem trabalho útil no Neural Engine do rig, sem perda mensurável no driver diário?

**Por que:** o driver usa a GPU. O `llama-server` na GPU tira 48% do decode do driver durante a indexação em lote. O mesmo modelo no
Neural Engine não tirou nada mensurável. **A vantagem é deixar a GPU livre para o driver, não a velocidade.**

**Situação:** só o embedding foi medido por nós, com um servidor de teste próprio, em [embed-model-2026-12](../embed-model-2026-12/results/summary.md).
Nada mais foi baixado, instalado ou medido. O rig tem o macOS 26.7.5.

## Usos e engines

Requisitos lidos em 26/12 nos repositórios e na documentação dos projetos.

| Uso | Engine | Modelos | Servidor HTTP | macOS mínimo | Roda no rig hoje? |
|---|---|---|---|---:|---|
| Embedding | [ANERun](https://github.com/junmo-kim/ANERun) v0.3.7 | EmbeddingGemma 2 e outros três | Sim, `/v1/embeddings` | 15 | Sim |
| Embedding | [LiteRT-LM](https://developers.google.com/edge/litert/next/litert_lm_npu) 0.21.0 | EmbeddingGemma 2 | Sim, `/v1/embeddings` | 27 | Não |
| Transcrição | [WhisperKit](https://github.com/argmaxinc/argmax-oss-swift) 1.2.0 | Whisper, de tiny a large-v3-turbo | Sim, `/v1/audio/transcriptions`, compilado do código | 14 | Sim |
| Transcrição, síntese de voz, identificação de quem fala, detecção de fala | [FluidAudio](https://github.com/FluidInference/FluidAudio) 0.18.8 | Parakeet, Kokoro, Silero e outros | Não. É uma biblioteca Swift; o [Banter](https://github.com/arvindvenkataramani/banter) tem dois servidores sobre ela | 14 | Sim |
| Decisão: escolher uma opção, sim ou não, nota | [embeddinggemma-typed-decisions-coreml](https://github.com/mikolaj92/embeddinggemma-typed-decisions-coreml) | EmbeddingGemma 2 ajustado | Sim, servidor próprio | 15 | Sim |
| Decisão | [ANERun](https://github.com/junmo-kim/ANERun) v0.3.7 | GLiDE, Valen-4B, Elephant-1 e outros | Sim, `/v1/decisions` | 27 | Não |
| Texto | [ANEMLL](https://github.com/Anemll/Anemll) 0.3.5 beta | Gemma 3 270M e 1B, Llama 3.2 1B | Só um projeto de terceiro, sem push desde janeiro | 15 | Sim, sem servidor mantido |
| Texto, imagem e áudio | [LiteRT-LM](https://developers.google.com/edge/litert/next/litert_lm_npu) 0.21.0 | Gemma 4 E2B; só o decoder de texto e o drafter usam o Neural Engine | Sim | 27 | Não |

- **"Roda no rig" vem do requisito de macOS**, não de um teste.
- **Velocidade de texto:** o model card do Gemma 4 E2B dá 54,8 tokens/s no Neural Engine de um M4 Pro e 160,2 na GPU de um M4 Max. Os chips são diferentes.
- **Uma fila só:** segundo o autor do ANERun, o Neural Engine executa uma chamada por vez. Uma indexação em lote pode atrasar uma
  transcrição simultânea. Dois serviços juntos precisam de uma medida própria.
- **Uso da CPU:** em um M1 com outro modelo, duas threads de CPU ao lado reduziram o embedding no Neural Engine de 236 para 79 textos/s
  ([dev.to](https://dev.to/aakashpawar1999/running-an-embedding-model-on-apples-neural-engine-from-rust-3obd)).

## Frentes

| # | Frente | Situação | O que falta |
|---|---|---|---|
| 1 | Embedding com o ANERun | Plano e limites prontos, abaixo | Sim do usuário e fila do rig livre |
| 2 | Transcrição, com WhisperKit ou FluidAudio | Ideia `speech-neural-engine` do [backlog](../backlog.yaml) | O usuário confirmar o uso; plano com limites |
| 3 | Decisões curtas, como escolher o modelo que recebe um pedido | Ideia `short-decisions-neural-engine` do backlog | Tarefa definida; teste de qualidade; plano com limites |
| 4 | Texto com um modelo pequeno | Ideia `gemma4-e2b-neural-engine` do backlog, ampliada em 01/01/2027: Gemma 4 E2B na CPU e modelo da Apple com o apfel, no macOS 26. O Gemma 4 E2B no Neural Engine espera o macOS 27 | Plano com limites; decisão do usuário sobre o macOS 27 só para o Neural Engine |

**Só a frente 1 roda nesta campanha.** A campanha fecha com o veredito do ANERun. As frentes 2 a 4 são ideias do backlog, por decisão do usuário em 26/12.

A aprovação de uma frente não vale para as outras. Cada frente nova recebe os seus limites antes da primeira medida.

## Busca na web e alternativas de embedding

Busca feita em 26/12 com o sharp-search e o `gh`. **A recomendação não muda enquanto o rig usa o macOS 26.**

**Uso do ANERun por terceiros:** pouco. O binário v0.3.7 tem 13 downloads no GitHub. O nome antigo do projeto é ANEEmbed. Não achei relato de
falha nem medida no M4 Max. Um [vídeo no TikTok](https://www.tiktok.com/@install.worthy/video/7709289138461216013) diz que um chatbot local ao lado do
ANEEmbed manteve 36 palavras/s, em vez de cair para 17. Só li o resumo do buscador, que não traz máquina nem método.

**Versão do macOS:** o autor mediu o M4 e o M5 Ultra no macOS 27 e o M5 Max no 26.7
([PERFORMANCE.md](https://github.com/junmo-kim/ANERun/blob/v0.3.7/docs/PERFORMANCE.md)). O nosso servidor de teste já rodou o mesmo pacote no M4 Max com o macOS 26.

| Servidor | Modelo | Situação em 26/12 | Serve para o rig? |
|---|---|---|---|
| [LiteRT-LM](https://developers.google.com/edge/litert/next/litert_lm_npu), do Google | EmbeddingGemma 2 inteiro no Neural Engine, em `/v1/embeddings` | 7.276 estrelas, versão 0.21.0 de 17/12, código alterado em 26/12. O arquivo do modelo é de 10/12 e exige pacotes nightly | **Não hoje: exige o macOS 27** |
| [haiku-rag-macos](https://github.com/tolgaerdonmez/haiku-rag-macos) | jina-embeddings-v5-omni-nano | macOS 15, 0 estrelas, sem commit desde 04/11 | Não: outro modelo, o que obriga a refazer os índices |
| [embed-ane](https://github.com/Maolon/embed-ane) | WeMM-Embedding-2B | 1 estrela, sem commit desde 07/10 | Não: 1,5 s por texto no M1 Pro e limite de 507 tokens |
| [Embedding-ANE](https://github.com/PUT-Request/Embedding-ANE) | EmbeddingGemma 300M | 0 estrelas, último commit em 23/12 | Não: modelo anterior e licença restritiva |
| [anemll-embeddings](https://github.com/Anemll/anemll-embeddings) | EmbeddingGemma 2 | 8 estrelas, sem commit desde 09/10 | Não: exige o macOS 27 e só tem um servidor de demonstração |

**Se o rig passar para o macOS 27, o LiteRT-LM entra na comparação antes de qualquer decisão pelo ANERun.** Pontos a conferir nesse caso:

- Não achei medida do EmbeddingGemma 2 dele no Neural Engine de um Mac.
- O transformer do arquivo para CPU e GPU usa int4. Se o arquivo do Neural Engine também usar, os índices podem não ser compatíveis com os do `llama-server`.
- O `serve` compila de novo a cada início, cerca de 21 s com o Gemma 4 E2B ([issue 5217](https://github.com/google-ai-edge/LiteRT-LM/issues/5217)).
- O endereço padrão é `0.0.0.0`, aberto para a rede local.

A atualização do macOS é uma decisão à parte, porque cada driver precisa de um teste novo depois dela.

## Frente 1: ANERun como servidor de embedding

**Pergunta:** o ANERun v0.3.7 serve o EmbeddingGemma 2 no Neural Engine com a qualidade e a velocidade do servidor de teste da
campanha [embed-model-2026-12](../embed-model-2026-12/results/summary.md), sem perda mensurável no driver diário?

**Por que testar:** o `llama-server` tira 48% do decode do driver durante a indexação em lote. O Neural Engine não tirou nada
mensurável. Faltava um servidor que não fosse nosso, e o ANERun é esse servidor.

**Nada foi baixado, instalado ou medido.** O teste exige o sim do usuário no chat. Os números do ANERun nesta página são do autor.

### O que o código diz

Lido na tag [v0.3.7](https://github.com/junmo-kim/ANERun/tree/v0.3.7), commit `ce9f2adb`, em 26/12.

| Tema | Resposta | Fonte |
|---|---|---|
| Modelo | O mesmo pacote Core ML do nosso teste: `junmo-k/embeddinggemma-2-ane` @ `97558c0a567b`. O binário fixa essa revisão e o SHA-256 do manifesto | [ModelStore.swift:28](https://github.com/junmo-kim/ANERun/blob/v0.3.7/Sources/EmbedCore/Store/ModelStore.swift#L28) |
| Cópia do rig | Não basta. O manifesto é idêntico, mas faltam os arquivos de imagem (309 MB), e o ANERun recusa um pacote incompleto | [ModelStore.swift:358](https://github.com/junmo-kim/ANERun/blob/v0.3.7/Sources/EmbedCore/Store/ModelStore.swift#L358) |
| Pasta | `~/Library/Application Support/ANEEmbed`, ou a de `--data-dir`. O macOS guarda à parte a compilação para o Neural Engine | [README](https://github.com/junmo-kim/ANERun/blob/v0.3.7/README.md#configuration) |
| API | Lotes de até 2.048 textos, `float` e `base64`, `dimensions` 768, 512, 256 e 128, contagem de tokens em `usage` | [HTTP-API.md](https://github.com/junmo-kim/ANERun/blob/v0.3.7/docs/HTTP-API.md#embeddings) |
| Texto longo | **O padrão corta em 2.048 tokens e responde 200**, com `"truncated": true` no item. `truncate: false` devolve o erro 400. `--max-tokens 8192` aumenta o limite | [OpenAIEmbeddings.swift:132](https://github.com/junmo-kim/ANERun/blob/v0.3.7/Sources/EmbedCore/API/OpenAIEmbeddings.swift#L132) |
| Prefixos | O servidor só os escreve se o cliente manda `input_type` (`query` ou `document`). Sem o campo, o cliente escreve, como no `llama-server`. Não há prefixo para busca em código | [Vectors.swift:99](https://github.com/junmo-kim/ANERun/blob/v0.3.7/Sources/EmbedCore/Support/Vectors.swift#L99) |
| Neural Engine | O código pede `cpuAndNeuralEngine`, o que exclui a GPU. Um self-test por função roda em cada início, e uma função que falha não atende | [CoreMLRuntime.swift:186](https://github.com/junmo-kim/ANERun/blob/v0.3.7/Sources/EmbedCore/Runtime/CoreMLRuntime.swift#L186) |
| Memória | No limite de 2.048 tokens: 5,25 GB do Neural Engine por cerca de 60 s no início, 0 em repouso, 3,1 GB logo após uma mistura com textos longos e imagens. O processo tem pico de 1,4 GB na carga. Com 8.192 tokens: 9 a 13 GB no início | [PERFORMANCE.md](https://github.com/junmo-kim/ANERun/blob/v0.3.7/docs/PERFORMANCE.md#memory) |
| Instalação | Binário de 1,4 MB no GitHub, ou Homebrew. macOS 15 ou mais novo, sem Xcode e sem `sudo`. O rig tem o Homebrew em `/opt/homebrew`, mas o teste usa o binário do GitHub, com o SHA-256 conferido | [README](https://github.com/junmo-kim/ANERun/blob/v0.3.7/README.md#install) |
| Assinatura | Ad hoc: sem conta de desenvolvedor e sem notarização da Apple. O GitHub Actions compila e publica o SHA-256 | [package-rc.sh:11](https://github.com/junmo-kim/ANERun/blob/v0.3.7/scripts/package-rc.sh#L11) |
| Rede | Só `models install` acessa a internet (Hugging Face). Sem telemetria e sem atualização automática. O CI recusa API de rede fora de dois arquivos | [SECURITY.md](https://github.com/junmo-kim/ANERun/blob/v0.3.7/SECURITY.md) |
| Endereço | `127.0.0.1:18180`, sem chave. `--host` e `--port` mudam. O README tem um exemplo de LaunchAgent | [README](https://github.com/junmo-kim/ANERun/blob/v0.3.7/README.md#running-as-a-service) |
| Log | Vai para o stderr. As linhas que li não têm o texto dos pedidos | [Router.swift:37](https://github.com/junmo-kim/ANERun/blob/v0.3.7/Sources/EmbedCore/API/Router.swift#L37) |

**Risco do projeto.** Um autor, 72 commits, 11 estrelas, criado em 14/11/2026, licença MIT. Seis versões entre 28/11 e 11/12, e nenhum commit
depois disso até 26/12. Nenhuma issue foi aberta, o que indica pouco uso por terceiros. O autor mediu em M4, M5 Max e M5 Ultra. **Ninguém
publicou um resultado no M4 Max.**

**Se o projeto parar:** a versão instalada continua a funcionar, porque não depende de rede. O perigo é uma atualização do macOS,
que obriga a compilar de novo e pode fazer o self-test falhar. Nesse caso, o `llama-server` assume sem refazer os índices:
os vetores dos dois têm cosseno mínimo de 0,99982 em 50 textos.

**Geração de texto:** o ANERun não gera texto. Os outros modelos dele escolhem entre respostas prontas e exigem o macOS 27. Ele não
serve para a ideia `gemma4-e2b-neural-engine`.

### Comparação com o serviço atual

| | EmbeddingGemma 2 Q8_0, `llama-server` b11609 | O mesmo modelo no Neural Engine, servidor de teste nosso |
|---|---:|---:|
| nDCG@10 | 0,610 | 0,606 |
| p95 de uma pergunta, driver parado / gerando | 9,9 / 77 ms | 4,3 / 13 ms |
| Lote, driver parado | 88,6 textos/s | 68,6 textos/s |
| Lote, ao lado do driver | 44,5 textos/s | 68,8 textos/s |
| Decode do driver, 2 perguntas por segundo | ×0,965 | ×0,991 |
| Decode do driver, lote sem pausa | **×0,522** | **×1,005** |
| Início depois de atualizar o macOS | menos de 1 s | minutos, para compilar |
| Texto acima do limite | erro | no ANERun, corte com resposta 200 |

- **Perguntas avulsas:** os dois servem. O `llama-server` fica, porque é maduro e já está pronto para instalar.
- **Indexar com o driver parado:** `llama-server`, 1,3 vez mais rápido.
- **Indexar com o driver em uso:** Neural Engine. É o único caso que justifica o ANERun.

### Configuração do teste

- **Braços:** `gemma2@anerun`, com `--max-tokens 2048`, é o candidato a serviço. `gemma2@anerun-8k`, com `--max-tokens 8192`, serve só para
  a conferência e a qualidade, para ler os mesmos textos que os outros braços leram.
- **Todo pedido leva `truncate: false`.** Um texto longo dá erro em vez de um vetor cortado.
- **Porta 8589, em `127.0.0.1`**, a mesma dos outros braços. O serviço de embedding fica desligado durante o teste.
- **Scripts:** `embed_bench.py` e `cosine.py` nasceram em `embed-model-2026-12`. Como uma segunda campanha vai usá-los, eles passam para
  `tools/`, com testes, no mesmo pull request ([regra](../../AGENTS.md#campaigns-are-self-contained)). Os braços ficam nesta campanha. Os dados
  já estão no rig. A mudança, feita e gravada em commit antes do primeiro load, inclui:
  - `embed_bench.py`: os dois braços, `truncate: false` e a leitura da memória do Neural Engine;
  - `embed_bench.py`: um passo `mixed`, com 2 perguntas por segundo durante um lote no mesmo servidor, por 30 s;
  - `cosine.py`: a opção da pasta de resultados.

### Etapas

| # | Etapa | Driver | Tempo |
|---|---|---|---:|
| 1 | Baixar, conferir o SHA-256, instalar com `--max-tokens 8192` e compilar | tanto faz | cerca de 15 min |
| 2 | `check` e `quality` no `gemma2@anerun-8k` | parado | 10 min |
| 3 | `cosine` contra o `gemma2@llama` | parado | 1 min |
| 4 | `speed` duas vezes no `gemma2@anerun` e uma no `gemma2@llama`; `mixed` | parado | 6 min |
| 5 | `driver` no `gemma2@anerun`: 8 repetições de sem servidor, parado, 2 perguntas por segundo e lote | em uso pelo teste | 9 min |

Os tempos das etapas 2 a 5 vêm dos registros da campanha anterior. O da etapa 1 é uma estimativa: lá, as nove maiores funções levaram
11 minutos. **Reservar o rig por 1 hora.** O driver precisa estar ligado e sem outro uso na etapa 5.

### Limites

Escritos em 26/12, antes de qualquer medida. Eles não mudam depois.

| # | Item | Limite | Referência |
|---|---|---|---|
| 1 | Início | `/health` responde `ok`, não `degraded`: todas as funções passam no self-test, com cosseno ≥ 0,999 | 0,99997 |
| 2 | Uso do Neural Engine, durante o lote | `footprint -w` mostra memória `(neural)` wired acima de 0 e nenhuma memória `IOAccelerator` | 579 MB |
| 3 | nDCG@10 médio | limite inferior do intervalo de 95% da diferença acima de −0,02, contra `gemma2@ane` e contra `gemma2@llama` | 0,606 e 0,610 |
| 4 | Vetores contra o `llama-server` | cosseno mínimo ≥ 0,999 em 50 textos | 0,99982 |
| 5 | p95 de uma pergunta, driver parado | ≤ 10 ms | 4,3 ms; `llama-server` 9,9 ms |
| 6 | Lote, driver parado | ≥ 62 textos/s, 90% do servidor de teste | 68,6 |
| 7 | p95 de uma pergunta durante um lote no mesmo servidor | ≤ 200 ms | não medido |
| 8 | Memória em uso, depois do lote | footprint + Neural Engine wired ≤ 2 GB | 1,0 GB |
| 9 | Memória no pico do início | footprint + Neural Engine ≤ 8 GB | 6,7 GB, soma dos valores do autor |
| 10 | Driver, embedding parado | perda de decode ≤ 3% | nenhuma |
| 11 | Driver, 2 perguntas por segundo | perda de decode ≤ 5%, primeiro token ≤ 10% mais lento, p95 de uma pergunta ≤ 50 ms | 0,9%, sem mudança, 13 ms |
| 12 | Driver, lote sem pausa | perda de decode ≤ 5%, primeiro token ≤ 10% mais lento, lote ≥ 62 textos/s | nenhuma, 0,1%, 68,8 |

**O limite de memória mudou.** A campanha anterior limitava o pico a 2 GB. O ANERun passa disso no início por projeto, porque carrega as
funções de imagem e testa todas. Por isso, este plano limita o uso normal a 2 GB (item 8) e o pico do início a 8 GB (item 9).

Os limites do driver comparam a mediana das razões de 8 repetições, como na campanha anterior.

### Decisão

- **Passa em tudo:** proponho o ANERun como segundo serviço, só para indexar com o driver em uso, com nome e porta próprios. O
  `llama-server` continua em `embed`. O usuário decide, em outro pull request.
- **Falha só no item 8 ou 9:** uma medida de `speed` com `--max-tokens 512`, só como informação. O veredito continua "não passa".
- **Falha em outro item:** fica o `llama-server` sozinho, com a regra atual de indexar com o driver parado.

**Parar na hora:** self-test com falha, swap 1 GB maior, erro ou queda do driver, SHA-256 diferente, ou 90 minutos de rig. Parar encerra só o
servidor que o teste iniciou, pelo número do processo.

### Downloads

| Arquivo | Origem | Tamanho |
|---|---|---:|
| `anerun-v0.3.7-macos-arm64.tar.gz`, SHA-256 `1f9ad95e6313fad934f8e6e214697c97bc6b7bd2816d922198faee6d54f42daf` | [release v0.3.7](https://github.com/junmo-kim/ANERun/releases/tag/v0.3.7) | 1,4 MB |
| Pacote completo do modelo, baixado e conferido por `anerun models install` | [junmo-k/embeddinggemma-2-ane](https://huggingface.co/junmo-k/embeddinggemma-2-ane) @ `97558c0a567b` | 1,00 GB |

Tudo fica em `~/.cache/local-llms/embed-anerun-2026-12/`, com `--data-dir`. Com a cópia compilada, são cerca de 1,7 GB (estimativa). O rig tem
1,0 TB livre. Baixar só os 309 MB que faltam é possível, mas exige montar o pacote à mão, e o ANERun copia tudo de qualquer modo.

### Execução

- **Quem executa:** uma [sessão do app do Claude na conexão SSH `macstudio`](../../AGENTS.md#long-work-on-the-rig-a-desktop-session-on-the-rig-not-a-headless-agent).
- **Antes da primeira fila:** `rig hold embed-anerun-2026-12`, que para o driver e trava o painel. As etapas 2 a 4 rodam assim.
- **Etapa 5:** ela precisa do driver, e o `rig load` recusa durante o hold. O script da campanha inicia o driver com o launcher do slot 1/c e o encerra no fim. Isso ainda não foi testado.
- **`--live-text`:** não, porque a campanha mede velocidade.
- **Depois de `rig pause --now`:** a etapa interrompida roda de novo, do início. A maior perda é de cerca de 10 min.
- **Depois da última etapa, com qualquer resultado:** `rig release embed-anerun-2026-12`, `~/rig-drivers/embed-service.sh` (sem argumento, liga o serviço) e `rig load flashnext-concise`.
- **Os scripts não existem.** A lista está em "Configuração do teste".

### Antes de começar

1. O usuário diz sim no chat aos downloads, à execução do binário e a 1 hora de rig.
2. A fila de `nemochonk-omlx089-2026-12` terminou. Feito em 26/12.
3. O serviço de embedding está desligado com `embed-service.sh stop`. Ele está instalado e no ar na porta 8589 (lido em 26/12), então o
   teste o para antes e o religa no fim.
