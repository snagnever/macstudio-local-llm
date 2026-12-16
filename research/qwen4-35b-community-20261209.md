# Qwen4-35B-A3B na web e no Reddit: quants Q6+, versões menos verbosas, casos de uso e benchmarks (2026-12-09)

O Qwen4-35B-A3B não substitui o Flash-Next em qualidade quando os dois rodam em quants de 4 bits ou mais. Ele ganha em velocidade, memória e contexto. Como especialista, a evidência mais forte está em bugfix de escopo curto, contexto longo com documento inteiro no prompt e QA sem alucinação. Geração 3D e animação têm demos, mas nenhuma comparação controlada com o Flash-Next. Nenhuma fonte comparou o Qwen4 em Q6 ou Q8 com o Flash-Next em Q4 ou mais, no mesmo hardware. Essa é a lacuna que a campanha proposta cobre.

**Procedência.** Pesquisa de 09/12 com quatro subagentes, um por eixo, com busca na web e o sharp-search para o Reddit. Nenhum teste rodou no rig para esta nota. O modelo saiu em 2026-12-04, então toda a evidência tem de 1 a 6 dias. Quants e engines mudaram quase todo dia nesse período (a Unsloth trocou os shards de MTP em 12-07). Marcas: **[fabricante]** é a Qwen, **[terceiro]** cobre quantizador, fine-tuner, blog, leaderboard e mídia, **[comunidade]** é usuário do Reddit, HN ou fórum, e **[medido-no-rig]** vem das campanhas deste repo. "(1 fonte)" marca um número sem segunda fonte.

**Notas anteriores.** Card: [`docs/models/qwen4-35b-a3b.md`](../docs/models/qwen4-35b-a3b.md). MacBook e quants abaixo de Q6: [`qwen4-35b-macbook-20261208.md`](qwen4-35b-macbook-20261208.md). Duelo no rig: [`bench/stack-updates-2026-12/results/summary.md`](../bench/stack-updates-2026-12/results/summary.md).

## 1. Os dois modelos não têm o mesmo tamanho

| Item | Qwen4-35B-A3B | Qwen3.8-Flash-Next |
|---|---|---|
| Parâmetros | 35B, 3B ativos, mais 20B na tabela n-gram e 2B no MTP | 125B, 6B ativos, mais 51B na tabela n-gram e 4B no MTP |
| Contexto nativo | 1M | 262K (YaRN até 1M) |
| Licença | Apache-2.0 | Qwen Community License 1.0 |
| Peso em Q4 | 32–36 GB | 94–120 GB |
| No rig | `q4` = Unsloth `UD-Q4_K_M` | `k2` = Swift 1.5 `IQ4_XS` |

Fonte: cards da Qwen [fabricante]. A comunidade descreve o duelo como "Qwen4-125B-A6B contra Qwen4-35B-A3B" [comunidade]. Nenhum benchmark publicado usa o Swift 1.5. Todos os números do Flash-Next abaixo são do modelo base.

## 2. Quants Q6 ou maiores

O melhor build é o **Unsloth `UD-Q8_K_XL`**, e o segundo é o **Unsloth `UD-Q6_K_XL`**. Os dois têm a tabela n-gram em Q8_0. Para comparar o runtime MLX, o build é o **`oQ8e-mtp`** ou o `oQ6e-mtp` do oMLX, mas ninguém publicou a qualidade desses dois.

| Build | Tamanho (com a tabela) | KLD vs BF16 | Tarefas | Runtime | Fonte |
|---|---:|---|---|---|---|
| **Unsloth `UD-Q8_K_XL`** | 62.3 GB | 0.0171 (Unsloth); 0.0217 (SolsticeAI) | 4 suítes 94.8% (BF16 95.3%), BFCL v3 0.870, RULER até 128K 1.000 | llama.cpp; Splash (verificado na 1.7.6) | [terceiro] |
| bartowski `Q8_0` | 60.0 GB | 0.0287 (bartowski) | — | llama.cpp | [terceiro] |
| ggml-org `Q8_0` | 59.4 GB | 0.0248 (SolsticeAI) | — | llama.cpp, com sidecar MTP | [terceiro] |
| **Unsloth `UD-Q6_K_XL`** | 52.2 GB | 0.0247 (Unsloth); 0.0325 (SolsticeAI) | 4 suítes 94.9% | llama.cpp; Splash (verificado na 1.7.6) | [terceiro] |
| bartowski `Q6_K_L` | 54.9 GB | 0.0304 | — | llama.cpp | [terceiro] |
| oMLX `oQ8e-mtp` | 62.1 GB | não publicado | — | oMLX, mlx-lm (PR #2141) | [terceiro] |
| oMLX `oQ6e-mtp` | 48.7 GB | não publicado | 100+ tok/s num M5 Max (1 fonte) | oMLX | [terceiro], [comunidade] |
| BF16 | 112.8 GB | referência | — | não cabe no rig com contexto | [fabricante] |

Compare a KLD só dentro da mesma fonte. Cada fonte usa outro texto e outra referência.

- **De Q6 para Q8, o ganho é pequeno.** A KLD cai 0.007–0.012. De `UD-Q4_K_XL` para `UD-Q6_K_XL`, cai 0.013–0.020. A SolsticeAI estima um piso de ruído de ~0.02 por troca de roteador neste MoE, então o Q8 já fica no piso [terceiro, 1 fonte para o piso].
- **A receita importa mais que os bits.** O `Q4_K_M` simples tem KLD 0.0907 contra 0.0522 do `UD-Q4_K_XL` (SolsticeAI). O MLX 4-bit uniforme tem KLD 0.3356 contra 0.0432 do MLX 4-bit misto da Unsloth [terceiro]. O braço `q4` do rig é o `UD-Q4_K_M`, uma receita entre as duas.
- **A tabela n-gram não pode ficar em precisão baixa.** No `UD-Q8_K_XL`, a tabela em IQ4_NL sobe a KLD em 33% [terceiro]. Um duelo de cubo de Rubik que o Flash-Next "ganhou" usou uma tabela quantizada. Dez respostas com Q8_0, FP8 ou BF16 mostraram o Qwen4 acertando [comunidade].
- **A suspeita sobre quants pequenos tem apoio parcial.** Num 3090, o `UD-Q6_K_XL` passou 4 de 12 bugfixes de 48 turnos, contra 0 de 12 do `UD-Q4_K_XL` e 1 de 12 do Flash-Next `IQ3_XXS`. Na repetição de seed, o Q6 passou 94% das checagens, contra ~67% do Q4 [comunidade, 1 fonte, engines e contextos diferentes]. Mas a Unsloth mede Q4, Q6 e Q8 a menos de 0.5 ponto do BF16, e o BFCL dá 0.863 no Q4 contra 0.870 no Q8 [terceiro].
- **O Q8 não resolve a mistura de idioma.** Um teste em japonês achou palavras em chinês, inglês e hangul em Q8_0, Q4_K_M, MLX 4-bit, CPU e na API da Qwen, até com temperatura 0 [terceiro]. A issue QwenLM/Qwen4#15 está aberta. O card da Qwen diz que `presence_penalty` alto pode causar mistura [fabricante].
- **O BF16 também tem limites.** Num teste em vLLM, o BF16 passou 20 de 40 no Aider Polyglot [comunidade, 1 fonte].
- **Velocidade no Apple Silicon.** A decodificação depende da banda de memória. Num M1 Max, o Q8_0 fez 41.9 tok/s contra 50.0 do Q4_K_M, e 49–53 tok/s com MTP de profundidade 1 [terceiro]. Ninguém publicou números de Q6 ou Q8 num M4 Max.
- **Não lido.** O post do r/LocalLLM que ranqueia 13 quants por KLD em traces de agente tem só imagens, o autor apagou a conta e não há comentários.

### 2.1 Receitas de 6 bits (pesquisa complementar, 09/12)

**O melhor 6 bits para o rig é o Unsloth `UD-Q6_K_XL`.** Ele tem a menor KLD publicada entre os 6 bits, e o Splash verificou todos os 22 quants da Unsloth na 1.7.6. Nenhuma fonte mostra uma receita própria de 6 bits que ganhe dele além do ruído.

| Build | Receita | Tamanho | KLD | Splash |
|---|---|---:|---|---|
| **Unsloth `UD-Q6_K_XL`** | Experts roteados Q6_K. Atenção, expert compartilhado, projeções da atenção linear, hyper-connections, `ssm_beta_alpha`, `token_embd`, `output` e a tabela n-gram em Q8_0. `indexer` e `ple_key/value` em BF16. Camada do MTP em Q8_0. Imatrix da Unsloth | 52.2 GB | 0.0247 (Unsloth); 0.0325 (SolsticeAI); 0.0269 (ttindall, num engine próprio) | verificado na 1.7.6 |
| Unsloth `UD-Q6_K` | quase igual ao XL, cabeça do MTP diferente | 50.9 GB | 0.0259 | verificado na 1.7.6 |
| bartowski `Q6_K_L` | Perfil em U: `up_exps` e `down_exps` em Q8_0 nas camadas das pontas, Q6_K no meio. `ssm_beta_alpha` em F32. Camada do MTP em Q4_0. Calibração v6 com 330 de 544 trechos de tool call e raciocínio | 54.9 GB | 0.0304 (bartowski) | não verificado |
| Q6_K padrão (ggml-org, SolsticeAI) | Q6_K sem proteção extra nos tensores pequenos | 51.7 GB | 0.0365 (SolsticeAI) | ggml-org verificado na 1.7.6 |
| oMLX `oQ6e-mtp` | 6 bits afins (gs64) em 58% dos pesos, 8 bits em 5%. Tabela n-gram em 6 bits (gs32). Imatrix de 1.024 amostras com código, chat, tool call e 7 línguas | 48.7 GB | não publicada | não verificado |

Fontes:
- [mapa de tensores da SolsticeAI para o `UD-Q6_K_XL`](https://huggingface.co/SolsticeAI/Qwen4-35B-A3B-GGUF/raw/main/reproduce/recipes/UD-Q6_K_XL.txt)
- [card e layouts do bartowski](https://huggingface.co/bartowski/Qwen4-35B-A3B-GGUF)
- [guia da Unsloth](https://unsloth.ai/docs/models/qwen4)
- [ttindall KLD study](https://huggingface.co/datasets/ttindall/qwen4-35b-a3b-kld-study)
- [card do `oQ6e-mtp`](https://huggingface.co/mlx-community/Qwen4-35B-A3B-oQ6e-mtp)
- [notas de release do Splash](https://github.com/incoai/splash/releases)

Todas as fontes são [terceiro].

- **A receita conta mais que o tipo.** Com o mesmo Q6_K nos experts, proteger os tensores pequenos em Q8_0 baixa a KLD de 0.0365 para 0.0325 (−11%), por +0.5 GB (SolsticeAI).
- **De 5 para 6 bits, o ganho é quase nada.** Na tabela da Unsloth, a KLD vai de 0.0278 (`UD-Q5_K_XL`, 43.2 GB) para 0.0247 (`UD-Q6_K_XL`), e o acerto fica dentro do ruído. Uma medida independente com textos de agente achou o Q5_K_XL quase igual ao Q8_0, e o "joelho" da curva no Q4_K_XL [comunidade, HF discussion #65].
- **Tarefas longas podem mostrar o que a KLD esconde.**
  - Numa tarefa de agente de 40 minutos, a KLD não previu o ranking dos quants.
  - Numa animação SVG com 100K de contexto, o `UD-Q4_K_XL` terminou 6 de 7 vezes, e o `IQ4_XS` terminou 1 de 7.
  - As duas medidas são de um só usuário cada [comunidade, HF discussion #65].
- **A tabela n-gram é a única alavanca com impacto no tamanho.** Em Q8_0, ela ocupa 21.8 GB. Em Q5_1, 15.4 GB. Em IQ4_NL, 11.5 GB. A perda cresce com a precisão do resto do modelo: no `UD-Q8_K_XL`, a tabela em IQ4_NL sobe a KLD em 33%. A tabela em BF16 não ganha da Q8_0.
- **As fontes divergem sobre a tabela no Q4.** Duas cópias da tabela da Unsloth dão números diferentes para o `UD-Q4_K_XL` (0.0352 e 0.0325 com a tabela em Q8_0). A direção é a mesma, mas a cópia certa não foi confirmada.
- **Imatrix.** O imatrix da Unsloth ganhou do v6 do bartowski com os mesmos tipos no Q4 (0.0507 contra 0.0555). Ninguém mediu o efeito do imatrix, ou de uma calibração com código e agente, em 6 bits.
- **Receitas que não existem para o Qwen4.** Nenhum build ik_llama.cpp, ubergarm, AesSedai ou Thireus. Nenhum Q6_0, IQ6_K ou MXFP6, e o llama.cpp mainline não tem esses tipos. Um engine CUDA (Q4X) diz ganhar do `UD-Q6_K_XL` em KLD com um quant híbrido menor, mas só roda em CUDA e foi anunciado só no X [comunidade, 1 fonte].
- **Receita própria.**
  - Não vale como ganho de qualidade.
  - Vale só como teste de tamanho: o `UD-Q6_K_XL` com a tabela em Q5_1 dá ~45.8 GB, entre o Q5_K_XL e o Q6_K_XL.
  - O teste não precisa de um quant novo: o llama.cpp troca a tabela com `--ple engram/...Q5_1...`.
  - Ressalva: a HF discussion #81 relata que misturar um IQ4_XS com a tabela Q8_0 não funcionou.
- **Splash.**
  - A 1.7.8 (12-07) reconhece a tabela n-gram compartilhada e fecha a #1003 do GSQ-RCO.
  - A 1.8.0 (12-09) prefere a tabela BF16 nos GGUF divididos; o sufixo `-ngram-Q8_0` no nome da variante mantém a Q8_0.
  - O rig tem a 1.7.8 instalada desde 09/12; a 1.8.0 não está instalada.

## 3. Versões menos verbosas

**Não existe um Swift do Qwen4.** A ukisai tem 40 modelos no HF, e o mais novo é o Swift-Inkling-2-Mini (2026-12-01). A fila que ela anunciou tem Gemma 4, Bonsai 2.5 e um 9B, e nenhum Qwen4 [terceiro]. Há só pedidos de usuários no X e no Reddit [comunidade].

| Variante | Tipo | Corte de tokens | Qualidade | Quants | Fonte |
|---|---|---|---|---|---|
| **Egzakta Kvark-Sparkle-2.1-35B-A3B** | SFT + GRPO + destilação on-policy, só nos tensores de atenção; LoRA de 87 MB | −31.9% na média, −42.3% na mediana, em `high` (1.632 itens) | 78.6% contra 78.4% do base; GPQA-D 79.4 contra 82.5; HMMT 72.7 contra 78.8 | FP8, GGUF Q8_0 a IQ4_XS com MTP, LoRA; sem MLX | [terceiro], números do próprio autor |
| Kvark-Sparkle-2.0 | mesma receita, versão anterior | −24.9% | −1.9 pp | GGUF | [terceiro], substituída pela 2.1 |
| lowattnspan TLDR | LoRA que corta só os traces longos | −16% a −21% | −2.0 pp; falhou na própria regra pré-registrada | GGUF | [comunidade] |
| **headroomlabs LeanQwen-35B-A3B** (09/12) | LoRA de rank 16 na atenção, atenção linear e expert compartilhado, fundido; treinado em runs de agente resolvidas | −48% de thinking, −21% de chamadas, −26% de tempo, em 80 bugfixes no OpenCode | 76.3% contra 73.6% do base, dentro do ruído; um só codebase | GGUF Q4_K_M (36.1 GB) e Q8_0 (60.0 GB); só texto | [terceiro], números do próprio autor, medidos em bf16 + vLLM ([card](https://huggingface.co/headroomlabs/LeanQwen-35B-A3B-GGUF), [r/Qwen_AI](https://www.reddit.com/r/Qwen_AI/comments/1yghvkl/)) |
| LPFchan Multilingual-Fix-LoRA v3.2 | máscara de logits na saída | nenhum | sem perda relevante; zera vazamento de Hanzi em tailandês | LoRA GGUF para qualquer quant | [terceiro] |

- **O Sparkle corta pouco onde o agente gasta.** O corte é de −26% no LiveCodeBench, −17% no AIME e −15% no HMMT, contra −60% no MMLU-Pro. No Pi, a suíte de 8 apps terminou em 360 s contra 722 s do base, com 16/16 builds contra 13/16. No OpenCode, o ganho foi de 1.19× [terceiro, n pequeno].
- **O Sparkle pode entrar em loop.** O card avisa que, sem um guarda de loop no harness, o modelo às vezes repete edições com thinking vazio. A recomendação é passar `reasoning_effort` explícito [terceiro].
- **O LoRA do Sparkle pode ir sobre um quant Q6+.** Só a atenção mudou, então o LoRA de 87 MB vale para qualquer quant base. Ninguém testou essa combinação.
- **Sem usar `low`, o melhor corte é `high` no lugar de `xhigh`.** O rig rodou em `xhigh`.
  - Sonda do Sparkle: média de 4.043 tokens em `high` contra 5.451 em `xhigh`, sem perda de acerto [terceiro].
  - DGX Spark: mediana de 988 contra 1.087, com acerto igual [terceiro].
  - Um usuário do Reddit diz que o `xhigh` gastou 3× mais e acertou menos [comunidade, 1 fonte].
  - O card da Qwen diz que `high` é o padrão, e avisa que esforço baixo pode custar mais tokens em agentes por causa de retries [fabricante].
- **Teto de raciocínio.** Tetos de 2–4K deram respostas erradas em tarefas difíceis [comunidade, 1 fonte]. Na análise do TLDR, 13% das respostas levam 80% dos tokens de thinking [comunidade]. A Qwen recomenda até 131072 tokens de resposta e até 262144 de raciocínio em tarefas de agente [fabricante] (§6). A campanha usa esse teto, não 16–32K.
- **A verbosidade está documentada.** A Artificial Analysis mede 205 mil tokens de saída por tarefa do índice para o Qwen4, contra 148 mil do Flash-Next (1.39×) [terceiro]. No Reddit, o Qwen4 gasta 29% a 64% mais tokens, e chega a 1.7–2× em `high` [comunidade]. O rig mediu 2.0–2.5× no Claude Code [medido-no-rig].
- **Uncensored e abliterated.** Há mais de 20 builds. Nenhum mira a verbosidade, e nenhum foi avaliado aqui.

## 4. Casos de uso

| Caso de uso | Veredito | Evidência contra o Flash-Next |
|---|---|---|
| Coding agent, tarefas curtas e médias | bom | Akita benchmark-v3: 99.9 contra 98.4 (Flash-Next em IQ3_S). Bugfix de 24 turnos: 4/5 contra 1/5 (Flash-Next em IQ3) |
| Coding agent, tarefas longas e regras extensas | fraco | Code review: o Flash-Next achou 10/24 bugs plantados contra 5/24. Segue pior 20 páginas de regras. Entra em loop em tarefas grandes e mal especificadas |
| Geração 3D (three.js) | bom em one-shot, sem comparação | Cerca de 8 demos (Gear City, cavalo, cubo de Rubik). Erros comuns na geometria. Sem duelo controlado |
| 3D (Blender MCP) | misto | Bom em objetos isolados, fraco em cenas. Um usuário do HN viu o Flash-Next alinhar um UV map que o Qwen4 não alinhou (1 fonte) |
| Animação SVG, CSS e Canvas | misto | Perde para o Sonnet e às vezes ganha do Haiku 5.5. A animação da Rafflesia falhou. Sem dados de SVGBench |
| Visão | bom em anedotas, sem comparação | Recibos, relatório científico e esboço para HTML, todos de um blog. MMMU-Pro na AA: 76 contra 79 do Flash-Next |
| Contexto longo | bom | Agulha a 137K em Q6 e ~1M em BF16, FP8 e GGUF. LongSWE com o repo inteiro no prompt: 48.6% contra 45.0% (1 fonte) |
| QA sem alucinação | bom | AA-Omniscience: não alucina em 79.6% contra 53.2% do Flash-Next. Disse "ausente" 3 de 3 vezes num relatório sem o dado |
| Mistura de idioma | ruim | Han, inglês e cirílico em respostas em outras línguas, em todas as precisões e engines. O português está nas 30 línguas do teste do `yi-sudo/qwen4-langfix`, sem taxa publicada |

Fontes por linha:

- **Coding agent:**
  - Akita benchmark-v3 [terceiro]
  - Reddit 1ycdxl0 (bugfix) e 1yet7o6 (code review) [comunidade]
  - HN 50755448 [comunidade]
- **3D:** Reddit 1yfl493 (Gear City), 1ydjcaf (Rubik) e 1yf16u9 (Blender) [comunidade]
- **Animação:**
  - Reddit 1yeuij6 [comunidade]
  - MindStudio [terceiro]
- **Contexto longo e QA:**
  - Reddit 1yedmpg e 1ydjmg7 [comunidade]
  - Kingy [terceiro]
  - Artificial Analysis [terceiro]
- **Idioma:** QwenLM/Qwen4#15, `yi-sudo/qwen4-langfix` [terceiro]

As vitórias do Qwen4 no coding têm um padrão: todas usam o Flash-Next em IQ2 ou IQ3, ou com contexto estendido por YaRN. Quando o Flash-Next roda em Q4 ou mais, a comunidade diz "sem substituto para o Flash-Next" [comunidade, thread 1yet7o6].

### Prompts reutilizáveis

A pesquisa juntou 14 prompts com texto completo. A campanha usa estes:

1. **Gear City (three.js):** "Make a photorealistic single-file contained html Three.js of Gear City. This city is entirely made of multiple layers of different sizes of gear. Interlocking between gears enables motion laterally and vertically. People and vehicles, nightlife, and shops are also key components of the city. It needs to have a day/night cycle." (Reddit 1yfl493)
2. **Cavalo low-poly (three.js):** "Create a low-poly 3D horse running in a seamless loop using Three.js. Build it procedurally from primitive geometry, animate the legs, body, head, and tail, and return a single self-contained HTML file." (Reddit 1ycd825)
3. **Cubo de Rubik:** "Build a colorful, 3D-looking Rubik's Cube with 'Scramble' and 'Solve' buttons. The cube must visibly animate its rotations." (Reddit 1ydjcaf)
4. **Rafflesia (animação sem bibliotecas):** "cinematic, biologically accurate animation of a Rafflesia flower's full lifecycle (growth, bud, bloom, collapse), no reference images or external libraries" (MindStudio)
5. **Leão-Gandalf (SVG):** "Draw a lion, styled like the wizard Gandalf from The Lord of the Rings, riding in a wooden cart pulled by elves, in SVG format." (Reddit 1ycd825)
6. **Recibos (visão):** foto de seis recibos e um post-it com regras: duplicata, item pessoal, total errado, teto de refeição e câmbio (MindStudio).
7. **Relatório da balsa (contexto longo):** agulha, isca e correção posterior, com um dado que não está no documento (Kingy).
8. **Vazamento de idioma:** respostas em pt-BR com contagem de caracteres de outra escrita (`yi-sudo/qwen4-langfix`, `scripts/leak_eval.py`).

## 5. Benchmarks contra o Flash-Next

| Benchmark | Qwen4-35B | Flash-Next | Fonte |
|---|---:|---:|---|
| GPQA Diamond | 86.9 | 91.7 | cards [fabricante] |
| DeepSWE | 61.8 | 58.7 | cards [fabricante] |
| NL2Repo | 51.7 | 48.1 | gráfico da Qwen, via atomicagent [fabricante] |
| AA Intelligence Index v5.0.2 | 25 | 28 | Artificial Analysis, 2026-12-09 [terceiro] |
| Terminal-Bench 4.1 (AA) | 21.2% | 24.2% | [terceiro] |
| FrontierCode-AA 2.0 | 16.1% | 27.1% | [terceiro] |
| AutomationBench-AA | 57.9% | 55.9% | [terceiro] |
| AA-Omniscience, não alucina | 79.6% | 53.2% | [terceiro] |
| MMMU-Pro (AA) | 76% | 79% | [terceiro] |
| MLCR-AA (contexto longo médico) | 5.6% | 20.6% | [terceiro] |
| Tokens de saída por tarefa (AA) | 205 mil | 148 mil | [terceiro] |
| Terminal-Bench 2.0, pareado, `xhigh` | 48.9% | 55.6% | Reddit 1ydjmg7; Qwen4 FP8, Flash-Next NVFP4 [comunidade, 1 fonte] |
| SWE-bench Verified, pareado | 80.0 | 82.2 (diferença não significativa) | mesma fonte |
| HumanEval via harness de agente | 23.8 (oMLX) / 70.3 (llama.cpp) | 96.5 | Reddit 1ycuyn5; M5 Max [comunidade, 1 fonte] |

- **Velocidade no mesmo Mac (M5 Max, oMLX):** o Qwen4 `oQ8e` fez 149 tok/s com 5.793 tok/s de prefill, em 57.8 GB. O Flash-Next `oQ4e` fez 114 tok/s com 2.183 tok/s de prefill, em 100.3 GB [comunidade, 1 fonte]. O Qwen4 escreve 1.7–2× mais tokens, então o tempo e a energia por tarefa empatam.
- **Engine conta.** No oMLX, o Qwen4 raciocinou até o limite de 65K e não escreveu código no Aider. No llama.cpp, o mesmo teste deu 70.3 [comunidade].

### Onde a web contradiz o rig

| Rig ([medido-no-rig]) | Web | Leitura |
|---|---|---|
| Decodificação 196–217 contra 112–114 tok/s (1.8×) | oMLX no M5 Max: 1.3×. llama.cpp num M4 Max, Q4, sem MTP: 72 tok/s | O Splash com DFlash2 deixa o Qwen4 mais rápido aqui que nas outras fontes |
| HumanEval 160 contra 155 | paridade | a diferença de 5 questões é ruído |
| GPQA 38 e 42 contra 43 de 50 | 86.9 contra 91.7 | mesma direção |
| Tool calls 19/20 com `fp0`, 7/20 com `fp1` | piora com `presence_penalty` alto [fabricante]; loops com teto curto [comunidade] | a sonda do rig usou `--max-tokens 2048`, e a Qwen recomenda até 131072 de resposta (§6). O `fp1` fica fora da recomendação dos fabricantes; o único erro em `fp0` foi um corte em 2048 |
| `q4` = `UD-Q4_K_M` em `xhigh` | as vitórias do Qwen4 usam Q6 ou Q8; `xhigh` gasta mais que `high` sem ganho claro | o rig pode ter medido o Qwen4 abaixo do que ele entrega |

## 6. Parâmetros recomendados pelos fabricantes (levantados em 09/12)

Fontes: os cards e os `generation_config.json` de `Qwen/Qwen4-35B-A3B`, `Qwen/Qwen3.8-Flash-Next`, `Egzakta/Kvark-Sparkle-2.1-35B-A3B` e do GGUF dele, o card do `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF`, o card do `headroomlabs/LeanQwen-35B-A3B-GGUF`, e o card e a página de docs da Unsloth para o Qwen4 [fabricante].

| peso | esforço | temperature | top_p | top_k | min_p | presence | repetition | saída |
|---|---|---|---|---|---|---|---|---|
| Qwen4-35B-A3B (Qwen e Unsloth) | `high` (padrão); níveis `xhigh`, `high`, `low`, `off` | 1.0 | 0.95 | 20 | 0 | 0 | 1.0 | até 131072 de resposta e 262144 de raciocínio em tarefas de agente |
| Qwen4 sem thinking (`off`) | — | 0.7 | 0.80 | 20 | 0 | 1.5 | 1.0 | — |
| Qwen3.8-Flash-Next (base do `k2`) | `xhigh` (padrão); níveis `xhigh`, `medium`, `low` | 1.0 | 0.95 | 20 | 0 | 0 | 1.0 | igual ao Qwen4; nativo 262144, YaRN acima disso |
| Swift-1.5 Flash-Next (`k2`) | avaliado em `xhigh` | 1.0 | 0.95 | 20 | 0 | 0 | 1.0 | avaliado com contexto de 262144 |
| Kvark-Sparkle-2.1 | `high` (padrão); níveis `off`, `low`, `high`, `xhigh` | 1.0 em tarefas gerais; 0.6 em agentes de código, com `high` explícito | 0.95 | 20 | — | — | — | 32768 na avaliação; 64K nos runs do OpenCode |
| LeanQwen-35B-A3B | não declarado | 0.6 (Modelfile do Ollama) | não declarado | não declarado | — | — | — | não declarado |

- **Penalidades.** A Qwen permite `presence_penalty` de 0 a 2 contra repetição, mas avisa que um valor alto pode misturar idiomas. A Unsloth usa `min_p 0.01` e `presence_penalty 1.5` só nos quants de 1 e 2 bits, que entram em loop. Para Q6+, a penalidade fica em 0.
- **Raciocínio preservado.** O Qwen4 e o Qwen3.8 mantêm o thinking dos turnos anteriores por padrão (`preserve_thinking`).
- **Esforço em agentes.** A Qwen avisa que um esforço menor nem sempre encurta uma tarefa de agente, porque gera mais erros e retries.
- **Sparkle em agentes.** A Egzakta pede um guarda contra loop de tool calls no harness.
- **Draft.** A Unsloth recomenda o MTP com profundidade 2 no llama.cpp. O Splash usa o DFlash2, e o draft só muda a velocidade.
- **O que muda no rig.** A campanha de 12/2026 usou um teto de 2048 na sonda de tool calls, 32768 nos harnesses, o perfil `fp1` e o Qwen4 em `xhigh`. A campanha nova usa os valores desta tabela em todos os braços ([plano, §3.1](../bench/qwen4-vs-flashnext-2026-12/plan.md#31-parâmetros-recomendados-pelos-fabricantes-levantados-em-0912)).

## Não verificado

- Se o Splash 1.7.8 carrega o `UD-Q8_K_XL` e o `UD-Q6_K_XL` no rig. As notas da 1.7.6 dizem que os 22 quants da Unsloth carregam, mas ninguém testou aqui.
- A qualidade de qualquer build MLX ou oQ em Q6+.
- Algum benchmark do Swift 1.5 publicado fora deste repo.
- Algum benchmark independente do Sparkle 2.1.
- A taxa de vazamento de idioma em português.
- Os valores de top_p e top_k do LeanQwen: o card só declara a temperatura.
- Que valores de sampling cada harness manda: o Splash usa o `--sampling-default` só quando o request não manda nenhum.
- Números oficiais do Qwen4 para LiveCodeBench, SWE-bench, BFCL e RULER. O card publica a tabela só como imagem.

## Fontes

Quants:
- [Unsloth — Qwen4 guide](https://unsloth.ai/docs/models/qwen4), lido pela cópia em [AgentsPulse](https://agentspulse.github.io/tutorials/qwen-4-35b-a3b-benchmarks/)
- [bartowski/Qwen4-35B-A3B-GGUF](https://huggingface.co/bartowski/Qwen4-35B-A3B-GGUF)
- [SolsticeAI/Qwen4-35B-A3B-GGUF](https://huggingface.co/SolsticeAI/Qwen4-35B-A3B-GGUF)
- [computingforgeeks — Run Qwen4-35B-A3B locally](https://computingforgeeks.com/run-qwen4-35b-a3b-locally/)
- [lilting.ch — Qwen4-35B-A3B on EVO-X2 and M1 Max](https://lilting.ch/en/articles/qwen4-35b-a3b-evo-x2-m1max-test)
- [r/LocalLLM — Underwhelmed by Qwen4 35b so far](https://www.reddit.com/r/LocalLLM/comments/1ycimow/)

Versões menos verbosas:
- [Egzakta/Kvark-Sparkle-2.1-35B-A3B](https://huggingface.co/Egzakta/Kvark-Sparkle-2.1-35B-A3B)
- [Egzakta/Kvark-Sparkle-2.0-35B-A3B](https://huggingface.co/Egzakta/Kvark-Sparkle-2.0-35B-A3B)
- [LPFchan/Qwen4-35B-A3B-Multilingual-Fix-LoRA](https://huggingface.co/LPFchan/Qwen4-35B-A3B-Multilingual-Fix-LoRA)
- [CarlKho-Minerva/qwen4-short-thinking](https://github.com/CarlKho-Minerva/qwen4-short-thinking)
- [Classmethod — DGX Spark first touch](https://dev.classmethod.jp/en/articles/dgx-spark-qwen4-35b-a3b-first-touch/)
- [ukisai no Hugging Face](https://huggingface.co/ukisai)
- [r/LocalLLaMA — anúncio da ukisai](https://www.reddit.com/r/LocalLLaMA/comments/1yb7r6w/)
- [r/LocalLLaMA — loops em `xhigh`](https://www.reddit.com/r/LocalLLaMA/comments/1ydvapb/)
- [r/LocalLLM — teto de raciocínio](https://www.reddit.com/r/LocalLLM/comments/1yekyjt/)

Casos de uso:
- [Akita — LLM open-source benchmark: Qwen 4 35B](https://akitaonrails.com/en/2026/12/04/llm-open-source-benchmark-qwen-4-35b-the-new-champion/)
- [r/LocalLLaMA — Qwen4-35B benchmarks, evaluations, stats](https://www.reddit.com/r/LocalLLaMA/comments/1ycdxl0/)
- [r/LocalLLaMA — Qwen4-35B is insane (Gear City)](https://www.reddit.com/r/LocalLLaMA/comments/1yfl493/)
- [r/LocalLLM — Qwen 4 35B vs Qwen 3.8 Flash Next (Rubik)](https://www.reddit.com/r/LocalLLM/comments/1ydjcaf/)
- [r/LocalLLaMA — Qwen 4 35B first pelican](https://www.reddit.com/r/LocalLLaMA/comments/1ycd825/)
- [r/Qwen_AI — Blender MCP](https://www.reddit.com/r/Qwen_AI/comments/1yf16u9/)
- [r/LocalLLM — animation tests](https://www.reddit.com/r/LocalLLM/comments/1yeuij6/)
- [r/LocalLLaMA — BF16, FP8, Strata e GGUF](https://www.reddit.com/r/LocalLLaMA/comments/1yedmpg/)
- [r/LocalLLM — Qwen4 is NOT equal to Flash Next](https://www.reddit.com/r/LocalLLM/comments/1yf3wa4/)
- [MindStudio — Qwen4-35B-A3B local test](https://www.mindstudio.ai/blog/qwen4-35b-a3b-local-test)
- [Kingy — benchmarks, pricing, specs](https://kingy.ai/blog/qwen4-35b-a3b-benchmarks-pricing-specs/)
- [HN 50755448](https://news.ycombinator.com/item?id=50755448)
- [yi-sudo/qwen4-langfix](https://github.com/yi-sudo/qwen4-langfix)

Benchmarks:
- [Qwen/Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B)
- [Qwen/Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next)
- [Artificial Analysis — Qwen4-35B-A3B](https://artificialanalysis.ai/models/qwen4-35b-a3b)
- [Artificial Analysis — Qwen3.8 Flash-Next](https://artificialanalysis.ai/models/qwen3-8-flash-next)
- [atomicagent — Qwen 4 35B vs Qwen 3.8 27B](https://atomicagent.io/blog/qwen-4-35b-a3b-vs-qwen-3-8-27b/)
- [r/LocalLLaMA — TB2.0, SWE-bench e LongSWE pareados](https://www.reddit.com/r/LocalLLaMA/comments/1ydjmg7/)
- [r/LocalLLM — benchtest no M5 Max](https://www.reddit.com/r/LocalLLM/comments/1ycuyn5/)
- [r/LocalLLaMA — thread de veredito](https://www.reddit.com/r/LocalLLaMA/comments/1yet7o6/)
- [r/LocalLLaMA — codebase corporativa](https://www.reddit.com/r/LocalLLaMA/comments/1ye2ftf/)
- [modelfit — Qwen3.8 Flash-Next open weights](https://modelfit.io/blog/qwen38-flash-next-open-weights/)
