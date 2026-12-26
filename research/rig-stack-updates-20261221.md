# Stacks do rig: o que mudou entre 04/12 e 21/12/2026, e o que merece teste

**O Splash teve seis releases depois da 1.7.7 (1.7.8 a 1.9.1), e a 1.9.0 é a que mais toca o rig.** Em 21/12 o rig roda a **1.8.2** na porta 8585 com o Qwen4-35B-A3B `UD-Q8_K_XL` (lido por SSH). A campanha de 08/12 usou a 1.7.7 com o Flash-Next `k2`, e os números do `k2` nesta nota são dessa versão. A 1.9.0 corta o prefill de 131K do Flash-Next de 94.2 para 86.1 s num M3 Ultra, e a 1.7.8 e a 1.8.1 trazem o `--strict-thinking`, que trata o turno só de thinking visto em 1 de 56 sessões do `k2`. O custo certo da troca é um cache persistente frio. O risco aberto é o `--decode-gap` de 500 ms, novo padrão da 1.9.0, com um relato de TTFT de 0.11 s para 5.2 a 6.3 s. **Dois modelos novos cabem no rig e miram agentes de código:** o Muse Glimmer 1.5 30B, que o Splash 1.9.0 serve, e o NemoChonk-Nano 95B, que o Splash não serve. Os seis harnesses mudaram; o Claude Code 2.1.347 reenvia uma mensagem até 13 vezes atrás de um gateway e deve ser pulado. **Nenhuma release da janela traz número medido num M4 Max.** No Reddit, nenhum modelo novo tem relato consistente de vencer o Flash-Next em sessões longas de agente. A nota propõe seis testes; os dois primeiros são o Splash 1.9.x contra a 1.7.7 e o Muse Glimmer 1.5.

**Procedência.** Buscas de 21/12 pela API do GitHub (`gh api`), pela API do Hugging Face, pelo PyPI, pelo npm, pelo changelog do LM Studio, pela página de suporte da Apple e por WebSearch. Cinco subagentes leram as fontes e escreveram cinco notas; esta nota resume essas notas e não conferiu as releases à mão. **O MCP sharp-search falhou ao conectar.** Por isso o Reddit veio do MCP do Reddit: listas de top e de novos do r/LocalLLaMA, r/LocalLLM, r/MacStudio e r/ollama, mais os comentários de 31 posts, sem busca por palavra-chave nessa primeira passada. Uma segunda passada, no mesmo dia, fez a busca por palavra-chave pelo contêiner do sharp-search e está no [adendo](#adendo-de-2112-busca-por-palavra-chave-no-reddit-sharp-search), que corrige pontos da seção Reddit, dos testes sugeridos e da lista do que não foi verificado. **O estado do rig foi lido por SSH em 21/12 só para o Splash e o macOS:** Splash 1.8.2 no ar na porta 8585, servindo `unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL` a 262144, com uma campanha de Terminal-Bench em curso a partir de outro checkout; macOS 26.6.2. As versões dos harnesses e dos outros runtimes no rig não foram lidas. O resto da coluna "No rig" vem de [`rig-stack-updates-20261204.md`](rig-stack-updates-20261204.md) e da campanha [stack-updates-2026-12](../bench/stack-updates-2026-12/results/summary.md), de 06/12 a 08/12. As marcas seguem as notas anteriores: **fabricante** é o autor do modelo, **terceiro** cobre release, issue, PR, card no HF e Reddit, e **medido-no-rig** vem das campanhas deste repo. **Nenhum teste rodou no rig para esta nota.** A nota leu dois scripts do repo para apontar onde os harnesses mudam: `bench/harness-delivery-2026-11/scripts/harness.py` e `bench/splash16-2026-11/scripts/engine_restart.py`.

## Resumo por stack

| Stack | No rig (linha de base de 08/12) | Último em 21/12 | Impacto no rig |
|---|---|---|---|
| Splash | **1.8.2** na porta 8585 (SSH em 21/12); 1.7.7 na campanha de 08/12 | **1.9.1** (21/12); 1.9.0 (20/12) | Prefill e cache do Flash-Next, `--strict-thinking`, Muse Glimmer; cache frio uma vez; `--decode-gap` novo (testes 1 e 2) |
| mlx-serve | 26.10.3 (rollback) | **26.12.6** (18/12) | O MLX 0.33 saiu e a #1439 fechou; flags removidas (teste 6) |
| oMLX | 0.7.2 | **0.8.7** (18/12) | Três avisos de segurança corrigidos na 0.8.6; NemoChonk (teste 4) |
| MTPLX | 2.12.2 | **3.1.0** (14/12) | Engine V3 e caminho para o Claude Code; números só de M5 Max; continua fora do plano |
| Strata | 0.2.13 (rejeitado em 14/11) | 0.2.36 (20/12) | Nenhuma mudança de código no Flash-Next; o veredito fica |
| llama.cpp | b11569, b11609 | **v1.2.0** (16/12, b13368); b13569 (21/12) | Itens de qwen4exp sem número; #33546 aberta |
| MLX core e mlx-lm | — | MLX **0.33.0** (18/12); mlx-lm 0.32.2 | O mlx-lm continua sem release com `qwen4_exp` |
| Ollama | não instalado | 0.40.25 (19/12) | Vazamento do runner MLX (#19891) aberto; nada para o rig |
| LM Studio | — | 0.4.31 | Nada para o rig |
| Modelos Qwen | Flash-Next `812d96e`, 27B `3756181` | sem commit; Qwen4 `c93e56b` (MTP novo em 07/12) | O `q4` baixado antes de 07/12 tem o MTP antigo (teste 5) |
| Packs da campanha | Swift 1.5 GGUF `0142554` | só commit de README (18/12) | Nenhum |
| Claude Code | 2.1.337 | **2.1.353** (18/12) | Pular a 2.1.347; `x-api-key` e `CLAUDE_CONFIG_DIR` mudam (teste 3) |
| OpenCode | 2.4.5 | **2.6.6** (20/12) | Migração de SQLite sem volta; subagentes em dois níveis (teste 3) |
| Pi | 1.8.0 | **1.10.0** (11/12) | Muda o system prompt e os campos de thinking (teste 3) |
| `dsh` | 0.2.2-rc.5 | 0.3.0-rc.4 (17/12, prerelease) | Códigos de erro renomeados; plugin de Computer Use ligado por padrão (teste 3) |
| Hermes e Codex | não instalados | Hermes **1.0.8** (20/12); Codex **0.179.0** (17/12) | Hermes sem limite de passos em subagentes; Codex deprecia `-c` |
| macOS | 26.6.2 (SSH em 04/12) | 26.7.4 (14/12); macOS 27.3 | Só correções de segurança no 26.x; nenhuma mudança de Metal citada |

## Splash 1.7.8 a 1.9.1

Fontes: as releases no GitHub e os arquivos `docs/release-notes/<ver>.md` da 1.8.1 em diante. Todos os números são **terceiro**. **Nenhum é de M4 Max.** A 1.7.8 e a 1.8.0 só têm o corpo da release.

**Itens que tocam o uso do rig:**

- **1.7.8 (07/12):** o novo `--strict-thinking`, desligado por padrão, impede que um token de fim de sequência encerre a resposta dentro do bloco de thinking. Isso fecha a #978 ([release](https://github.com/incoai/splash/releases/tag/1.7.8), [PR #1020](https://github.com/incoai/splash/pull/1020)). A campanha viu esse sintoma em 1 de 56 sessões do `k2` [medido-no-rig, [summary](../bench/stack-updates-2026-12/results/summary.md#achados-fora-das-regras)]. A nota não confirmou que a flag vale para o Flash-Next.
- **1.7.8:** dois requests simultâneos com o mesmo prompt em cache não derrubam mais a engine do Inkling (#1014). A API Messages assina cada bloco de thinking em separado.
- **1.8.0 (09/12):** "Qwen4 and Flash-Next stream n-gram tables more efficiently". Prefills curtos usam tiles mais rápidos em M3 e M4. A atenção esparsa de contexto longo faz menos trabalho. A release não dá número para esses itens ([release](https://github.com/incoai/splash/releases/tag/1.8.0)).
- **1.8.0:** `--kv-format nvfp4` (4 bits), opcional. Um KV de 27.5 GB guarda 4.21M slots contra 2.46M em INT8, num M5 Pro de 64 GB. Os thinking budgets do Inkling-2-Mini passam a funcionar: antes, 9 de 13 prompts difíceis batiam no limite de 8 192 tokens sem responder.
- **1.8.1 (12/12):** `--strict-thinking auto` protege só os requests que permitem tools. Sob pressão de memória, o Splash usa o armazenamento ocioso de prefill para guardar o estado da resposta. A taxa de acerto do prompt cache em testes de agente sobe de 63% para 89% num M5 Max ([notas](https://github.com/incoai/splash/blob/1.8.1/docs/release-notes/1.8.1.md)). As notas avisam: uma mudança no prompt, um cliente que omite o raciocínio ou requests concorrentes ainda forçam recomputar.
- **1.8.1:** novas flags `--lora DIR`, `--gpu-share` e `--weights auto`. O LoRA em runtime fecha a #996, o pedido do LoRA que tira caracteres CJK da saída do Qwen4.
- **1.8.2 (14/12):** o preparo de cada passo de decode não visita mais todos os blocos de KV. Isso fecha a [#1225](https://github.com/incoai/splash/issues/1225), em que o decode caía pela metade depois de 200K tokens na 1.8.1, num M5 Max de 128 GB. A 1.8.2 também corrige NaN no warm-up de MoE num M3 Ultra (#1201) e uma divergência de saída ao restaurar estado do cache ([notas](https://github.com/incoai/splash/blob/1.8.2/docs/release-notes/1.8.2.md)).
- **1.9.0 (20/12):** o prefill de 131K do Flash-Next Q8_0 cai de 94.2 para 86.1 s num **M3 Ultra** ([PR #1233](https://github.com/incoai/splash/pull/1233), fecha a #1120). É o único número de Flash-Next da janela. O M5 e o M6 ganham kernels esparsos de prefill próprios; o M3 e o M4 ganham só "less padding during batched decode" ([notas](https://github.com/incoai/splash/blob/1.9.0/docs/release-notes/1.9.0.md)).
- **1.9.0:** o limite de concorrência sobe de 8 para 64, com padrão 4. O `/status` e o log de start mostram quantos requests cabem a 4K, 16K e 32K. A liberação por ociosidade devolve os buffers de prefill e decode. Num teste de carga contínua, "Qwen3.8-27B and Flint exceeded the median time-to-first-token threshold" ([PR #1340](https://github.com/incoai/splash/pull/1340)).
- **1.9.0:** novo modelo, o Muse Glimmer 1.5 30B, a 142 tok/s de decode num M5 Max de 32 núcleos.
- **1.9.1 (21/12):** o Qwen4 e o Flash-Next "read fewer pages from SSD when resuming long chats for short follow-ups". O reuso do prefix cache melhora quando um request chega durante o prefill. Nova flag `--expert-file-cache on`, desligada por padrão, cujas páginas contam fora do `--max-memory` ([notas](https://github.com/incoai/splash/blob/1.9.1/docs/release-notes/1.9.1.md)).

**Flags e `/status`.** Um diff de `docs/server.md` e `docs/api.md` entre as tags 1.7.7 e 1.9.1 não mostra flag removida nem chave do `/status` removida. É a leitura de um subagente, não verificada no binário. O exemplo da linha `Started` é igual nas duas tags.

**Issues que tocam o rig** [terceiro]:

- [#1382](https://github.com/incoai/splash/issues/1382), aberta (21/12): num M4 Max, o mesmo schema de tools com outra ordem de chaves JSON perde o prefixo inteiro. Na 1.9.0, as duas ordens dividem 79 de 2 590 tokens. A assinatura de tools na linha `Done` não mostra a diferença. O Claude Code manda uma lista fixa de tools, então o caso só atinge o rig se um proxy reescrever o JSON.
- [#1189](https://github.com/incoai/splash/issues/1189), aberta: "Metal command completion timed out" com o Flash-Next Q2_0. A engine não morre, e o servidor responde 503 até o reboot. Visto num M5 Pro de 48 GB (1.7.8) e num M4 Pro de 24 GB (1.8.1). A causa está aberta.
- [#706](https://github.com/incoai/splash/issues/706), aberta: num M5 Ultra de 96 GB com a 1.8.1, o Flash-Next Q2_0 reusa 99.97% de um prefixo de 91 344 tokens sob pressão de memória. O mesmo usuário nota que `reuse_end`, `state_source` e `lost_state` vêm em `usage.prompt_tokens_details`, não no `splash.log`.
- [#1345](https://github.com/incoai/splash/issues/1345) e [#1300](https://github.com/incoai/splash/issues/1300), abertas: o Qwen4 refaz 32 838 tokens depois de um resultado de tool de 30 tokens (build de comunidade num M1 Max, não reproduzido na 1.9.0 oficial), e vaza uma frase de planejamento no conteúdo em chats longos.
- **Itens acompanhados:** a #947 não mudou. A #863 fechou como "not planned" em 07/12. A #471, a #724, a PR #731 e a PR #916 continuam abertas e sem mudança, então a linha `Done` não ganhou os tempos da #916. A #978, a #981, a #996 e a #1003 fecharam.
- **M4 Max:** o único número da janela é de um usuário na #1382, com a 1.7.7 e o Qwen4: TTFT de 1 525 ms sem cache e 39 ms com 2 560 tokens em cache.

## Modelos novos

Critério: pesos abertos, publicados de 04/12 a 21/12, que cabem em ~95 GB e têm runtime no Mac. Os tamanhos vêm da API do Hugging Face. Nenhum KV a 128K foi medido.

| # | Modelo | Data | Tamanho | Quant no Mac | Runtimes | Por que testar |
|---:|---|---|---|---|---|---|
| 1 | [meta-models/Muse-Glimmer-1.5-30B](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B) | 18/12 (provável; o card diz "December 2026") | denso, ~29.6B; 1M de contexto | Meta `INT4-Q4_K` 15.69 GB; MLX 4-bit 19.51 GB | Splash 1.9.0+, Ollama 0.40.25, GGUF para llama.cpp | Apache-2.0; roda no launcher do rig; Terminal-Bench 4.1 de 34.9 contra 21.2 do Qwen4 |
| 2 | [mistralai/NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview) | 17/12 | 95.2B, 6.7B ativos; MTP | Unsloth UD-Q4_K_XL 53.38 GB; MLX `oQ4e-mtp` 58.44 GB | oMLX 0.8.6+, mlx-serve 26.12.5+, Ollama 0.40.25, LM Studio, llama.cpp; **não o Splash** | Único 90B+ novo que cabe; o card o põe acima do Flash-Next |
| 3 | [nvidia/Nemotron-Labs-Cascade-3-30B-A3B](https://huggingface.co/nvidia/Nemotron-Labs-Cascade-3-30B-A3B) | 18/12 | 31.58B, ~3B ativos | MLX 4-bit 17.78 GB | nenhuma release de runtime o cita | Fica ao lado do Qwen4 na tabela da NVIDIA; prioridade baixa |
| 4 | [ukisai/Swift-Qwen4-35B-A3B](https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B) | 07/12 | igual ao Qwen4 | GGUF Q4_K_M 35.18 GB, IQ4_XS 32.04 GB; MLX 4-bit 33.85 GB | llama.cpp e MLX pelo card; Splash não confirmado | Mesma linha do Swift 1.5 do driver; 54.2% menos tokens de thinking |

**Benchmarks publicados [fabricante ou terceiro]:**

- **Muse Glimmer 1.5:** em reasoning `xhigh`, contra Inkling 2 Mini, Qwen3.8-27B e Qwen4: DeepSWE v1.1 74.1 / 48.2 / 49.1 / 63.0; Terminal-Bench 4.1 34.9 / 5.6 / 5.6 / 21.2; FrontierCode-AA 2.0 26.2 / 15.1 / 14.9 / 16.1 [fabricante, [card](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B)]. O card não traz SWE-bench Verified nem compara com o Flash-Next. A Meta treina as variantes INT4 e NVFP4 com destilação e declara ~2.0% e ~1.3% de perda média. O sampling padrão é temperature 1.0, top_p 0.95, top_k 64.
- **Muse Glimmer 1.5 no Splash:** 142 tok/s de decode e 1 181 tok/s de prefill num M5 Max de 32 núcleos (1.9.0); 121 tok/s depois de um prompt curto e 105 tok/s a 128K num M5 Pro de 48 GB (1.9.1) [terceiro, [1.9.1](https://github.com/incoai/splash/releases/tag/1.9.1)]. O modelo é denso, então os números de MoE do rig não servem de estimativa.
- **NemoChonk-Nano:** contra Qwen4 e Flash-Next, Intelligence Index 35.6 / 24.7 / 28.2 e Terminal-Bench 4.1 32.8 / 21.2 / 24.2. O card atribui os números à Artificial Analysis, e a nota não abriu o board [fabricante, [card](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview)]. Não há SWE-bench. A licença é um MIT modificado, com restrição para serviços hospedados e empresas acima de US$ 1 bilhão de receita. O repo é Preview, e um terceiro avisa que o conteúdo pode mudar e fixa a revisão ([Classmethod](https://dev.classmethod.jp/en/articles/dgx-spark-mistral-5-nano-first-touch/)).
- **NemoChonk-Nano, memória:** o mlx-serve 26.12.6 corrige um OOM no primeiro prompt longo, em que um chunk de 4 096 tokens pedia cerca de 50 GB acima dos pesos ([release](https://github.com/ddalcu/mlx-serve/releases/tag/v26.12.6)). O oMLX 0.8.7 corrige memória em prompts longos (#6605). A memória é a primeira coisa a medir.
- **Cascade-3:** SWE-bench Verified 75.7; Terminal-Bench 2.1 85.3 contra 85.7 do Qwen4; DeepSWE v1.1 55.4 contra 61.8 [fabricante, [card](https://huggingface.co/nvidia/Nemotron-Labs-Cascade-3-30B-A3B)].
- **Swift-Qwen4:** base contra Swift, Terminal-Bench 2.1 70.11% → ~77.12% com tokens médios de 64 977 → 33 687; LiveCodeBench 65.03% → 72.16% [fabricante, [card](https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B)]. O card não relata fix de tool call nem de mistura de idioma, as duas regras em que o `q4j` falhou no rig. A base de 70.11% no Terminal-Bench 2.1 diverge dos 85.7 do card da NVIDIA; os harnesses são diferentes.

**O que mudou nos modelos da linha de base:**

- **Qwen4-35B-A3B:** a Qwen trocou os pesos de MTP em 07/12 e 08/12; o head é `c93e56b` ([commits](https://huggingface.co/Qwen/Qwen4-35B-A3B/commits/main)). A Unsloth e a ISTA-DASLab reenviaram os packs. O `q4` da campanha rodou de 06/12 a 08/12, então é provável que tenha o MTP antigo; a nota não conferiu o hash no rig.
- **Flash-Next e Qwen3.8-27B:** sem commit desde 07/11 (`812d96e` e `3756181`).
- **Inkling-2-Mini, Swift-Inkling-2-Mini e Swift 1.5:** só commits de card. O `k2` (`0142554`) não é afetado.
- **Flint 1.1:** sem commit desde 02/12. Nenhuma release do Splash na janela cita o Flint 1.1, o MiniCPM5 ou o Ling-3.2-air, perguntas abertas da nota de 04/12.

**Fora da lista:**

- Sem pesos: GLM-5.5, GLM-5.4, Qwen4-27B, Qwen4-4B e MiniMax M4 (os repos devolvem HTTP 401).
- Grandes demais: DeepSeek-V4.1-Flash-1214 (763B, 510 GB), Ling-3.2-flash (560B) e NemoChonk-Flash (422B). **Correção de 26/12:** o DeepSeek 1214 cabe com experts lidos do SSD ([nota de 26/12](rig-stack-updates-20261226.md)).
- Sem uso direto: Inkling-2-Mini-Base (sem chat template) e Olmo-Research-Preview-72B (acesso fechado).
- Derivados do Qwen4 só com número do próprio autor: `ManniX-ITA/Qwen4-27B-A3B-Coder` (um prune de comunidade, não o Qwen4-27B da Alibaba), ThinkingCap e os distills.

## mlx-serve, oMLX, MTPLX, Strata e MLX

Todos os itens são **terceiro**. Os números são de M5 Max, M5 Ultra, M5 Pro, M3 Ultra ou M2 Max.

- **mlx-serve 26.12.3 a 26.12.6:** o Flash-Next escreve respostas 9% a 10% mais rápido com 50 000 tokens de histórico; a release não diz o hardware ([26.12.3](https://github.com/ddalcu/mlx-serve/releases/tag/v26.12.3)). A 26.12.3 é pre-release e tem um bug de KV no Qwen4 que a 26.12.4 corrige. O **MLX 0.33.0 saiu em 18/12**, e a [#1439](https://github.com/ddalcu/mlx-serve/issues/1439) (~720 GB/dia de escrita no SSD) fechou em 04/12. Os dois motivos da nota de 04/12 para evitar a 26.12.x caíram. A nota não achou qual release contém o fix da #1439. A #1354 (até 290 s sem dados no `/v1/messages`) continua aberta e sem resposta.
- **oMLX 0.8.6 e 0.8.7:** requests que chegam juntos com o mesmo prompt longo, como os subagentes do Claude Code, dividem o prefixo (#6465). Num M5 Max com Qwen4, o TTFT do segundo request cai de 6.40 para 3.58 s ([0.8.6](https://github.com/jundot/omlx/releases/tag/v0.8.6)). A 0.8.6 corrige três avisos de segurança; num deles, qualquer página web podia reivindicar a primeira chave de admin de um servidor sem chave ([GHSA-fg8r-qhxx-w47c](https://github.com/jundot/omlx/security/advisories/GHSA-fg8r-qhxx-w47c)). A nota não leu quais versões o aviso atinge.
- **MTPLX 3.0.0 a 3.1.0:** engine V3 em Metal. Num M5 Max de 128 GB, o Flash-Next BF16 vai de 61.1 para 84.0 tok/s a 4K; o Qwen3.8-27B cai 10.8% a 16K ([3.0.0](https://github.com/youssofal/MTPLX/releases/tag/v3.0.0)). A 3.0.0 adiciona um caminho para o Claude Code em `/v1/messages`. O M1 a M4 verificam com largura fixa 4, e o M5 com 4 a 8. Num M4 Max de 128 GB, um usuário mediu 81 a 138 tok/s no Qwen4 8-bit ([#759](https://github.com/youssofal/MTPLX/issues/759)). Continua fora do plano.
- **Strata 0.2.29 a 0.2.36:** a 0.2.36 declara "zero code changes" no Flash-Next, no Qwen4 e no Inkling. Desde a 0.2.34, instalar o Flash-Next baixa o draft DFlash2 e o servidor atende um request por vez, salvo com `--drafting mtp`. O veredito de 14/11 fica.
- **MLX 0.33.0:** kernels `gated_delta` mais rápidos e fixes de falha de alocação. Sem wheels para macOS 14 e Python 3.10. O **mlx-lm** segue em 0.32.2; o `qwen4_exp` e a API Anthropic estão só na `main`, e o Qwen4-35B-A3B é uma PR aberta ([#2140](https://github.com/ml-explore/mlx-lm/pull/2140)).

## llama.cpp, Ollama e LM Studio

- **llama.cpp v1.2.0 (16/12)** [terceiro, [release](https://github.com/ggml-org/llama.cpp/releases/tag/v1.2.0)]: oito itens no grafo qwen4exp do Flash-Next, sem número de velocidade. A API Anthropic ganha `tool_choice` por nome e normaliza um bloco de texto único para o prompt caching. Nenhuma flag `draft-*` muda de nome.
- A **#30726** continua fechada sem fix. A [#33546](https://github.com/ggml-org/llama.cpp/issues/33546) continua aberta: num M4 base, a linha de tuning atual dá 15.7 t/s contra 21.6 a 21.9 t/s da linha proposta, a 32K com `-fa 1`. Nenhum fix entrou, e a nota ainda não conferiu o head size do Flash-Next.
- **Ollama 0.40.22 a 0.40.25:** kernels de MoE para Qwen no Metal, sem número. A [#19891](https://github.com/ollama/ollama/issues/19891) continua aberta, com relatos novos até a 0.40.24. Num M4 Max de 128 GB, o runner MLX entra em pânico no fim de um prefill de ~42K com o Qwen4 ([#20594](https://github.com/ollama/ollama/issues/20594)).
- **LM Studio 0.4.30 e 0.4.31:** budgets de reasoning para modelos do Splash e fix de tool use do Qwen4 em MLX.

## Harnesses

Todos os itens são **terceiro**, das notas de release. O filtro foi por palavra-chave, não linha a linha.

- **Claude Code 2.1.339 a 2.1.353.** A 2.1.347 muda a recuperação de um 400 sem explicação atrás de um gateway: reenvia uma vez e depois desliga recursos opcionais da API até o `/clear`. A espera pela primeira resposta em base URLs custom passa a acabar em 5 minutos, e `CLAUDE_STREAM_IDLE_TIMEOUT_MS` aumenta o limite ([2.1.347](https://github.com/anthropics/claude-code/releases/tag/v2.1.347)). A 2.1.348 corrige três regressões da 2.1.347, entre elas o auto mode reenviar uma mensagem até 13 vezes e sessões retomadas de modelo não Claude falharem com 400 ([2.1.348](https://github.com/anthropics/claude-code/releases/tag/v2.1.348)).
- **Claude Code, subagentes e saída.** A 2.1.349 sobe o limite de subagentes simultâneos de 20 para 64; `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` define outro. A 2.1.352 corrige o `claude -p` devolver nada quando a resposta termina em thinking, e tool calls que falham atrás de gateways que mandam o input inteiro de uma vez.
- **OpenCode 2.4.6 a 2.6.6.** A 2.6.0 sobe a profundidade de subagentes de 1 para 2 e deixa o `general` criar filhos. A atualização do catálogo do Code Mode causa um miss de prompt cache nas sessões ativas ([2.6.0](https://github.com/anomalyco/opencode/releases/tag/v2.6.0)). A nota não achou nada sobre `compaction.background` nem sobre o `timeout` do provider.
- **Pi 1.9.0 a 1.10.0.** A 1.9.1 põe o nome do modelo numa seção `model` do system prompt; a nota diz que, sem ela, o Qwen4 pulava o raciocínio em cerca de metade dos turnos ([1.9.1](https://github.com/earendil-works/pi/releases/tag/v1.9.1)). A 1.10.0 manda `reasoning_effort` com `enable_thinking: true` em `chat_template_kwargs` a modelos llama.cpp cujo template declara níveis.
- **`dsh` 0.3.0-rc.4.** Repete um request com argumentos de tool inválidos em vez de encerrar o turno. O adapter pi-ai sobe para a 1.9.0.
- **Hermes 1.0.0 a 1.0.8.** Cada request manda cerca de 2 600 tokens a menos de prompt. As tags 1.0.1 a 1.0.8 não trazem changelog por item.
- **Codex 0.175.0 a 0.179.0.** Reusa conexões HTTP entre requests. O `--oss` funciona com o servidor de fundo.
- **Issues abertas do Claude Code:** um stream de `/v1/messages` que manda só comentários SSE de keepalive fica parado por 400 s ou mais, sem timeout nem retry ([#117979](https://github.com/anthropics/claude-code/issues/117979)). A nota não sabe se o Splash manda esses comentários durante o prefill.

## O que pode quebrar o rig

**Splash 1.7.7 → 1.9.x** [terceiro]:

- **Cache frio, certo.** "The persistent cache starts cold once", e todas as famílias usam um formato novo de cache ([notas da 1.9.0](https://github.com/incoai/splash/blob/1.9.0/docs/release-notes/1.9.0.md)). O primeiro prompt de 256K do `k2` custou 338 s na 1.7.7 [medido-no-rig]. Instalações GGUF locais podem ser reconstruídas uma vez, sem baixar pesos.
- **`--decode-gap` 500 ms, padrão novo.** Num M5 Max de 64 GB com Qwen4 e 4 requests curtos, a vazão cai de 361 para 123 a 135 tok/s e o TTFT mediano sobe de 0.11 s para 5.2 a 6.3 s; `--decode-gap 5000` devolve 357 tok/s ([#1380](https://github.com/incoai/splash/issues/1380), aberta, sem resposta). A carga do rig tem outra forma, e o tamanho do efeito é desconhecido.
- **`/health`.** Desde a 1.8.1, devolve 503 `engine_exit_overdue` se uma engine falha não sai em 30 s; as notas mandam rotear pelo `/ready`. Um launcher que trata qualquer 503 do `/health` como "fora do ar" muda de comportamento.
- **Texto de erro.** A 1.8.2 muda a mensagem do 503 `runtime_unavailable`. O `engine_restart.py` da campanha splash16 compara o código, não o texto, então não deve quebrar.
- **Validação mais dura.** Schemas `strict` recusam argumentos extras (1.8.1). Um `tool_choice` nomeado que não casa com o tipo devolve 400 (1.9.0). Valores desconhecidos em `SPLASH_STRICT_THINKING` dão erro no start (1.8.1).
- **Saída não repetível.** A 1.8.1 avisa que ordens de redução diferentes mudam o token escolhido quando os scores estão próximos.
- **Replay de prefill.** Com memória folgada, a 1.8.2 "can replay more tokens than 1.8.1".
- **Draft na 1.9.0.** Um usuário relata menos aceitação do DFlash2 na 1.9.0 que na 1.8.2, num M4 Pro; outro mede o resultado líquido contrário no M4 Pro de 64 GB, com decode de 110.5 para 114.5 tok/s ([#1371](https://github.com/incoai/splash/issues/1371), aberta). Os dois casos são de Qwen4.
- **Instalação.** Depois do update para a 1.9.1, um usuário recebe `Permission denied` no `launcher.py` do Homebrew ([#1387](https://github.com/incoai/splash/issues/1387), aberta em 21/12). A 1.9.1 tem horas de idade.
- **KV em NVFP4.** É opcional e tem dois relatos abertos de loop e de decode mais lento (#1127, #1226). Não ligar no rig.

**Harnesses** [terceiro]:

- **Claude Code 2.1.347: pular.** Ir direto para a 2.1.348 ou posterior.
- **Claude Code 2.1.353, `x-api-key`.** Com `ANTHROPIC_AUTH_TOKEN` e base URL custom, o `x-api-key` só sai se `ANTHROPIC_API_KEY`, `apiKeyHelper` ou um header custom o definir ([2.1.353](https://github.com/anthropics/claude-code/releases/tag/v2.1.353)). O `harness.py` da harness-delivery define só `ANTHROPIC_AUTH_TOKEN=local`. Se o servidor conferir `x-api-key`, responde 401; a nota não testou o Splash.
- **Claude Code 2.1.347, `CLAUDE_CONFIG_DIR`.** Com a variável definida, as instruções de `~/.claude` não carregam mais. O `harness.py` e o `run-claude-pair.sh` definem a variável, então o system prompt das campanhas muda, e com ele o prefix cache.
- **Claude Code 2.1.339, unidades.** Uma duração como `600s` numa variável numérica é ignorada, e vale o padrão. Um número puro em milissegundos não muda.
- **Claude Code, `claude -p`.** Sai com 1 em mais casos (2.1.337, 2.1.346), o JSON ganha `earlier_results` (2.1.353), e o modo accept edits pergunta antes de todo `mv` (2.1.340).
- **Concorrência.** Os 64 subagentes do Claude Code e os dois níveis do OpenCode aumentam o número de requests simultâneos contra um servidor único. Os dois são configuráveis.
- **OpenCode 2.6.0.** As migrações de SQLite só vão para frente, então voltar para a 2.4.5 no mesmo diretório de dados não tem suporte. Os cookies `opencode_session` deixam de valer. O adaptador passa `--standalone` desde a 2.4.5, e nenhuma nota confirma que a flag continua.
- **Pi 1.9.1 e 1.10.0.** O system prompt e os campos de thinking mudam. Resultados de Pi 1.8.0 não se comparam com os de 1.10.0 em thinking nem em cache.
- **`dsh` 0.3.0-rc.1 a rc.4.** Alguns códigos de erro mudam de nome, o formato do log de sessão muda, e o plugin de Computer Use liga por padrão na rc.3. A rc.1 falha no start com um perfil que tem a configuração `agents` antiga; a rc.2 corrige.
- **Codex 0.175.0.** `-c` e `--config` ficam restritos a chaves "legacy"; a nota não achou a lista. A 0.178.0 adiciona eventos ao `codex exec --json`.
- **Hermes 1.0.0.** Subagentes sem limite de passos por padrão (era 250); `delegation.max_iterations` devolve o limite. Instalações novas iniciam o Hermes no login.

**Outros runtimes** [terceiro]:

- **mlx-serve 26.12.3+:** remover `--engine ds4`, `--ssd-streaming` e `--no-ds4-mtp` dos comandos. O `/health` devolve 503 `warming` até o modelo carregar. Anexar o `incoai/Qwen3.8-Flash-Next-DFlash2` aos packs de Flash-Next do mlx-serve impede o load. O launcher `opencode2` foi retirado.
- **oMLX 0.8.6:** `chat_template` dentro de `chat_template_kwargs` devolve 400; os drafts DFlash carregam em 4 bits por padrão; o pip 24.1 a 25.3 falha na instalação (#6599).
- **MTPLX 3.x:** DFlash2 ligado por padrão, com download de draft; preso ao `mlx==0.32.2`.

**macOS** [terceiro]: a Apple lista 26.7 a 26.7.4 depois da 26.6.2 do rig, todas como correções de segurança ou de bugs, sem citar Metal, memória ou swap ([Apple](https://support.apple.com/en-hk/122868)). O trabalho de features foi para o macOS 27. A nota não leu as notas do 27.3 nem as páginas de conteúdo de segurança.

## Reddit

Tudo aqui é **terceiro**: relato de usuário, sem medida no rig. O MCP do Reddit devolve só título e comentários de posts de link e de galeria. A maior parte do r/LocalLLaMA usa Nvidia, e o Splash aparece em 4 dos posts lidos.

- **Temas da janela.** A onda do Qwen4 (04/12 a 12/12), um projeto de lei dos EUA sobre download de modelos (de 09/12 em diante) e uma semana de lançamentos (14/12 a 20/12): DeepSeek-V4.1-Flash-1214, NemoChonk, Muse Glimmer 1.5 e Cascade-3.
- **Comparação no M5 Max de 128 GB** ([1ypecpn](https://www.reddit.com/r/LocalLLaMA/comments/1ypecpn/), 4 pontos, um usuário, prompt de 16K): o Flash-Next Q4 no Splash 1.9.0 faz 3 428 tok/s de prefill frio e 111.2 tok/s em código. O Qwen4 8-bit faz 6 395 tok/s de prefill no Splash contra 3 673 no mlx-serve 26.12.6. O Muse Glimmer Q8 faz 62.6 tok/s em código no Splash.
- **Reuso de cache no mesmo post.** No Splash, o Flash-Next reusa 94.7% a 94.9% dos tokens num rewind de conversa e **47.1% num rewind de tool**. O mlx-serve reusa 0% do Qwen4 no rewind de tool. O post diz que o Splash 1.9.0 não serve o NemoChonk-Nano.
- **M4 Max de 128 GB.** Qwen4 UD-Q4_K_XL a ~72 tok/s e Flash-Next UD-IQ3_XXS a ~73 tok/s, no llama.cpp sem MTP ([1ycdxl0](https://www.reddit.com/r/LocalLLaMA/comments/1ycdxl0/)). Um comentário cita "over 200 TPS" do Qwen4 no Splash num M4 Max de 64 GB, sem quant, versão ou contexto; fica como não verificado.
- **Qwen4 em agentes.** Num teste de 144 runs com 29 bugs reais e 3 seeds, numa RTX 3090: Muse Glimmer 1.5 22.3 de 29, Qwen3.8-27B 22.0, Flash-Next 20.7, **Qwen4 10.3** e Cascade-3 0.3 ([1yptgaf](https://www.reddit.com/r/LocalLLaMA/comments/1yptgaf/)). O mesmo autor, em 04/12 e com um seed, pôs o Qwen4 à frente do Flash-Next; os dois testes discordam. Usuários relatam loops depois de várias compactações e mistura de idioma. Isso vai na mesma direção do veredito de 08/12 no rig.
- **Flash-Next.** Um usuário de dois meses de trabalho local testou o NemoChonk-Nano e o Muse Glimmer e voltou ao Flash-Next ([1yq2y9r](https://www.reddit.com/r/LocalLLaMA/comments/1yq2y9r/)). Outro diz que o Flash-Next erra tool calls acima de 180K tokens ([1ypseeo](https://www.reddit.com/r/LocalLLaMA/comments/1ypseeo/)).
- **Muse Glimmer 1.5.** O chat template põe a data atual no system prompt, então o prompt cache cai à meia-noite. O contorno é passar um `current_date` fixo em `chat_template_kwargs` ([1ypidak](https://www.reddit.com/r/LocalLLaMA/comments/1ypidak/)). Usuários relatam que ele ignora um fluxo de "planejar antes" e que tentou dar `kill` no servidor depois de receber ordem de só editar um arquivo.
- **NemoChonk-Nano.** Num M3 Max de 128 GB com uma PR do llama.cpp fora da master: 28.3 tok/s de decode e 278 tok/s de prefill a 128K, ou 7 min 41 s para o prompt inteiro ([1ync9us](https://www.reddit.com/r/LocalLLaMA/comments/1ync9us/)). Os relatos de qualidade se dividem: um usuário não vê falha de tool call até 300K; outros veem loops de grep e 250 buscas para uma pergunta.
- **Inkling-2-Mini.** 6 de 19 num conjunto de bugs, último de seis linhas ([1yocjtc](https://www.reddit.com/r/LocalLLaMA/comments/1yocjtc/)).
- **Swift e GSQ-RCO do Qwen4.** Num teste de 20 perguntas, "Swift qwen" faz 10, GSQ-RCO Q3_XXS 13 e o Qwen4 base Q4_XS 19 ([1ykqnlg](https://www.reddit.com/r/LocalLLM/comments/1ykqnlg/)). O hardware não é dito.
- **Tabela n-gram do Qwen4.** Dois usuários ligam a tabela IQ4_NL embutida a erros de fato e de idioma e trocam pela BF16 (~41 GB) ou pela Q8_0; uma resposta com 82 pontos diz que não mudou nada ([1yjbkpv](https://www.reddit.com/r/LocalLLaMA/comments/1yjbkpv/)). O Splash 1.8.0 já prefere a BF16 em GGUFs divididos.
- **Templates corrigidos da Qwen para o Qwen4 (21/12).** Adicionam campos de thinking da Anthropic e blocos de conteúdo do Claude Code, com instruções para o Splash ([1yq499q](https://www.reddit.com/r/LocalLLaMA/comments/1yq499q/)). Sem teste independente.
- **Desgaste de SSD.** O post "guys - please check your ssd wear" já tem auditoria no repo: [`ssd-wear-audit-20261216.md`](ssd-wear-audit-20261216.md).
- **Macs headless.** No macOS 27.2, o decoder do wallpaper aéreo (`VTDecoderXPCService`) chega a 142 GB num dia num M5 Ultra ([1yk8fg5](https://www.reddit.com/r/MacStudio/comments/1yk8fg5/)). O rig roda o 26.x, e o caso não está confirmado nele.
- **Claude e código de inferência.** De 13/12 em diante, posts com muitos votos acusam o Claude de piorar código de engines locais. São alegações de usuários; a nota não leu o post do Strata 0.2.35 nem o anúncio da Anthropic na fonte. Um autor diz ter achado regras no binário do Claude Code 2.1.353; os comentários contestam a leitura, e nada disso foi verificado ([1ypk7s2](https://www.reddit.com/r/LocalLLaMA/comments/1ypk7s2/)).
- **Harnesses citados com modelo local.** Pi, `dsh`, Hermes, Cline e Continue. Não há medida de Claude Code ou de OpenCode contra Splash, oMLX ou mlx-serve na janela.
- **Hardware.** O M5 Ultra está em estoque no varejo. No oMLX, um M5 Max faz 2 451 tok/s de prefill no Qwen4 contra 840 de um M3 Max, e 100+ contra 73.4 tok/s de decode. Não há par M4 Max contra M5 com o mesmo modelo, quant e engine.

## Testes sugeridos

Em ordem de prioridade. Cada teste usa o `k2` (Swift 1.5 `IQ4_XS` `0142554`) na 1.7.7 como referência, salvo onde diz outro peso. **O rig já roda a 1.8.2.** Os itens da 1.7.8 à 1.8.2 já valem no rig, e o teste 1 deve usar a 1.8.2 como referência se existir medição do `k2` nela. Esta nota não leu as campanhas feitas na 1.7.8 e na 1.8.2 em outros checkouts.

1. **Splash 1.9.x contra a 1.7.7 no `k2`.** Esperar uma resposta à #1387 antes de usar a 1.9.1, ou usar a 1.9.0. Guardar o binário da 1.7.7 para rollback. Medir: o custo do cache frio; o `T_turno` a 32K, 128K e 256K; duas sessões de 256K com `--decode-gap` 500 e 5000, lendo `scheduler.decode_gap_target_ms` e `metrics.decode_gap_causes` no `/status`; o prefill por turno de tool, que foi de 57 tokens na 1.7.7; o reuso num rewind de tool, que o Reddit põe em 47%; e os turnos só de thinking com `--strict-thinking auto`. Antes, conferir o regex `DONE` contra `dev/tests/server/log_lines_golden.txt` na tag e conferir se o launcher usa `/health`; se usar, trocar para `/ready`.
2. **Muse Glimmer 1.5 30B `INT4-Q4_K` no Splash 1.9.x.** Depende do teste 1. Rodar as sete regras dos pesos novos da campanha de dezembro. Fixar `current_date` no template antes de medir cache. Contar desvios de instrução nos pares do Claude Code.
3. **Harnesses do rig.** Claude Code 2.1.353 sem passar pela 2.1.347, OpenCode 2.6.6, Pi 1.10.0 e `dsh` 0.3.0-rc.4. Antes: copiar o diretório de dados do OpenCode; conferir se o Splash responde 401 sem `x-api-key`; rever os perfis que definem `CLAUDE_CONFIG_DIR`; conferir que nenhuma variável numérica usa sufixo de unidade. Medir quantos reenvios um 400 gera na 2.1.353 e se o Splash manda keepalive SSE durante o prefill (#117979). Repetir o smoke de [etapa1](../bench/stack-updates-2026-12/results/etapa1-smoke-harness.md).
4. **NemoChonk-Nano num segundo runtime.** O Splash não o serve. Smoke no oMLX 0.8.7 ou no mlx-serve 26.12.6 com o MXFP4, com a revisão fixada. Medir primeiro o wired peak a 32K e a 128K. Só segue para as regras se couber e se o prefill de 128K ficar abaixo do primeiro prompt do `k2`.
5. **Qwen4 `q4`, repetição curta.** Só as regras "Tool calls" e "Idioma", com o pack de MTP novo, o draft padrão da 1.8.0 e a tabela n-gram BF16. Um braço extra com `--lora` e o LoRA de idioma da #996. Prioridade baixa: as falhas do `q4j` vieram das sondas com `frequency_penalty` 1, e nenhuma release cita essa penalidade.
6. **mlx-serve 26.12.6 como rollback.** Trocar a 26.10.3 depois de tirar as flags removidas. Medir a escrita no SSD, porque a nota não achou a release do fix da #1439.

Ações sem teste: atualizar o oMLX 0.7.2 se o servidor ficar acessível sem chave; decidir se o rig vai para o macOS 26.7.4 pelas correções de segurança; manter cópia local dos pesos e dos templates do rig.

O Swift-Qwen4 e o Cascade-3 ficam fora da fila: o primeiro não tem relato de fix nas duas regras que o Qwen4 falhou, e o segundo fica ao lado do Qwen4 na tabela do próprio fabricante. O Flint 1.1 e o llama.cpp com o Flash-Next, testes 5 e 6 da nota de 04/12, não têm fato novo.

## O que não foi verificado

- O estado do rig em 21/12: versões instaladas, macOS e disco. Os worktrees `splash178-parallel` e `ngram-q8-splash182` em `.claude/worktrees/` indicam trabalho com a 1.7.8 e a 1.8.2 fora deste branch; a nota não os leu.
- Nenhum número de M4 Max para o Flash-Next, o Inkling-2-Mini, o Muse Glimmer ou o NemoChonk-Nano em nenhum runtime.
- Se `--strict-thinking` vale para o Flash-Next, e se a linha `Done` mudou entre a 1.7.7 e a 1.9.1.
- Se o launcher do rig usa `/health`, e se o Splash confere `x-api-key`.
- Se o cache persistente antigo sobrevive a um rollback da 1.9.x para a 1.7.7.
- Se o Splash 1.9.x carrega o Swift-Qwen4, o Cascade-3, o Flint 1.1, o MiniCPM5 ou o Ling-3.2-air.
- Qual release do mlx-serve contém o fix da #1439, e quais versões do oMLX os avisos de segurança atingem.
- Os scores do NemoChonk-Nano vêm do card, que cita um board não aberto. Nenhum benchmark independente dos modelos novos foi aberto na fonte.
- O KV a 128K dos modelos novos.
- As tags 1.0.1 a 1.0.8 do Hermes, as chaves "legacy" do `-c` do Codex e os builds do llama.cpp depois da v1.2.0.
- As notas do macOS 27.3 e o conteúdo de segurança do 26.7.x.
- O Reddit não teve busca por palavra-chave, e o r/mlx não foi consultado. O conteúdo dos posts de link não foi lido. O estado do projeto de lei citado no Reddit não foi conferido fora dele.

## Adendo de 21/12: busca por palavra-chave no Reddit (sharp-search)

Tudo aqui é **terceiro**: post ou comentário de usuário, sem medida no rig. A busca rodou no contêiner do sharp-search por script, porque a conexão MCP continuou fora: 16 comandos, cerca de 30 buscas e 45 páginas lidas. As datas vêm da idade relativa que o Reddit mostra e podem errar um dia. O adendo cobre o r/MacLocalLLM e o r/oMLX. O r/mlx está banido por falta de moderação e não tem o que ler.

**O que o adendo confirma**

- **Tabela do M5 Max de 128 GB.** O post do r/MacLocalLLM é crosspost do [1ypecpn](https://www.reddit.com/r/LocalLLaMA/comments/1ypecpn/), e o corpo confirma os números da seção Reddit ([1ypecvs](https://www.reddit.com/r/MacLocalLLM/comments/1ypecvs/local_llm_benchmarks_nemochonkqfnglimmer_on/), 20/12). Linhas que faltavam, no mesmo M5 Max: Qwen4 8-bit a 191.0 tok/s em código no Splash 1.9.0 contra 155.1 no mlx-serve 26.12.6; NemoChonk Nano "full" no mlx-serve a 2 315 tok/s de prefill e 81.8 tok/s em código, com 91.9% de reuso no rewind de tool; Flash-Next "Kapitsa Q4" no Kapitsa 0.2.43 a 1 828 tok/s de prefill e 84.5 tok/s, com 0% de reuso nos dois rewinds.
- **O Glimmer no mlx-serve não é comparação justa.** O autor diz que o mlx-serve cai para o backend llama.cpp no Muse Glimmer: 18.3 tok/s contra 62.6 no Splash, Q8, M5 Max de 128 GB (mesmo post).
- **Qwen4 atrás do Flash-Next em agentes.** Num M4 Max de 128 GB com Splash 1.8.2 e ferramentas de engenharia reversa, o Flash-Next resolve 29 de 30 programas de Mac e 40 de 40 apps Android; o Qwen4 resolve 7 de 20 e 12 de 20, com o dobro de tool calls e loops no debugger ([1yoj8qf](https://www.reddit.com/r/LocalLLM/comments/1yoj8qf/new_to_local_llms_my_reverse_engineering_setup_on/), 19/12). Num M5 Max de 128 GB com oMLX 0.8.5, Splash 1.8.0 e Pi 1.8.0, o Qwen4 em XHigh só alcança o Flash-Next em Medium quando o harness e um `agents.md` grande entram ([1yjp6wf](https://www.reddit.com/r/LocalLLM/comments/1yjp6wf/qwen4_35b_compared_to_qwen38_flash_next/), 13/12).
- **Data no template do Glimmer.** O artigo ligado ao post mede o custo em duas RTX 3090 com vLLM: um prompt de 26 333 tokens leva 11.49 s, 0.19 s repetido e 11.59 s com a data do dia seguinte ([doug.sh](https://doug.sh/posts/glimmer-prompt-cache-midnight/), 19/12).
- **Swift-Qwen4 fora da fila.** Numa RTX 5080, com 68 problemas do LiveCodeBench, o autor não reproduz o ganho de qualidade; em `xhigh` a qualidade empata com a base e a velocidade sobe. Um comentário diz que o Swift só foi treinado para `xhigh` ([1ykjzak](https://www.reddit.com/r/LocalLLaMA/comments/1ykjzak/i_tried_swiftqwen435ba3b_nvfp4_but_couldnt/), 14/12).
- **Tabela n-gram BF16.** Um contribuidor do Splash diz que a 1.8.0 só baixa a BF16 por padrão em GGUFs divididos que trazem a tabela em arquivo separado, como os da ISTA. Os quants da Unsloth embutem a tabela de 4 bits; trocar pela Q8_0 pede `--ple` e a PR #1069. A Unsloth mede o mesmo KLD, 0.0352, para a Q8_0 e a BF16 ([1yglam3](https://www.reddit.com/r/MacLocalLLM/comments/1yglam3/splash_180_released_with_significant_improvements/), 09/12).

**O que o adendo corrige**

- **Há números de Flash-Next em M4 Max de 128 GB.** A linha "Nenhum número de M4 Max para o Flash-Next" deixa de valer. No oMLX 0.8.6rc2, o `oQ4h-mtp` Trellis v2 faz 66.9 a 76.1 tok/s de decode e 572 a 763 tok/s de prefill de 1K a 16K, com 72.9 a 73.9 GB de memória MLX e 126.3 tok/s somados em 8 requests ([1ym2lp1](https://www.reddit.com/r/oMLX/comments/1ym2lp1/qwen38flashnext_oq4hmtp_trellis_v2_on_m4_max/), 16/12). No Splash 1.8.2, o `IQ3_S` GSQ-RCO a 262K com KV int8 faz ~79 tok/s e ~600 tok/s de prefill, 54 s para um prompt de 39K ([1yoj8qf](https://www.reddit.com/r/LocalLLM/comments/1yoj8qf/new_to_local_llms_my_reverse_engineering_setup_on/), 19/12). Nenhum teste passa de 39K tokens de prompt. Seguem sem número de M4 Max: Inkling-2-Mini, Muse Glimmer e NemoChonk-Nano.
- **Qwen4 Q8 no Splash 1.8.2, M4 Max de 128 GB.** O mesmo post dá ~71 tok/s e ~645 tok/s de prefill a 131K, com um Q8 "uncensored" e draft MTP. É a combinação mais próxima do que o rig serve hoje. O prefill fica abaixo dos 716 a 755 tok/s que um M4 Pro de 24 GB faz no `UD-Q4_K_M`; a configuração difere e o número é redondo, de um usuário.
- **Existe medida de OpenCode contra Splash.** Num M5 Pro de 64 GB com Splash 1.7.7 e o Qwen4 `UD-Q4_K_M`, um request real do OpenCode lê 121K tokens em 51 s (~2 400 tok/s) e escreve 5 960 tokens a 101 tok/s, com 2.8 tokens aceitos por passo do drafter. Um chat novo reusa 15 712 de 15 718 tokens do prompt ([1ye5mz3](https://www.reddit.com/r/LocalLLM/comments/1ye5mz3/qwen435ba3b_on_an_m5_pro_64_gb_with_splash_mlx/), 06/12). Claude Code contra Splash, oMLX ou mlx-serve continua sem medida.
- **Os "templates corrigidos" não são da Qwen.** O repo é `froggeric/Qwen-Fixed-Chat-Templates`, de um autor da comunidade. O template novo do Qwen4 aceita os apelidos de esforço `medium` e `none`, tira tags Jinja que quebram o minijinja e trata campos de thinking da Anthropic e blocos do Claude Code ([1yq499q](https://www.reddit.com/r/LocalLLaMA/comments/1yq499q/fixed_jinja_chat_templates_updated_for_qwen_4_and/), 21/12).
- **M4 Max de 64 GB.** O post do r/oMLX é de um M1 Max de 64 GB com o fork "Splash M1" 1.8.0-m1 e não traz tok/s. Os ~135 tok/s vêm de um comentário: M4 Max de 64 GB, `mlx-community/Qwen4-35B-A3B-oQ6e-mtp`, oMLX com Splash, sem contexto dito ([1yhd5i5](https://www.reddit.com/r/oMLX/comments/1yhd5i5/highly_impressed_with_qwen435ba3b_with_splash/), 10/12). O "over 200 TPS" da seção Reddit segue não verificado.
- **NemoChonk-Nano no oMLX.** Um usuário de M5 Max de 128 GB diz que o oMLX 0.8.7 recusa o modelo com "Model type nemochonk not supported" ([1yooetn](https://www.reddit.com/r/LocalLLM/comments/1yooetn/mistral_5_nano_95b_on_a_128_gb_m5_max_macbook_pro/), 19/12). O teste 4 cita o oMLX 0.8.7 como opção.

**O que o adendo acrescenta**

- **Kapitsa.** É um runtime local para Apple Silicon, do repo [`nace-ai/kapitsa`](https://github.com/nace-ai/kapitsa/releases): packs em MLX, kernels próprios, draft MTP ou DFlash2 e prefill com o Neural Engine. A 0.2.42 (04/12) roda o Qwen4, e a 0.2.45 (07/12) é a última. "Kapitsa Q4" é, ao que tudo indica, o pack de 4 bits do próprio Kapitsa; o post não define o termo. Para um M4 Max de 128 GB a relevância é baixa: no M5 Max de 128 GB ele perde do Splash no Flash-Next em prefill e em decode e não reusa cache em rewind. No Qwen4 MLX 4-bit ele mantém todos os pesos na RAM: 21 GB de pico e prompts até ~22K num M4 Pro de 24 GB ([1ypr9c6](https://www.reddit.com/r/LocalLLM/comments/1ypr9c6/squeezing_30b180b_models_moe_and_dense_into_a_24/), 20/12). O prefill pelo Neural Engine usa ativações de 8 bits e muda um pouco os números, segundo o mesmo post.
- **Muse Glimmer 1.5 no Splash 1.9.0, M4 Pro de 24 GB.** Com o `INT4-Q4_K` da Meta e o drafter BF16 `meta-models/Muse-Glimmer-1.5-30B-assistant` (5.54 GB), que a 1.9.0 exige: 21 a 30 tok/s de decode e 103 a 115 tok/s de prefill de 4K a 62K, 17.9 GB de pico. Um prompt de 62K leva 562 s frio. O llama.cpp b13378 e o mlx-lm ficam em 12 a 15 tok/s. O `UD-Q4_K_XL` da Unsloth tem o mesmo tamanho e a mesma velocidade. Com `--default-reasoning-effort none` o Splash gera 0 tokens de raciocínio e as tool calls funcionam (mesmo post, que diz ter sido escrito por um agente de IA a partir das próprias medições).
- **Muse Glimmer no M5.** Comentários dão ~120 tok/s de decode e ~1 000 tok/s de prefill com Q4 num M5 Max de 128 GB e ~60 tok/s num M5 Pro, no Splash 1.9.0 ([1yp352i](https://www.reddit.com/r/LocalLLaMA/comments/1yp352i/glimmer_15_support_in_splash/), 19/12 e 20/12). O Q4 fica perto do dobro do Q8 do 1ypecpn.
- **Esforço no template do Glimmer.** A linha "Reasoning strength" vem depois do system prompt e das tools. No vLLM, trocar `reasoning_effort` no meio da conversa custa a releitura inteira, 11.56 s no prompt de 26K. Sem esforço enviado, o template usa `xhigh` ([doug.sh](https://doug.sh/posts/glimmer-prompt-cache-midnight/), 19/12). Não há teste disso no Splash.
- **Erros de digitação do Qwen4 em caminhos.** Um usuário mostra que o Qwen4 troca tokens quase gêmeos depois de `/`, como `ationally` e `atically`, repete o erro e entra em loop. Ele reproduz no Splash 1.7.7 e 1.8.0 e no llama.cpp b12977 sem draft a temperatura 0, com `UD-Q4_K_XL` e `Q8_0`. No Splash 1.7.7 a temperatura 1.0, 61 de 151 caminhos saem errados com KV bf16 e 67 de 150 com int8. Trocar a tabela n-gram não muda nada. Outros reproduzem no sglang e numa RTX 3090; um não reproduz no Basalt ([1yhwtgd](https://www.reddit.com/r/LocalLLaMA/comments/1yhwtgd/qwen4_misspelling_makes_it_impossible_to_use_file/), 10/12). O hardware do autor não é dito.
- **`--strict-thinking`.** Uma única menção, num comentário do mesmo post: com o sampling oficial de thinking e `--strict-thinking`, o Qwen4 no Splash mantém caminhos e tool calls limpos por mais de 160 turnos de tool. Sem versão nem hardware. Nada sobre o Flash-Next.
- **Claude Code com o Qwen4 no llama.cpp.** Numa GPU de 24 GB, com `UD-IQ3_XXS` e o build 12991: 72 tok/s a 131K. O autor diz que o template oficial do Qwen4 aceita os blocos de system no meio da conversa sem perder o cache, e que o esforço `medium`, padrão do Claude Code em builds novos, dá HTTP 500 nesse template. Ele desliga o header de atribuição com `CLAUDE_CODE_ATTRIBUTION_HEADER=0` para não quebrar o cache ([1yeow5t](https://www.reddit.com/r/LocalLLM/comments/1yeow5t/running_qwen435ba3b_with_claude_code_via_llamacpp/), 07/12).
- **Head MTP do Qwen4 de 07/12.** Só o head mudou; os pesos principais são idênticos byte a byte. Numa RTX PRO 6000, o head novo rende +5.0% no FP8, +2.7% no BF16 e +6.4% no GGUF da Unsloth, com 2 tokens de draft ([1yh08r0](https://www.reddit.com/r/LocalLLaMA/comments/1yh08r0/which_qwen435ba3b_should_you_run_v2_i_tested/), 10/12). Numa RTX 3090, o DFlash2 segue mais rápido em código em 5 de 6 perfis ([1yf6dsz](https://www.reddit.com/r/LocalLLM/comments/1yf6dsz/i_tested_the_newly_released_qwen4_mtp_across_my/), 07/12). Não há medida em Mac.
- **NemoChonk-Nano, memória.** Num M5 Max de 128 GB, o build MLX "Lossless" de 57.6 GiB ocupa ~54.5 GiB num fork do mlx-serve 26.12.4, com contexto de 135K. Prefill de 2 545 a 3 209 tok/s até 123K; decode de 69 a 82 tok/s até 30K e de 42 a 55 a 123K. O thinking não desliga: os níveis são low, high e max ([1yooetn](https://www.reddit.com/r/LocalLLM/comments/1yooetn/mistral_5_nano_95b_on_a_128_gb_m5_max_macbook_pro/), 19/12). O suporte no Splash é uma PR aberta, fora da 1.9.0 ([1ypr9c6](https://www.reddit.com/r/LocalLLM/comments/1ypr9c6/squeezing_30b180b_models_moe_and_dense_into_a_24/)).
- **Qwen4 em M4 Pro de 24 GB.** Com `UD-IQ3_XXS` a 128K, o Splash faz 646 a 737 tok/s de prefill e 107 a 186 tok/s de decode; o llama.cpp com MTP faz 376 a 441 e 53 a 62 ([1yddval](https://www.reddit.com/r/LocalLLM/comments/1yddval/qwen435ba3b_on_m4_pro_24gb_llamacpp_vs_splash_at/), 05/12; versões não ditas). Com `UD-Q4_K_M` no Splash 1.8.1 a 18 GB: 716 a 755 tok/s de prefill e 63 a 74 tok/s de decode, com ±15 tok/s entre runs iguais ([1ypr9c6](https://www.reddit.com/r/LocalLLM/comments/1ypr9c6/squeezing_30b180b_models_moe_and_dense_into_a_24/), 20/12).
- **Shootout de 50 prompts.** O corpo dá o hardware: uma Radeon AI PRO R9700 no Windows com o runtime "Brilliance 0.4.1". Qwen4 IQ5R em xhigh e Flash-Next empatam em 94.1; o Glimmer 1.5 `UD-Q6_K_XL` faz 90.5 e o Inkling-2-Mini 86.0. As 5 h do Flash-Next vêm de um request por vez com experts na RAM do host. Uma repetição do mesmo Qwen4 variou 7 pontos ([1yphit2](https://www.reddit.com/r/LocalLLM/comments/1yphit2/giant_local_llm_benchmark_shootout_qwen4_35b/), 20/12).
- **Comparação de quants do Qwen4.** O post 1yedmpg é só um vídeo. A versão 2, numa RTX PRO 6000 de 96 GB, põe os seis formatos na mesma faixa de qualidade: BFCL de 65.2% a 66.8%, e o autor diz que os seis se sobrepõem ([1yh08r0](https://www.reddit.com/r/LocalLLaMA/comments/1yh08r0/which_qwen435ba3b_should_you_run_v2_i_tested/), 10/12).
- **Desgaste de SSD, corpo do post.** O autor cita o Antigravity CLI com 287 GB em 3.5 h, um banco do OpenCode de 13.8 GB que cai para 110 MB com `VACUUM`, e o Spotlight reindexando `~/.claude` a ~3.9 GiB por semana. Claude Code, Pi e Codex novo aparecem como "fine" no macOS ([1ykvws2](https://www.reddit.com/r/LocalLLaMA/comments/1ykvws2/guys_please_check_your_ssd_wear/), 14/12). A auditoria de 16/12 já pesou `VACUUM` e Spotlight e os deixou de lado.
- **SSD no oMLX.** Um Mac Studio novo de 2 TB registra ~10 TB escritos em uma semana com o oMLX; os comentários apontam o spillover do cache para o SSD ([1ypzhcs](https://www.reddit.com/r/oMLX/comments/1ypzhcs/is_it_normal_for_omlx_to_write_10tb_ssd_a_week/), 21/12). Um comentário de 10/12 diz que o Splash mantém um cache em SSD por modelo, separado do cache do oMLX ([1yhd5i5](https://www.reddit.com/r/oMLX/comments/1yhd5i5/highly_impressed_with_qwen435ba3b_with_splash/)).
- **Método da MiniMax.** O código é o [MFlashKV](https://github.com/MiniMax-AI/MFlashKV): move o KV cache para NVMe, não os pesos, com um módulo de kernel Linux que toma um SSD inteiro. Não serve para Mac ([1yf4as0](https://www.reddit.com/r/LocalLLaMA/comments/1yf4as0/minimax_casually_drops_a_way_to_replace_expensive/), 07/12, pelos comentários).

**O que muda nos testes sugeridos**

- **Teste 1.** Sem mudança de desenho. Os dois relatos de M4 Max de 128 GB servem de ordem de grandeza para o Flash-Next: ~79 tok/s no Splash 1.8.2 com `IQ3_S` e ~72 tok/s no oMLX com `oQ4h`.
- **Teste 2.** Baixar também o drafter `meta-models/Muse-Glimmer-1.5-30B-assistant`. Fixar o `reasoning_effort` por conversa, além do `current_date`. Medir primeiro o prefill frio a 62K ou mais: o modelo é denso, e o prefill é o gargalo nos relatos.
- **Teste 3.** Conferir que esforço o Claude Code manda ao Qwen4 e se o template em uso aceita `medium`. Conferir se os perfis do rig já desligam o header de atribuição.
- **Teste 4.** Usar só o mlx-serve 26.12.6, salvo se o oMLX 0.8.7 carregar o modelo no rig. Reservar ~55 GiB para o build de 57.6 GiB.
- **Teste 5.** Somar a sonda do caminho `/srv/ationally-api` do 1yhwtgd à regra "Tool calls", com e sem `--strict-thinking`. Esperar pouco do head MTP novo: +3% a +6% nos relatos de Nvidia.
- **Teste 6.** Sem mudança.

**Buscas sem resultado**

- **`--decode-gap`.** Nenhuma menção no Reddit; duas das três buscas falharam por CAPTCHA ou bloqueio dos motores.
- **Splash 1.9.1.** Nenhum post cita a versão. Não há relato de regressão nem de ganho da 1.9.0 ou da 1.9.1 em M4 Max; todos os números da 1.9.0 são de M5 Max, M5 Pro ou M4 Pro de 24 GB.
- **Posts vistos só pelo título.** "Splash vs oMLX: Qwen3.8-Flash-Next Decodes 1.5x to 2x Faster on a 128GB Mac", "Best way to run Qwen4-35B-A3B on an M4 Max MacBook Pro with 64 GB" e dois posts de quants do NemoChonk-Nano para Macs de 48 e 64 GB. O artigo completo do post de SSD não foi lido, e os comentários atrás de "More replies" não abrem.

## Fontes

- https://github.com/incoai/splash/releases (1.7.8 a 1.9.1), /blob/1.8.1/docs/release-notes/1.8.1.md, /blob/1.8.2/docs/release-notes/1.8.2.md, /blob/1.9.0/docs/release-notes/1.9.0.md, /blob/1.9.1/docs/release-notes/1.9.1.md, /pull/1020, /pull/1233, /pull/1340, /issues/706, /issues/1189, /issues/1225, /issues/1300, /issues/1345, /issues/1371, /issues/1380, /issues/1382, /issues/1387
- https://github.com/ddalcu/mlx-serve/releases/tag/v26.12.3, /v26.12.4, /v26.12.5, /v26.12.6, /issues/1439, /issues/1354
- https://github.com/jundot/omlx/releases/tag/v0.8.6, /v0.8.7, /security/advisories/GHSA-fg8r-qhxx-w47c
- https://github.com/youssofal/MTPLX/releases/tag/v3.0.0, /v3.0.1, /v3.1.0, /issues/759
- https://github.com/Niko1221/Strata/releases (0.2.29 a 0.2.36)
- https://github.com/ml-explore/mlx/releases/tag/v0.33.0, https://pypi.org/project/mlx-lm/, https://github.com/ml-explore/mlx-lm/pull/2140
- https://github.com/ggml-org/llama.cpp/releases/tag/v1.2.0, /issues/30726, /issues/33546
- https://github.com/ollama/ollama/releases (0.40.22 a 0.40.25), /issues/19891, /issues/20594
- https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.30, https://lmstudio.ai/changelog/lmstudio/lmstudio-v0.4.31
- https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B, https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF, https://huggingface.co/mlx-community/Muse-Glimmer-1.5-30B-MLX-4bit
- https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview, https://huggingface.co/unsloth/NemoChonk-Nano-95B-A7B-Preview-GGUF, https://huggingface.co/mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp, https://dev.classmethod.jp/en/articles/dgx-spark-mistral-5-nano-first-touch/
- https://huggingface.co/nvidia/Nemotron-Labs-Cascade-3-30B-A3B, https://huggingface.co/mlx-community/Nemotron-Labs-Cascade-3-30B-A3B-MLX-4bit
- https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B, https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B-GGUF, https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B-MLX-4bit
- https://huggingface.co/Qwen/Qwen4-35B-A3B/commits/main, https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/commits/main, https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF, https://huggingface.co/Qwen/Qwen3.8-Flash-Next/commits/main, https://huggingface.co/Qwen/Qwen3.8-27B/commits/main
- https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214, https://huggingface.co/inclusionAI/Ling-3.2-flash, https://huggingface.co/thinkingmachines/Inkling-2-Mini-Base, https://huggingface.co/ManniX-ITA/Qwen4-27B-A3B-Coder
- https://github.com/anthropics/claude-code/releases (2.1.337 a 2.1.353), /issues/117979
- https://github.com/anomalyco/opencode/releases (2.4.6 a 2.6.6), https://github.com/earendil-works/pi/releases (1.9.0 a 1.10.0), https://github.com/deepseek-ai/deepseek-harness/releases (0.2.3-alpha.4 a 0.3.0-rc.4), https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.0, https://github.com/openai/codex/releases (0.175.0 a 0.179.0)
- https://support.apple.com/en-hk/122868
- Reddit: https://www.reddit.com/r/LocalLLaMA/comments/1ypecpn/, /1ycdxl0/, /1yptgaf/, /1yq2y9r/, /1ypseeo/, /1ypidak/, /1ync9us/, /1yocjtc/, /1yjbkpv/, /1yq499q/, /1ypk7s2/, /1ykvws2/; https://www.reddit.com/r/LocalLLM/comments/1ykqnlg/; https://www.reddit.com/r/MacStudio/comments/1yk8fg5/
