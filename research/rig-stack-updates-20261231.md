# Stacks do rig: o que mudou entre 26/12 e 31/12/2026, e o que merece teste

**Nada justifica trocar o driver diário agora.** Os autores do Flash-Next base e do Swift 1.5 não publicaram versão nova. Quatro novidades merecem teste: o **Kvark Sparkle 2.2** para o slot 1/c do Qwen4, o **Hy4.1-Flash no Sushi 2.0.0**, a **qualidade do NemoChonk-Nano no Splash 1.9.3** e o **Muse Glimmer 1.5**. As duas últimas já têm registro no repositório.

| novidade | registro | pergunta |
|---|---|---|
| Kvark Sparkle 2.2 | ideia `qwen4-kvark-22` em [backlog.yaml](../bench/backlog.yaml) | A 2.2 é melhor que a 2.1 no slot 1/c? |
| Hy4.1-Flash | ideia `hy41-flash-sushi2` em [backlog.yaml](../bench/backlog.yaml) | O modelo serve no rig, a uma velocidade útil? |
| NemoChonk-Nano no Splash 1.9.3 | ideia `nemochonk-splash193-quality` em [backlog.yaml](../bench/backlog.yaml) | O Splash mantém os acertos e as tool calls do oMLX? |
| Muse Glimmer 1.5 | campanha [muse-glimmer-2026-12](../bench/muse-glimmer-2026-12/plan.md), `approved` | O modelo é rápido e bom o bastante? |

**Procedência.** Buscas de 31/12 na web, no Reddit (r/LocalLLaMA, r/LocalLLM, r/Qwen_AI, r/MacStudio), na API do GitHub e na API do Hugging Face. **Fabricante** é o autor do modelo, do pack ou do engine. **Terceiro** cobre issue e Reddit. **Nenhum teste rodou no rig para esta nota.** O estado do rig foi lido por SSH em 31/12, sem mudança.

## Resumo por stack

| stack | no rig | último em 31/12 | impacto |
|---|---|---|---|
| Splash | 1.9.2 (slots do Qwen4 e do Flash-Next) | [1.9.3](https://github.com/incoai/splash/releases/tag/1.9.3) (28/12) | sem pressa: as notas não citam ganho do Flash-Next no M4 |
| oMLX | 0.8.8 (slots do NemoChonk) | [0.8.9](https://github.com/jundot/omlx/releases/tag/v0.8.9) estável; [0.8.10.dev2](https://github.com/jundot/omlx/releases/tag/v0.8.10.dev2) (30/12) | esperar a 0.8.10 estável |
| Sushi | não instalado | [2.0.0](https://github.com/beamivalice/sushi/releases/tag/v2.0.0) (31/12) | primeira 2.x estável; não usa mais o MLX |
| mlx-serve | 26.10.3 (rollback) | 26.12.6 estável; 27.1.1-pre-release.1 (28/12) | notas da prévia não analisadas |
| Pack do Qwen4 base | Unsloth `3260a77` (slot 0/o) | [`e1bd236`](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF), Dynamic v3.5 (28/12) | não trocar sem teste |

**Splash 1.9.3 (fabricante, [notas](https://github.com/incoai/splash/blob/1.9.3/docs/release-notes/1.9.3.md)).**

- Traz o Mistral 5 Nano (NemoChonk-Nano) e corrige tools estritas.
- No Qwen4, um prompt de cerca de 115 tokens dá o primeiro token 16 a 18% antes, também num M4 de 16 GB.
- O cache em SSD passa a ser cifrado. Um cache persistente começa vazio uma vez, e o de versões anteriores é apagado.
- O log passa a ter a data antes da hora. Um script que lê o log precisa de conferência.
- O Muse Glimmer com effort `none` raciocina em `low`.

**Unsloth Dynamic v3.5.** O fabricante afirma mais acerto e 10 a 20% menos raciocínio que outros quants. No `UD-Q8_K_XL`, o arquivo dos experts mudou (40,5 GB para 41,7 GB) e o da tabela n-gram é igual. O slot 0/o é a referência de qualidade, então uma troca pede uma nova medida da referência.

## Kvark Sparkle 2.2 (Qwen4-35B-A3B)

- **Pesos (fabricante).** Publicado em 31/12, Apache 2.0. O [GGUF](https://huggingface.co/Egzakta/Kvark-Sparkle-2.2-35B-A3B-GGUF) em `b71d86a` tem `Q8_0` de 60,0 GB, contra 49,9 GB da 2.1. Há um [draft DFlash2 próprio](https://huggingface.co/Egzakta/Kvark-Sparkle-2.2-35B-A3B-DFlash2).
- **Afirmação (fabricante).** O [card](https://huggingface.co/Egzakta/Kvark-Sparkle-2.2-35B-A3B) diz que a 2.2 supera o Qwen4 base em todos os harnesses testados.
- **Contraponto (terceiro).** [Um usuário](https://www.reddit.com/r/LocalLLaMA/comments/1yy3iox/kvarksparkle2235ba3b_qwen4_finetune_update_for/) comparou as duas no Splash 1.9.3, num M5 Max, e ficou com a 2.1:

| medida | 2.1 (`Q4_K_M`) | 2.2 (`UD-Q4_K_XL`) |
|---|---|---|
| Acertos em 30 questões, effort `xhigh` | 20 | 17 |
| Tokens de saída nas 30 questões | 261 mil | 340 mil |
| Tarefa em Rust no OpenCode, duas execuções | 33 e 20 min | parou no limite de 60 min nas duas |

  A amostra é pequena, os quants e os drafts são diferentes, e o ruído não foi medido.
- **Sampling.** O card pede temperatura 0.6 em agentes de código e 1.0 no uso geral. O slot usa 1.0.
- **Slot 3/uc.** Nenhum LoRA da 2.2 foi achado. O slot depende do LoRA da 2.1 e continua nela.

## Hy4.1-Flash no Sushi 2.0.0

- **Modelo (fabricante).** Tencent, [card](https://huggingface.co/tencent/Hy4.1-flash): 155,5B parâmetros mais 63,5B da tabela n-gram, 12B ativos, 1M de contexto, imagem e texto, licença própria da Tencent. Effort `high` (padrão) ou `no_think`; temperatura 0.9 e top_p 1.0.
- **Engine (fabricante).** O Sushi 2.0.0 declara suporte do modelo a M1–M4, e pede macOS 26.2 ou mais novo.

| pack (fabricante) | revisão | em disco | pesos fora da tabela n-gram | Mac indicado |
|---|---|---|---|---|
| [4 bpw](https://huggingface.co/beamster/Hy4.1-Flash-Sushi-STQ) | `7d91a87` | 146,0 GB | 81,3 GB | 96 GB ou mais |
| [2,25 bpw](https://huggingface.co/beamster/Hy4.1-Flash-Sushi-STQ-2.25bpw) | `43464ca` | 112,6 GB | 47,9 GB | 64 GB ou mais |

- A nota de 26/12 dava 104,8 GB ao pack de 2,25 bpw: o valor é em GiB, e a nota foi corrigida.
- A tabela n-gram fica no SSD. O KLD contra o original é 0,015 no pack de 4 bpw e 0,072 no de 2,25 bpw.
- **Velocidade (fabricante).** Num M5 Ultra de 256 GB, o pack de 4 bpw gera 102 tok/s a 128K. Nenhuma fonte achada mede um M4 Max.

## NemoChonk-Nano

- **Tool calls no Splash 1.9.3 (terceiro).** O [#1657](https://github.com/incoai/splash/issues/1657) relata 17 tool calls com JSON inválido numa sessão de 292, com o GGUF `UD-Q8_K_XL`. O slot usa outro pack, oQ4e. A causa não está definida. O tool-eval-bench da ideia `nemochonk-splash193-quality` cobre esse risco.
- **Velocidade no M4 Max (terceiro).** O [#1610](https://github.com/incoai/splash/issues/1610) mede 92 tok/s numa requisição e 79 tok/s a 146K, com `IQ3_XXS` num M4 Max de 64 GB.

## Muse Glimmer 1.5

- **A favor (terceiro).** Um [teste num M5 Ultra](https://www.reddit.com/r/MacStudio/comments/1yv2qjq/2_weeks_tuning_a_mac_studio_m5_ultra_256gb_for/) com 8 tarefas novas de código e 16 execuções por modelo dá 81,2 ao Muse, 70,3 ao Flash-Next e 69,5 ao Qwen4. Os três packs são sem recusa.
- **Risco para a triagem.** No mesmo teste, o decode do Muse é 122 tok/s, contra 228 do Flash-Next. O limite de 1,5x do turno pode falhar.
- **Quantização.** Ali, o Q6 faz 72,1 e o Q4 faz 57,0, os dois da mesma versão sem recusa (huihui). A campanha usa o INT4 da Meta, que é outro pack.
- **Contra (terceiro).** [Outro relato](https://www.reddit.com/r/LocalLLaMA/comments/1yx211v/im_confused_why_muse_glimmer_is_getting_so_much/), com o INT4 da Meta, diz que o modelo para cedo em tarefas longas.

## Modelos para acompanhar

| modelo | tamanho | situação em 31/12 |
|---|---|---|
| [Agnes 3.1 Pro](https://huggingface.co/Agnes-AI/Agnes-3.1-Pro) | 147B, 8,3B ativos, mais 51B de n-gram | pesos de 31/12; notas internas do fabricante; suporte no oMLX em [PR aberto](https://github.com/jundot/omlx/pull/7386) |
| [Agnes 3.1 Flash](https://huggingface.co/Agnes-AI/Agnes-3.1-Flash) | 42B, 4,4B ativos, mais 20B de n-gram | pesos de 31/12, Apache 2.0; o fabricante dá 73,5 no DeepSWE 1.1 (61,8 do Qwen4) e 28% de respostas sem alucinação (80% do Qwen4) |
| Nemotron 4 Lightning | 95B, 7B ativos | citado num [PR da NVIDIA](https://www.reddit.com/r/LocalLLaMA/comments/1yv96b6/nvidias_open_draft_pr_names_nemotron_4_lightning/); nenhum peso achado |

**Grandes demais para a memória do rig:** [Ling-3.3-flash](https://huggingface.co/inclusionAI/Ling-3.3-flash) (560B) e [Xing4.1-Flash](https://huggingface.co/XingChen-AGI/Xing4.1-Flash) (285B). O Kimi K3.2 (335B) e o [MiniMax M4](https://onthewire.ai/article/minimax-announces-m4-a-2-74-trillion-parameter-model-it-says-it-will-release-as-) (2,74T) também são, e nenhum peso deles foi achado. A leitura de experts do SSD não foi avaliada para esses quatro.

## Pendências da campanha do DeepSeek 1214

O [plano](../bench/deepseek-1214-sushi-2026-12/plan.md) descreve o rig antes do reinício de 26/12. Dois pontos mudaram:

- **`iogpu.wired_limit_mb` está em 0.** O plano conta com 124518. O rig reiniciou em 26/12 às 13:32, e o [pré-voo do Splash 1.9.2](../bench/splash192-quick-2026-12/results/etapa0-preflight.md) já leu 0 naquela noite. O reinício é a causa provável. O valor precisa voltar antes da campanha.
- **O Sushi 2.0.0 é a primeira versão estável depois do [#1388](https://github.com/beamivalice/sushi/issues/1388).** O relato está fechado como resolvido. Atualização de 01/01: a correção é o commit [`982da5a8`](https://github.com/beamivalice/sushi/commit/982da5a8), que está na 2.0.0, e o plano agora usa a 2.0.0.

O macOS do rig é 26.7.5, e não 26.6.2 como no plano.

## O que não foi verificado

- Se o Splash 1.9.x carrega o Kvark 2.2 em `Q8_0` com o draft próprio. O relato do Reddit usou o `UD-Q4_K_XL`.
- A velocidade e a memória do Hy4.1-Flash num M4 Max.
- Os ganhos que os fabricantes afirmam para a Unsloth v3.5, o Kvark 2.2 e os modelos Agnes.
- As versões de Claude Code, OpenCode e Pi instaladas.
