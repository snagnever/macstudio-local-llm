# Stacks do rig: o que mudou entre 14/11 e 04/12/2026, e os modelos novos que cabem no rig

**O Splash teve sete releases na janela (1.7.0 a 1.7.6), e a Qwen publicou o primeiro peso do Qwen4.** O rig ainda roda o Splash 1.6.1 na porta 8585. A 1.7.1 e a 1.7.2 reusam o estado do system prompt e das tools entre conversas, o que deve encurtar o primeiro token dos subagentes do Claude Code. A 1.7.6 (04/12) traz o **Qwen4-35B-A3B**, da mesma arquitetura do Flash-Next. Desde a 1.7.2 o Splash também serve o **Inkling-2-Mini**, um MoE novo da Thinking Machines. **Nenhuma release traz número medido num M4 Max**, e a 1.7.4 diz que M3 e M4 não foram testados como servidor. O GLM-5.5 continua sem pesos. O [Adendo de 06/12](#adendo-de-0612) registra o Splash 1.7.7, que fecha a #947 e passa a ser a versão do teste 1.

**Procedência.** Buscas de 04/12 pela API do GitHub (`gh api`), pela API do Hugging Face, pelo PyPI, pelo npm, pelo changelog do LM Studio e pelo r/LocalLLaMA. Cinco subagentes leram as releases. A nota conferiu à mão: os repos e datas dos modelos no HF, o texto da 1.7.6 sobre o Qwen4, as issues #862, #898 e #947 do Splash e o regex `DONE` do repo. A linha de base é [`rig-stack-updates-20261114.md`](rig-stack-updates-20261114.md) e as campanhas [swift-uncensored](../bench/swift-uncensored-2026-11/plan.md) e [harness-delivery](../bench/harness-delivery-2026-11/results/summary.md). O estado do rig vem de SSH em 04/12: macOS 26.6.2, Splash 1.6.1 no ar, 517 GiB livres no disco. As marcas seguem as notas anteriores: **fabricante** é o autor do modelo, **terceiro** cobre release, issue, PR, card no HF e Reddit, e **medido-no-rig** vem das campanhas deste repo. Nenhum teste rodou para esta nota.

## Resumo por stack

| Stack | No rig em 04/12 | Último em 04/12 | Impacto no rig |
|---|---|---|---|
| Splash | **1.6.1** na porta 8585 | **1.7.6** (04/12) | Reuso de cache entre conversas, fixes de tool call, Qwen4 e Inkling 2 (testes 1 a 3) |
| mlx-serve | 26.10.3 (rollback) | **26.12.1** (04/12); 26.11.4 (27/11) | Fixes para o Claude Code; a 26.12.1 usa o MLX 0.33 não lançado (teste 7) |
| oMLX | 0.7.2 | **0.8.5** (04/12) | Fecha a #4561; Qwen4 e Inkling 2; nenhum número de M4 Max |
| MTPLX | 2.12.2 | 2.13.3 (24/11) | Follow-up do Flash-Next sem reler a conversa; continua fora do plano |
| Strata | 0.2.13 (rejeitado em 14/11) | 0.2.25 (03/12) | Nada muda o veredito |
| llama.cpp | b11569, b11609 | **v1.1.1** (04/12, b12977) | Fixes de qwen4exp; flags de spec mudaram; #30726 fechada sem fix |
| MLX core e mlx-lm | — | MLX 0.32.5 (25/11); mlx-lm 0.32.2 | O mlx-lm ainda não tem release com `qwen4_exp` |
| Ollama | não instalado | 0.40.21 (04/12) | Qwen4-35B-A3B; Flash-Next só pelo runner MLX, com vazamento aberto |
| LM Studio | — | 0.4.29 (25/11) | Usa o Splash no Mac para modelos compatíveis |
| Modelos Qwen | Flash-Next `812d96e`, 27B `3756181` | sem commit desde 07/11; **Qwen4-35B-A3B** (03/12) | Modelo novo para testar (teste 2) |
| Packs da campanha | Swift 1.5 GGUF `0142554` | sem mudança; GSQ-RCO ganhou `IQ3_S_G8` (16/11) | Nenhum |
| Claude Code | 2.1.292 (rig), 2.1.302 (MacBook) | **2.1.336** (03/12) | Timeout de stream e reenvios silenciosos contra servidor local (teste 4) |
| Outros harnesses | OpenCode 2.3.0, `dsh` 0.1.0-rc.6, Pi 0.85.1 (rig, SSH em 06/12) | OpenCode **2.4.4**, `dsh` 0.2.2-rc.5, Pi **1.8.0**, Hermes 0.23.6, Codex 0.174.0 | Mudam a forma dos requests; rebase antes da próxima campanha (teste 4) |
| macOS | 26.6.2 | sem conferir | — |

## Splash 1.7.0 a 1.7.6

Fontes: as releases no GitHub e os arquivos `docs/release-notes/<ver>.md`. Todos os números são **terceiro**. Nenhum é de M4 Max. A `main` é igual à tag 1.7.6. O README mantém o mínimo: M3 ou superior e macOS 26.4. O `/status` continua no schema 8.

**Itens que tocam o uso do rig:**

- **1.7.0:** árvores de draft de até 16 linhas por lane, verificadas num forward. O estado recorrente em cache fica em INT8, cerca de 3× menor. O decode continua enquanto o KV vai para o SSD. A API Messages passa a ler os campos de sampling e devolve 400 para valores inválidos; a 1.6.1 ignorava esses campos.
- **1.7.0:** texto com forma de token de controle passa a ser lido como texto (#530). Um cliente que reenvia tool calls antigas como texto em `content` quebra. A [#862](https://github.com/incoai/splash/issues/862) mediu isso com um cliente próprio, e o autor fechou a issue como erro do cliente. O Claude Code manda blocos `tool_use`, então o caso não deve atingir o rig. A nota não conferiu o OpenCode, o Pi e o `dsh`.
- **1.7.1:** `--max-concurrent-requests` vai a 8, com padrão 4. Uma conversa que divide o system prompt e as tools com outra começa do estado em cache no fim da parte comum (#361, #706). Num M5 Pro o segundo chat chega ao primeiro token 2.5× a 2.9× antes.
- **1.7.2:** uma sessão nova cujo system prompt muda só no fim (diretório e `git status` do Claude Code) refaz o prefill de no máximo 4K a 6K tokens. Com `--persistent-cache`, esse estado sobrevive a um restart.
- **1.7.4:** um overflow de contexto devolve 400 `context_length_exceeded`; na API Messages o texto é "prompt is too long", e o Claude Code compacta. Um request sem memória espera até 30 s. As APIs Chat e Messages dividem o prefix cache. **Pular a 1.7.4:** as notas dizem que M3 e M4 não foram testados como servidor, e a [#898](https://github.com/incoai/splash/issues/898) mediu o decode de MoE de 1% a 5% mais lento num M3 Ultra.
- **1.7.5:** corrige a #898. Uma chamada a tool não declarada volta como tool call (#899). Citar `</think>` não corta mais o raciocínio (#867, #887). Tool calls em JSON não ganham mais um `}` extra (#883). Uma engine liberada libera o prefix cache (#894: 73 GB presos na 1.7.4). Um request esperando sobe de prioridade depois de ~10 s (#877). Um request cuja engine cai antes do primeiro token é repetido uma vez (#904).
- **1.7.6:** Qwen4-35B-A3B com visão, 1M de contexto e o draft DFlash2 da RadixArk. O cache de blocos quentes do KV no SSD cresce sozinho. Num M5 Max a 489K, o decode do Qwen4 vai de 59 para 74 tok/s, e a release diz que o mesmo ganho de cache vale para o Flash-Next.

**Mudanças que podem quebrar:**

- O cache persistente começa frio uma vez na 1.7.0, na 1.7.2, na 1.7.3 e na 1.7.4. A 1.7.3 reconstrói toda instalação GGUF no primeiro start.
- A 1.7.4 remove `--kv-window-trim` e tira campos `kv.window.*` do `/status`.
- Com `--verify-rows auto`, o padrão da 1.7.0, a saída greedy não se repete entre runs.
- A 1.7.5 adiciona a linha `Retry · request N · after the engine restart`. A linha `Done` não muda. O regex `DONE` de `bench/flashnext-concurrency-2026-10/scripts/claude_requests.py:27` já aceita o `request N ·` opcional. A PR #916, aberta, adiciona tempos ao fim da linha `Done`; o regex não ancora no fim, então continua casando.

**Issues abertas que tocam o rig:**

- [#947](https://github.com/incoai/splash/issues/947): o Flash-Next e o Qwen4 não guardam o estado no fim da resposta. Em loops de agente, cada turno refaz o prefill da resposta anterior. Um usuário de M3 Ultra mediu 19% a 25% dos tokens de prefill no OpenCode.
- [#863](https://github.com/incoai/splash/issues/863): num M4 Max de 48 GB, o Qwen3.6-35B-A3B em MLX gera lixo na 1.7.3. O GGUF do mesmo modelo funciona.
- A #471 (Swift 1.5 MLX não carrega) continua aberta. O DSpine continua sem merge (#724, PR #731).

## Modelos novos

Critério: pesos abertos, publicados de 14/11 a 04/12, que cabem em ~95 GB com KV de 128K e têm runtime no Mac.

| # | Modelo | Data | Tamanho | Quant no Mac | Runtimes | Por que testar |
|---:|---|---|---|---|---|---|
| 1 | [Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B) | 03/12 | 35B, 3B ativos; tabela n-gram 20B; MTP | Unsloth UD-Q4_K_M 35.2 GB | Splash 1.7.6, llama.cpp v1.1.1, oMLX 0.8.5, Ollama 0.40.21 | Mesma família do Flash-Next, um quarto do tamanho, Apache-2.0 |
| 2 | [thinkingmachines/Inkling-2-Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini) | 17/11 | 26.4B, 3.4B ativos; loop no meio | IQ4_XS 15.7 GB; MLX 4-bit 17.3 GB | Splash 1.7.2+, llama.cpp, oMLX 0.8.1+, Ollama, mlx-serve 26.11.4 | Scores de agente perto do Qwen3.8-27B; 85 tok/s num M4 Max |
| 3 | [ukisai/Swift-Inkling-2-Mini](https://huggingface.co/ukisai/Swift-Inkling-2-Mini) | 27/11 | igual ao #2 | GGUF Q4_K_M 18.7 GB; GSQ-RCO IQ3_S 11.4 GB | igual ao #2 | 58.6% menos tokens de thinking; mesma linha do Swift 1.5 do driver |
| 4 | [RecursiveSI/flint-v1.1](https://huggingface.co/RecursiveSI/flint-v1.1) | 02/12 | 39.8B, 2.5B ativos; só código | Q4_K_M ~24 GB; MLX 4-bit 22.4 GB | llama.cpp, LM Studio; Splash cita o Flint, não a v1.1 | Especialista de código |
| 5 | [openbmb/MiniCPM5-15B-A2.5B](https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B) | 18/11 | 15B, 2.5B ativos | Q4_K_M 9.1 GB | llama.cpp; MLX próprio da openbmb | Candidato a subagente barato |
| 6 | [prism-ml/Ternary-Bonsai-2.5-27B-GGUF](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF) | 24/11 | Qwen3.8-27B ternário | 5.93 GB | Splash 1.7.5+ | O 27B em 6 GB, para lanes paralelas |
| 7 | [inclusionAI/Ling-3.2-air](https://huggingface.co/inclusionAI/Ling-3.2-air) | 23/11 | 124B, 5.5B ativos | IQ4_XS 71.1 GB | llama.cpp (inferido dos GGUF) | Único 100B+ novo que cabe; sem score de código |

**Benchmarks publicados [fabricante ou terceiro]:**

- **Qwen4-35B-A3B:** o gráfico da Qwen é uma imagem. Uma transcrição de terceiro ([kingy.ai](https://kingy.ai/blog/qwen4-35b-a3b-benchmarks-pricing-specs/)) põe o Qwen4 acima do Flash-Next no DeepSWE e no NL2Repo, e abaixo no Terminal-Bench e no FrontierCode. A nota não leu a imagem. Não há SWE-bench Verified nem LiveCodeBench. Num M4 Max 128 GB, um usuário mediu ~72 tok/s com UD-Q4_K_XL no llama.cpp sem MTP ([Reddit](https://www.reddit.com/r/LocalLLaMA/comments/1ycdxl0/)). O mesmo usuário relata resposta fraca em fatos.
- **Inkling-2-Mini:** SWE-bench Verified 79.2 contra 77.8 do Qwen3.8-27B; Terminal-Bench 2.1 71.6 contra 73.0 [fabricante]. Num M4 Max 64 GB com oMLX 0.8.4, 85 tok/s em 4-bit [terceiro, [llmcheck](https://llmcheck.net/models/inkling-2-mini-on-m4-max/)]. Relatos da comunidade são mistos: instrução seguida mal e KV maior que o do Qwen. A Ollama abriu a #19820: o M4 Max falta na lista de kernels de atenção relativa do runner MLX, o que custa ~30% de decode no Inkling 2.
- **Swift-Inkling-2-Mini:** Terminal-Bench 2.1 a 131K 57.98 → 57.75; DeepSWE a 262K 28.3 → 36.6; LiveCodeBench v6 86.4 → 86.0 [fabricante, base contra Swift].
- **Flint 1.1:** SWE-bench Verified 76.6, Terminal-Bench 2.1 64.5 [fabricante].
- **MiniCPM5-15B-A2.5B:** SWE-bench Verified 68.4, Terminal-Bench 2.1 50.2 [fabricante].

**Fora da lista:**

- Sem pesos: GLM-5.5, GLM-5.4 (anunciado em 23/11), Qwen4-27B e Qwen4-4B (só citados em código), MiniMax M4.
- Grandes demais: Inkling-2-Small (594B), Hy4-flash (220B), ERNIE-5.5-Flash-Preview (300B), Amazon Ergo (1.1T).
- Sem runtime no Mac: o adapter Looped-Qwen3.8-Flash-Next (CUDA) e o draft UBTree do 27B (SGLang).
- `IQ3_S_G8` do Swift 1.5 GSQ-RCO (84.4 GB, público): os Gated DeltaNet sobem para Q8_0. A KLD melhora a 2K e piora a 32K contra o IQ3_S. Não vale um braço.

## mlx-serve, oMLX, MTPLX, Strata e MLX

**mlx-serve** [terceiro]:

- **26.11.3** (20/11): a admissão conta a memória que o macOS libera; o decode com KV quantizado usa as unidades de matriz; o `usage` traz tokens de reasoning. Contém o fix da #1163 (SIGSEGV em `logSpecStats`).
- **26.11.4** (27/11): ids de tool call longos e aleatórios para o Claude Code; `tools: []` não liga mais o modo de tools; Inkling 2 Mini.
- **26.12.1** (04/12): família Qwen4, `--memory-preset`, `--gpu-ceiling-gib`, `--dist pipeline` entre Macs. Roda sobre o MLX 0.33, que não tem release.
- Issues abertas: [#1439](https://github.com/ddalcu/mlx-serve/issues/1439), o tier de SSD grava ~720 GB/dia no caminho nativo do Qwen3.8 na 26.11.3 e na 26.11.4. [#1354](https://github.com/ddalcu/mlx-serve/issues/1354), até 290 s sem dados no `/v1/messages` enquanto o Claude Code escreve um arquivo. A #853 (DFlash2 mais lento a 128K) fechou como não reproduzida; o mantenedor testou só um M5 Ultra e pede números de M4 Max.

**oMLX 0.8.0 a 0.8.5** [terceiro]: a 0.8.5 fecha a #4561 (Prefill Memory Guard num rig de 128 GB) pela PR #5109, verificada só com teste unitário. A 0.8.4 dá +12% a 16% de decode no Flash-Next com 2 requests (#5661). A 0.8.5 passa o `output_config.effort` do `/v1/messages` ao modelo e adiciona o Qwen4. Nenhum número é de M4 Max.

**MTPLX 2.13.x** [terceiro]: um follow-up depois de uma resposta de 32K lê 78 tokens em vez de 31 920. Um prompt frio de 247K deixa de ser recusado. Usa ~1.5 GB a mais que a 2.12.3. Continua fora do plano.

**Strata 0.2.14 a 0.2.25:** nenhum item de decode ou de contexto longo do Flash-Next no M4. As notas da 0.2.24 dizem que os pacotes Qwen do Mac não rodaram com modelo antes da release. O veredito de 14/11 fica.

**MLX 0.32.5** (25/11): kernels SDPA para speculative decoding, SDPA fundido para head_dim 256 e fixes do `gated_delta_update`. O **mlx-lm** segue em 0.32.2 no PyPI; o `qwen4_exp`, o Server V2 e a API Anthropic estão só na `main`.

## llama.cpp, Ollama e LM Studio

**llama.cpp v1.0.0 (13/11), v1.1.0 (26/11) e v1.1.1 (04/12)** [terceiro]:

- O DFlash se divide em `draft-dflash`, `draft-dflash2`, `draft-dspark` e `draft-lilicorr` (#32016). Linhas de comando antigas podem quebrar.
- qwen4exp: o layout do k-pool não se refaz a cada draft rejeitado (#32137); a QSA pontua só os k-pools da batch (#32519); o grafo da PLE fica mais simples (#33380, +1.9% de prefill num M5 Max). Qwen4-35B-A3B no grafo qwen4exp (#33626).
- Servidor: refatoração do scheduler de slots e fixes de restauração do prompt cache; o `/v1/messages` lê o `output_config.effort` e devolve tempos.
- A **#30726** (pausas de minutos no Metal com qwen4exp) fechou como inativa em 01/12, sem fix. O mantenedor não reproduziu num M5 Max.
- A [#33546](https://github.com/ggml-org/llama.cpp/issues/33546), aberta, mede o decode de FA vec com head size 256 cerca de 2.3× mais lento a 16K+ num M4 base. A causa é uma linha de tuning da família 9, que inclui o M4 Max. A nota não conferiu o head size do Flash-Next.

**Ollama 0.40.18 a 0.40.21:** o `ollama launch claude` passa o limite real de contexto por `CLAUDE_CODE_MAX_CONTEXT_TOKENS` (#17058). O Flash-Next roda só pelo runner MLX, e a [#19891](https://github.com/ollama/ollama/issues/19891), aberta, mede ~0.6 GiB a mais de memória por prompt distinto de ~10K.

**LM Studio 0.4.29** (25/11): usa o Splash para GGUF e MLX compatíveis no Mac. O changelog do Bionic cita packs do Splash 1.7.2 e 1.7.4.

## Harnesses

O rig está atrás. Por SSH em 06/12: Claude Code 2.1.292, OpenCode 2.3.0, Pi 0.85.1, `dsh` 0.1.0-rc.6. Os itens da janela que mudam o uso contra um endpoint local [terceiro]:

- **Claude Code 2.1.336:** desde a 2.1.328, `CLAUDE_STREAM_IDLE_TIMEOUT_MS` aumenta de fato o limite de 5 min em base URLs custom. A 2.1.330 dá o system prompt curto a nomes de modelo desconhecidos que contêm "sonnet" ou "haiku". A 2.1.334 reenvia em silêncio um 400 ou 422 do gateway, e depois o reenvia sem o thinking anterior; `CLAUDE_CODE_DISABLE_REPLAYED_THINKING_PROBE=1` desliga isso. A 2.1.331 repete uma vez uma resposta que para no meio do thinking.
- **OpenCode 2.4.4:** a 2.3.1 liga a compactação em segundo plano. O resumo é um request separado que pode competir com o próximo prompt num servidor único; `compaction.background: false` desliga. A 2.4.0 liga automations por padrão e aplica o `timeout` do provider a todo request. A 2.4.1 lista modelos de providers só de config sem `/connect`.
- **Pi 1.8.0:** a 1.6.0 manda o system prompt com o role `system` a providers compatíveis com OpenAI e repete mais erros de socket.
- **`dsh` 0.2.2-rc.5:** modelos que não são da DeepSeek usam por padrão a DeepSeek Search API, uma chamada de rede. A 0.2.3-alpha.2 pede Node 24.22.3+.
- **Hermes 0.23.6** e **Codex 0.174.0:** nada que bloqueie. No Codex, a descoberta de `/models` vale só para base URLs HTTPS (#63807).

## Adendo de 06/12

Buscas de 06/12 pela API do GitHub, pela API do Hugging Face e pelo r/LocalLLaMA (top da semana). As versões dos harnesses no rig vêm de SSH em 06/12. Nenhum teste rodou.

| Stack | Em 04/12 | Em 06/12 | Impacto no rig |
|---|---|---|---|
| Splash | 1.7.6 | **1.7.7** (05/12) | Fecha a #947; versão do teste 1 |
| mlx-serve | 26.12.1 | 26.12.2 (05/12) | Qwen4 mais rápido; sem item do Flash-Next |
| Strata | 0.2.25 | 0.2.28 (05/12) | Qwen4 testado só num M5 Max; o veredito fica |
| Ollama | 0.40.21 | 0.40.22-rc0 (05/12) | Cache de conversa inativa persiste no runner MLX |
| llama.cpp | v1.1.1 (b12977) | b13030 (06/12), sem estável nova | b13030: F8_E4M3 nativo no Metal |
| Claude Code | 2.1.336 | 2.1.337 (04/12) | Nada novo contra servidor local |
| OpenCode | 2.4.4 | 2.4.5 (04/12) | Um stream interrompido não deixa mais step aberto |
| oMLX, MTPLX, MLX, mlx-lm, Pi, `dsh`, Hermes, Codex | — | sem release nova | Nenhum |

**Splash 1.7.7** ([release](https://github.com/incoai/splash/releases/tag/1.7.7)) [terceiro]:

- O Qwen4 e o Flash-Next guardam o estado no fim da resposta, e o próximo turno de tool reusa essa resposta. Isso fecha a [#947](https://github.com/incoai/splash/issues/947) em 05/12. Num M5 Pro de 48 GB com Qwen4 UD-Q4_K_M, 24 de 24 follow-ups reusam o prefixo inteiro. A mediana do TTFT do follow-up vai de 129 para 54 ms, e o prefill total de 5 306 para 1 015 tokens (PR #988).
- O decode do Qwen4 e do Flash-Next usa menos dispatches de GPU: até 2.8% menos tempo de GPU por passo de 16 linhas (PR #962).
- Novos para o Qwen4: GGUFs da comunidade (mradermacher, DevQuasar), o adapter de loop `--loop-adapter` e a checagem do NVFP4 da RadixArk.
- Downloads Xet que falham repetem por HTTPS. O snapshot fica fixo enquanto um servidor o usa. A engine se recupera de falha de leitura do cache no SSD. O prompt cache respeita `cache_salt`.
- Nenhum número é de M4 Max.

**Issues novas do Splash que tocam os testes** [terceiro]:

- [#978](https://github.com/incoai/splash/issues/978), aberta: com thinking e tools, o Qwen4 às vezes emite `<|endoftext|>` dentro do bloco de thinking. A resposta sai só com raciocínio, `finish_reason: "stop"` e nenhuma tool call, e o agente para em silêncio. O teste 2 precisa contar esses turnos.
- [#996](https://github.com/incoai/splash/issues/996), aberta: pede suporte a um LoRA de `lm_head` (`LPFchan/Qwen4-35B-A3B-Multilingual-Fix-LoRA`) que suprime caracteres chineses e coreanos na saída do Qwen4. O relato de mistura de idioma no Reddit vai na mesma linha.
- [#981](https://github.com/incoai/splash/issues/981), aberta: num M4 Max, o teste `gguf-projection` falha desde a 1.7.4, mas só com `MTL_SHADER_VALIDATION=1`. Sem a validação o mesmo binário passa, então o servidor não é afetado. Num M3 Ultra o teste passa.
- [#1003](https://github.com/incoai/splash/issues/1003), aberta: pede suporte ao GSQ-RCO do Qwen4.

**Modelos e packs novos desde 04/12:**

- [ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF) (05/12): IQ2_S, Q2_K_XL, IQ3_XXS e IQ3_S, em dois shards cada. O primeiro shard do IQ3_S tem 16.6 GB; a nota não somou o segundo. O Splash 1.7.7 ainda não lista esse pack (#1003).
- [sliderforthewin/Looped-Qwen4-35B-A3B](https://huggingface.co/sliderforthewin/Looped-Qwen4-35B-A3B) (05/12): adapter de 24 MB que roda camadas do Qwen4 duas ou três vezes. Num M5 Max com MLX 4-bit: 178 tok/s com dois passes e 137 tok/s com três.
- O `Qwen/Qwen4-35B-A3B` não mudou desde 04/12 (`849378c`). Os outros repos de Qwen4 em alta no HF são uncensored, abliterated ou FP8.
- Nenhum modelo novo de Qwen, Z.ai, DeepSeek, Google, Mistral, MiniMax, Moonshot ou Thinking Machines. O Qwen4-27B, o Qwen4-4B, o GLM-5.5 e o MiniMax 4.1 continuam sem pesos.

**Reddit.** O fio de feedback do Qwen4 ([1ycdxl0](https://www.reddit.com/r/LocalLLaMA/comments/1ycdxl0/)) passou de 590 comentários. Um post com 1.5K votos diz que o Qwen4 pensa menos que o Qwen3.8-27B e alucina pouco ([1ycr0wi](https://www.reddit.com/r/LocalLLaMA/comments/1ycr0wi/)). São opiniões, sem medida.

**O que muda nos testes sugeridos:**

- O teste 1 usa o Splash **1.7.7**, não a 1.7.6. O fix da #947 deve baixar o prefill de cada turno de tool no Flash-Next. Medir isso com a sonda de tool call e com o OpenCode.
- O teste 2 conta os turnos que terminam só com thinking (#978) e confere a mistura de idioma nas respostas.

## Testes sugeridos

Em ordem de prioridade. Cada teste usa o `k2h` (Swift 1.5 `IQ4_XS` `0142554`) como referência, salvo onde diz outro peso.

1. **Splash 1.7.7 contra a 1.6.1, com o `k2h`.** Repetir as Tasks da [splash161](../bench/splash161-2026-11/plan.md): `cache_probe` a 32K, 128K e 256K, duas sessões de 256K, 20 sessões do Claude Code e a sonda de tool call. Medir também o TTFT do segundo subagente, que a 1.7.1 e a 1.7.2 devem baixar, e o prefill de cada turno de tool, que a 1.7.7 deve baixar (#947). Fixar `--max-concurrent-requests` e registrar `--verify-rows`. Regra: trocar o launcher se o decode não cair mais de 5% e o TTFT do subagente cair. Este teste vem antes dos testes 2 e 3, porque instala a 1.7.7.
2. **Qwen4-35B-A3B no Splash 1.7.7.** Smoke, velocidade a 32K e 128K, e a matriz da [harness-delivery](../bench/harness-delivery-2026-11/plan.md) com dois harnesses contra o `k2`. Unsloth UD-Q4_K_M (35.2 GB) com o draft DFlash2 da RadixArk. A pergunta é se ele cumpre as tarefas como o Flash-Next com menos memória e mais velocidade. Contar os turnos que terminam só com thinking (#978) e a mistura de idioma (#996).
3. **Inkling-2-Mini e Swift-Inkling-2-Mini no Splash 1.7.7.** Mesmo formato do teste 2, com Q4_K_M. A pergunta extra é a economia de thinking do Swift. Os relatos mistos da comunidade pedem a matriz completa antes de qualquer veredito.
4. **Harnesses do rig.** Subir o Claude Code para 2.1.337, o OpenCode para 2.4.5, o Pi para 1.8.0 e o `dsh` para 0.2.2-rc.5, e repetir o smoke da harness-delivery contra o `k2`. Fixar nas campanhas: `CLAUDE_CODE_DISABLE_REPLAYED_THINKING_PROBE=1`, `CLAUDE_CODE_MAX_OUTPUT_TOKENS`, `compaction.background: false` e `automations: false` no OpenCode, e a busca do `dsh` desligada. Fazer antes dos testes 2 e 3 se eles usarem a matriz.
5. **Flint 1.1.** Conferir primeiro se o Splash 1.7.7 carrega a v1.1. Se não, smoke no llama.cpp v1.1.1.
6. **llama.cpp v1.1.1 com o Flash-Next.** Prioridade baixa. Um smoke como o do Strata, com prefill de 100K+ para a #30726 e decode a 32K+ para a #33546.
7. **mlx-serve 26.11.4 como rollback.** Trocar a 26.10.3 pela 26.11.4, não pela 26.12.1, que depende do MLX 0.33 sem release. Desligar o tier de SSD ou medir a escrita, por causa da #1439.

O MiniCPM5-15B-A2.5B e o Ternary Bonsai 2.5 27B só entram se o rig passar a usar um modelo pequeno para subagentes. O Ling-3.2-air não tem score de código.

## O que não foi verificado

- Nenhuma release do Splash, do oMLX ou do mlx-serve traz número de M4 Max. O "Mac Studio" de 166 tok/s na 1.7.6 não diz o chip.
- Os scores do Qwen4-35B-A3B vêm de uma transcrição de terceiro da imagem da Qwen.
- Se o Splash 1.7.6 carrega o Flint 1.1, o MiniCPM5-15B e o Ling-3.2-air.
- Se a mudança de texto literal da 1.7.0 atinge o OpenCode, o Pi ou o `dsh`.
- O head size do Flash-Next e se a #33546 atinge o M4 Max.
- Os tamanhos de KV do Qwen4, do Inkling e do Flint são estimativas pelos configs.
- As versões dos harnesses no rig vêm de SSH em 06/12. A tabela da harness-delivery (14/11) ainda cita o OpenCode 1.15.10.

## Fontes

- https://github.com/incoai/splash/releases (1.7.0 a 1.7.6), /issues/862, /issues/898, /issues/947, /issues/863, /issues/471, /pull/916, /pull/731
- https://github.com/ddalcu/mlx-serve/releases/tag/v26.11.3, /v26.11.4, /v26.12.1, /issues/1439, /issues/1354, /issues/853
- https://github.com/jundot/omlx/releases/tag/v0.8.4, /v0.8.5, /pull/5109, /pull/5661
- https://github.com/youssofal/MTPLX/releases/tag/v2.13.3
- https://github.com/Niko1221/Strata/releases (0.2.14 a 0.2.25)
- https://pypi.org/project/mlx/, https://pypi.org/project/mlx-lm/
- https://github.com/ggml-org/llama.cpp/releases/tag/v1.0.0, /v1.1.0, /v1.1.1, /issues/30726, /issues/33546
- https://github.com/ollama/ollama/releases (0.40.18 a 0.40.21), /issues/19891, /issues/19820
- https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.29
- https://huggingface.co/Qwen/Qwen4-35B-A3B, https://huggingface.co/blog/qwen4, https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2
- https://huggingface.co/thinkingmachines/Inkling-2-Mini, https://huggingface.co/ukisai/Swift-Inkling-2-Mini, https://huggingface.co/ukisai/Swift-Inkling-2-Mini-GGUF, https://huggingface.co/ukisai/Swift-Inkling-2-GSQ-RCO-GGUF
- https://huggingface.co/RecursiveSI/flint-v1.1, https://huggingface.co/openbmb/MiniCPM5-15B-A2.5B, https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF, https://huggingface.co/inclusionAI/Ling-3.2-air
- https://huggingface.co/ukisai/Swift-1.5-Qwen3.8-Flash-Next-GSQ-RCO-GGUF
- https://kingy.ai/blog/qwen4-35b-a3b-benchmarks-pricing-specs/, https://llmcheck.net/models/inkling-2-mini-on-m4-max/
- https://www.reddit.com/r/LocalLLaMA/comments/1ycdxl0/, https://www.reddit.com/r/LocalLLaMA/comments/1y1diuk/, https://www.reddit.com/r/LocalLLaMA/comments/1y3enps/
- https://github.com/anthropics/claude-code/releases (2.1.326 a 2.1.336), https://github.com/anomalyco/opencode/releases (2.3.1 a 2.4.4), https://github.com/earendil-works/pi/releases, https://github.com/deepseek-ai/deepseek-harness/releases, https://github.com/NousResearch/hermes-agent/releases/tag/v0.23.6, https://github.com/openai/codex/releases/tag/rust-v0.174.0
- Adendo de 06/12: https://github.com/incoai/splash/releases/tag/1.7.7, /pull/988, /pull/962, /issues/978, /issues/981, /issues/996, /issues/1003; https://github.com/ddalcu/mlx-serve/releases/tag/v26.12.2; https://github.com/ollama/ollama/releases/tag/v0.40.22-rc0; https://github.com/Niko1221/Strata/releases/tag/v0.2.28; https://github.com/ggml-org/llama.cpp/releases/tag/b13030; https://github.com/anthropics/claude-code/releases/tag/v2.1.337; https://github.com/anomalyco/opencode/releases/tag/v2.4.5; https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF; https://huggingface.co/sliderforthewin/Looped-Qwen4-35B-A3B; https://www.reddit.com/r/LocalLLaMA/comments/1ycr0wi/
