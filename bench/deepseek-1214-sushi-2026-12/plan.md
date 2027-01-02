> Current status: see [campaign.yaml](campaign.yaml).

# DeepSeek-V4.1-Flash-1214 no Sushi — runbook (2026-12-26)

**Perguntas:**

1. O DeepSeek-V4.1-Flash-1214 roda no rig com velocidade útil para uso sob demanda, sem swap e sem loops?
2. Ele chega perto do NemoChonk-Nano e do driver (Flash-Next Swift 1.5) em código muito difícil?

**Origem:** pedido do usuário de 26/12. O papel em teste é "modelo sob demanda", por exemplo uma revisão de código durante a noite. Ele não é candidato a driver.

## O que já se sabe

- **Modelo.** 763B parâmetros: 552B de pesos principais e 196B de tabelas Engram. São 16B ativos por token, contexto de 1M e licença MIT ([card](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214)).
- **Como cabe em 128 GB.** O Sushi mantém parte dos experts na memória e lê o resto do SSD. As tabelas Engram ficam sempre no SSD.
- **Histórico no rig.** Na [deepseek-v4-flash](../deepseek-v4-flash/), só o ds4 serviu bem, e o pack de 2 bits não virou driver. A [degeneration](../degeneration/) ligou os loops à quantização de 2 bits.
- **Há uma medida publicada de M4 Max**, de 64 GB, com orçamento de 50 GB, viés `auto` e um modo não exato: código a 54 a 55 tok/s em 4K e cerca de 45 em 16K, e prosa a 28 a 31 ([PR 1695](https://github.com/beamivalice/sushi/pull/1695)). Ela não tem prefill nem 128K. As medidas abaixo são do Sushi 1.x. O M5 tem aceleradores neurais que o M4 não tem, então o prefill do rig deve ficar abaixo dos números de M5.

| máquina | pack | contexto | prefill | decode | fonte |
|---|---|---|---:|---:|---|
| M5 Max 128 GB | 1.75bpw | 128K | 1.837 a 2.035 tok/s | 42 a 57 tok/s com sampling; ~82 greedy | [#1145](https://github.com/beamivalice/sushi/issues/1145) |
| M5 Max 128 GB | 2.7bpw, viés de cache 0,35 | 128K | 1.207 tok/s | 40 tok/s com sampling; 52 greedy | [#1145](https://github.com/beamivalice/sushi/issues/1145) |
| M5 Max 128 GB | 2.7bpw, exato | 128K | 1.096 tok/s | 30 tok/s greedy | [#1201](https://github.com/beamivalice/sushi/issues/1201) |
| M1 Ultra 64 GB | variante 1017 | 7K | 425 tok/s | 9,7 tok/s exato; 22,7 com viés médio | [#1065](https://github.com/beamivalice/sushi/issues/1065) |

Outras fontes: [#1092](https://github.com/beamivalice/sushi/issues/1092) (perfil do 2.7bpw), [#1391](https://github.com/beamivalice/sushi/issues/1391) (2.7bpw uncensored), [guia para Mac Studio M5 Max](https://techvoyage.dev/article/deepseek-v4-1-flash-on-mac-studio-m5-max) e [post no r/LocalLLM](https://www.reddit.com/r/LocalLLM/comments/1yl4fne/you_can_now_run_deepseekv41flash1214_locally/).

## Opções de pesos

Tamanhos e revisões lidos na API do Hugging Face em 26/12. "KLD" é a distância para o modelo original; menor é melhor. "Top-1" é a fração de tokens iguais aos do original.

### Packs para o Sushi

| ordem | pack | revisão | pesos | total em disco | qualidade publicada | observação |
|---|---|---|---:|---:|---|---|
| **1** | [beamster 1.75bpw v2](https://huggingface.co/beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw) | `46af6eb` | 129,1 GB | 332,1 GB | KLD 0,1311; top-1 89,8% (código 97,2%, raciocínio 85,7%) | primeira escolha: menos leitura do SSD |
| 2 | [beamster 2.7bpw v2](https://huggingface.co/beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-2.7bpw) | `18a9075` | 196,6 GB | 399,6 GB | KLD 0,0414; top-1 94,6% (código 98,3%, raciocínio 93,2%) | fora desta campanha: mais qualidade, mais leitura do SSD |
| 3 | [Xylolabs 1.75bpw](https://huggingface.co/Xylolabs/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw) | `17ba5ad` | 128,6 GB | 331,7 GB | KLD 0,2068; top-1 83,3%, com outros textos | sem Engram no pacote; a KLD não se compara com a do beamster |
| 4 | [Xylolabs 2.7bpw](https://huggingface.co/Xylolabs/DeepSeek-V4.1-Flash-1214-Sushi-STQ-2.7bpw) | `fc13bb7` | 196,6 GB | 399,7 GB | card não lido | sem Engram no pacote |
| 5 | [MoonShardsX 3.0bpw v2](https://huggingface.co/MoonShardsX/DeepSeek-V4.1-Flash-1214-Sushi-STQ-3.0bpw-v2) | `9a46b13` | 216,9 GB | 420,0 GB | AIME 59 de 60; LiveCodeBench v6 28 de 33 | feito para 256 GB; licença CC-BY-NC-4.0 |

O [STRML 2.7bpw](https://huggingface.co/STRML/DeepSeek-V4.1-Flash-1214-Sushi-STQ-2.7bpw) (`1927cac`, 15/12) é mais antigo que o v2 do beamster e fica fora.

### Packs sem recusa para o Sushi

Só entram se o usuário pedir, depois do veredito do pack equivalente.

| pack | revisão | total | observação |
|---|---|---:|---|
| [Veedy 2.7bpw Uncensored v2](https://huggingface.co/Veedy/DeepSeek-V4.1-Flash-1214-Sushi-STQ-2.7bpw-Uncensored) | `3a1d3b2` | 399,6 GB | experts iguais aos do beamster 2.7bpw; o card pede Sushi ≥ 1.11.2 |
| [khaytbaev 1.75bpw](https://huggingface.co/khaytbaev/DeepSeek-V4.1-Flash-1214-Uncensored-Sushi-STQ-1.75bpw) | `24c9316` | 332,1 GB | exige aceitar os termos no Hugging Face |
| [khaytbaev 2.7bpw](https://huggingface.co/khaytbaev/DeepSeek-V4.1-Flash-1214-Uncensored-Sushi-STQ-2.7bpw) | `0fdc157` | 399,6 GB | exige aceitar os termos no Hugging Face |
| [peter21581 1.75bpw Abliterated](https://huggingface.co/peter21581/DeepSeek-V4.1-Flash-1214-Abliterated-Sushi-STQ-1.75bpw) | `4e16d13` | 332,1 GB | card não lido |

### Outros engines, se o Sushi falhar

| pack | revisão | tamanho | engine |
|---|---|---:|---|
| `ds41f-tq2` do [ds4](https://github.com/antirez/ds4) | não lida | ~366 GB | ds4 com `--ssd-streaming`; é o que o README indica para 128 GB |
| [ISTA-DASLab GSQ-RCO](https://huggingface.co/ISTA-DASLab/DeepSeek-V4.1-Flash-1214-GSQ-RCO-GGUF) `IQ1_S` | `02631ea` | 103,8 GB + 110,6 GB de Engram | llama.cpp com `--ple`; LiveCodeBench v6 88,95 contra 90,67 do original |
| [unsloth](https://huggingface.co/unsloth/DeepSeek-V4.1-Flash-1214-GGUF) `UD-IQ1_S` | `d84dcde` | 233,0 GB | llama.cpp |

O `IQ1_S` da ISTA é o único que pode ficar inteiro na memória: 103,8 GB, com limite de wired de 124.518 MiB. A folga para o KV cache é pequena, e nenhuma fonte mostra esse pack num Mac de 128 GB.

Os packs Basalt ([florian862-art](https://huggingface.co/florian862-art/DeepSeek-V4.1-Flash-1214-STQ-Basalt), [aesoteric](https://huggingface.co/aesoteric/DeepSeek-V4.1-Flash-1214-Uncensored-STQ-2.7bpw-Basalt)) não rodam no Sushi. O primeiro mira PC com NVIDIA.

### Engram compartilhado

Os dois arquivos Engram (203,1 GB) são iguais nos packs 1 e 2 e no modelo original, pelo SHA-256 (`d2f2b00b…`, `56f2a0e3…`). O segundo pack usa um clone APFS (`cp -c`) dos arquivos do primeiro e ocupa só mais 196,6 GB.

## Versão do Sushi

Plano revisado em 2027-01-01: a versão passou da 1.11.1 para a 2.0.0. Nada rodou antes da troca.

| versão | data | uso |
|---|---|---|
| **2.0.0** | 31/12 | **a versão desta campanha** |
| 1.11.2 | 21/12 | não usar: um relato mostra o `serve` falhando em todo load com `FileExists` ([#1388](https://github.com/beamivalice/sushi/issues/1388)) |
| 1.11.1 | 19/12 | reserva, se a 2.0.0 falhar na etapa 1. A troca precisa da aprovação do usuário |

- **Correção do #1388.** O commit [`982da5a8`](https://github.com/beamivalice/sushi/commit/982da5a8) (22/12) cita o relato e está na 2.0.0. Nenhuma fonte mostra o autor do relato testando a correção.
- **O que muda para o DeepSeek** ([notas da 2.0.0](https://github.com/beamivalice/sushi/releases/tag/v2.0.0)): o engine não usa mais o MLX, o cache de experts resiste melhor a prompts longos, e o decode melhora em M1 a M4. O fabricante não dá número de M4.
- **Draft novo.** O DSpark com `block_size=8` está no pack 2.7bpw. O card do 1.75bpw ainda mostra `block_size=5`.
- **Bloco de prefill.** Não passar `--prefill-chunk-max`. A 1.11.1 escolhia 8192, que era mais lento ([#1345](https://github.com/beamivalice/sushi/issues/1345), fechado). O padrão da 2.0.0 para o DeepSeek num Mac de 128 GB é 2048.
- **Orçamento de memória.** Usar `--memory-budget-gb`. Na 2.0.0 ele limita o total: pesos, cache de experts, KV e buffers. O padrão da 1.11.1 contava só os pesos, então o mesmo número deixa menos memória para os experts.
- Não usar `--loop`: na 1.x ele cortava o decode em 40 a 45% sem ganho de acerto ([#1145](https://github.com/beamivalice/sushi/issues/1145)).

## Desenho aprovado em 2027-01-01

O usuário aprovou o cartão de desenho e a execução com estas palavras: "Aprovo, pode começar". A aprovação cobre:

- o download de 332,1 GB (pack 1) e a instalação do Sushi 2.0.0;
- o commit e o push da branch `bench/deepseek-1214-sushi-2026-12`;
- o rig sem o driver por até cerca de 33 horas, com o serviço de embeddings parado nas etapas de velocidade.

**Mudanças em relação ao plano de 26/12:**

| mudança | motivo |
|---|---|
| A qualidade começa por `lcb-hard-extra-25`, não por `lcb-hard-100` | pedido do usuário. A lista serve de triagem: 25 acertos contra os 20 do driver seriam 5 a 0, com p = 0,06 |
| O NemoChonk-Nano entra como referência | ele acerta mais que o driver em código difícil |
| Sai o braço de 108 GiB | ele fica perto do limite de 118 GB de wired e pede `sudo` |
| Sai o pack 2 (2.7bpw) | outro cartão, se o pack 1 passar |
| Saem as 10 respostas longas | os 5 primeiros problemas já mostram loops |
| O tool-eval-bench (112 cenários) é a regra principal de tool calls | padrão desde 2026-12-29. As 20 sessões ficam, porque o Sushi é um engine novo no rig |
| O limite por resposta passa de 1 h para 2 h | a 25 tok/s, 131.072 tokens levam cerca de 1,5 h |

### Braços

| braço | código | pack e engine | effort | estado |
|---|---|---|---|---|
| DeepSeek 1214, experts exatos | `exact` | STQ 1.75bpw (`46af6eb`), Sushi 2.0.0, 96 GiB | `high` | roda |
| DeepSeek 1214, viés de cache 0,35 | `bias` | o mesmo | `high` | roda. O viés troca experts raros por experts que já estão na memória, então muda as respostas |
| NemoChonk-Nano base | `nemochonk` | oQ4e, Splash 1.9.3 | `high` | [registro](../nemochonk-stress-2026-12/results/summary.md): 22 de 25 |
| Flash-Next Swift 1.5 (o driver) | `flashnext` | `IQ4_XS`, Splash 1.9.2 | `xhigh` | registro: 20 de 25 |
| Qwen4-35B-A3B base | `qwen4` | `UD-Q8_K_XL`, Splash 1.9.2 | `high` | registro: 11 de 25 |

**O que difere da referência:** o engine, o effort e o sampling, cada um no valor do próprio modelo. Os problemas, o corretor e o teto de 131.072 tokens são iguais.

### Configuração

| item | valor | fonte, lida em 2027-01-01 |
|---|---|---|
| temperature, top_p | 1.0, 1.0. top_k e min_p desligados | [card da DeepSeek](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) |
| effort | `high` | padrão do [Sushi 2.0.0](https://github.com/beamivalice/sushi/blob/v2.0.0/docs/usage.md#deepseek-launch). O card não diz o effort dos benchmarks dele |
| max_tokens | 131.072 | igual à referência. **Não é o recomendado:** a DeepSeek pede pelo menos 256 mil, então o teto pode prejudicar o modelo |
| contexto | 262.144 | igual à referência. O modelo aceita 1M |
| orçamento de memória | 96 GiB | padrão do Sushi num Mac de 128 GB sem os limites de wired aumentados |
| viés do cache | 0,35 no braço `bias` | [#1145](https://github.com/beamivalice/sushi/issues/1145), medido na 1.x num M5 Max |
| draft | DSpark ligado | padrão do Sushi |
| visão | desligada | o teste só tem texto |
| cache de prompts | no SSD, pasta nova a cada partida | o Sushi guarda o cache entre partidas, e o `cold` deixaria de ser frio |

## Etapas

| etapa | conteúdo | fila | tempo estimado |
|---|---|---|---:|
| 0 | disco, instalação, download, hashes | - | depende da rede (332 GB) |
| 1 | prompt de cerca de 4K tokens e uma sessão de tool calls, com `exact` | `queue-1-smoke.txt` | 20 min |
| 2 | velocidade a 128K e 32K, 2 partidas por braço | `queue-2-speed.txt` | 1,5 a 4 h |
| 3 | tool-eval-bench (112 cenários) e 20 sessões, no braço escolhido | `queue-3-tools-<braço>.txt` | 1 a 2 h |
| 4 | os 5 primeiros problemas de `lcb-hard-extra-25` | `queue-4-first5-<braço>.txt` | etapas 4 e 5: 9 a 26 h |
| 5 | os outros 20 problemas | `queue-5-rest-<braço>.txt` | |
| 6 | `lcb-hard-100`, acrescentado em 2027-01-01 ([mudança](#mudança-depois-da-aprovação)) | `queue-6-lcb100-bias.txt` | 12 a 21 h |
| 7 | 5 tarefas do Terminal-Bench 2.1, acrescentadas em 2027-01-02 | `queue-7-tbench5-bias.txt` | até 3 h |

Depois de cada fila, `python3 scripts/decide.py <smoke\|speed\|tools\|first5\|final> --write` aplica a regra. Saída 0 segue, 1 para, 3 pede a rodada 2 de tool calls (`queue-3b-tools-<braço>.txt`).

## Regras de decisão (fixadas antes do run)

Os limites de velocidade são uma escolha para uso sob demanda. Eles não vêm de medida.

| etapa | passa se | se falhar |
|---|---|---|
| toda | swap Δ ≤ 0,5 GB e wired ≤ 118 GB em cada partida | o braço sai |
| 1 | resposta certa ao prompt curto | parar |
| 2, a 128K, média das 2 partidas | cold TTFT ≤ 600 s, decode quente ≥ 20 tok/s com sampling, `T_turno` ≤ 30 s | o braço sai. Sem braço: parar |
| 3 | tool calls não piores que as do driver, pela [regra do tool-eval-bench](../../docs/standard-benchmarks.md#tool-eval-bench-the-standard-test-of-tool-calls), e ≥ 19 de 20 sessões certas | parar e perguntar ao usuário |
| 4 | nenhum loop, e previsão dos 25 problemas ≤ 24 h | parar e perguntar ao usuário |

- **Escolha do braço:** `bias` só segue se o decode a 128K for ≥ 1,15 × o de `exact`. Duas partidas iguais costumam diferir cerca de 5%.
- **Loop:** o pensamento ou a resposta termina com o mesmo bloco pelo menos 8 vezes. Uma resposta que chega ao teto de tokens é lida à mão.
- **Resultado dos 25:** com 22 ou mais, propor o `lcb-hard-100`. Com 20 ou 21, o usuário decide. Com 19 ou menos, encerrar sem papel para o modelo em código difícil.
- **Ruído:** um modelo com a taxa do driver (80%) faz 19 ou menos em 38% das vezes, e 22 ou mais em 23%. Os 25 sozinhos não dão um veredito entre modelos próximos.

`T_turno` é a mediana do TTFT do `tool_turn` mais 512 tokens divididos pela mediana do decode quente. **Referência de velocidade:** o driver no Splash 1.9.2 a 128K faz `T_turno` de 5,5 s, 122 tok/s e cold TTFT de 133 s ([registros](../splash192-quick-2026-12/results/), 3 partidas).

## Mudança depois da aprovação

**2027-01-01, antes da primeira resposta de código difícil:** o usuário pediu o `lcb-hard-100` no fim da fila.

- Ele roda depois da etapa 5, com qualquer resultado dos 25. A regra dos 25 não muda e continua no resumo com o seu veredito.
- As regras da etapa 4 não mudam: com um loop ou uma previsão acima de 24 h, a campanha para e pergunta ao usuário.
- **Leitura:** acertos de 100 contra os registros do driver (88 e 92), do NemoChonk-Nano (96) e do Qwen4 (67), com o teste de McNemar exato de
  `tools/bench/stats.py answers`. A comparação principal é com a rodada 1 do driver, e a rodada 2 fica ao lado. Não há limite novo: o usuário decide o papel do modelo.
- **Tempo:** os três modelos do registro escreveram de 2,4 a 4,1 milhões de tokens nos 100 problemas. A 55 tok/s, isso dá de 12 a 21 h. O rig fica sem o driver por mais tempo que as 33 h do desenho.

**2027-01-02, durante as 5 primeiras questões:** o usuário escolheu 5 tarefas do Terminal-Bench 2.1, antes de decidir sobre as 89.

- Elas rodam depois do `lcb-hard-100`. São as 5 do smoke de [qwen4-kvark-tbench](../qwen4-kvark-tbench-2026-12/plan.md): `vulnerable-secret`, `db-wal-recovery`,
  `git-leak-recovery`, `fix-git` e `log-summary-date-ranges`. O protocolo é o mesmo, com o effort e o sampling deste modelo.
- **Onde:** o Harbor e os contêineres rodam no MacBook (`scripts/tbench-client.sh`), por um túnel SSH. O rig tem só cerca de 9 GB livres com este modelo.
- **Diferença do registro do Qwen4:** o MacBook tem o Harbor 0.24.0, e o registro é do 0.8.0. Os contêineres também rodam em outro Mac. Por isso, os minutos
  e os acertos ficam ao lado dos do Qwen4 só como referência.
- **Se o MacBook não estiver pronto** quando o `lcb-hard-100` terminar, as 5 tarefas não rodam, e o rig é devolvido. Elas ficam como item aberto.
- **Leitura:** quantas tarefas terminam, as que param por tempo e os minutos por tarefa. Cinco tarefas não dão um veredito de qualidade. O usuário decide sobre as 89.

**2027-01-02, durante as 5 primeiras questões:** o usuário pôs uma campanha de velocidade do DeepSeek no Sushi entre as etapas 4 e 5 ("Velocidade antes").

- Ela é outra campanha, com desenho, worktree e aprovação próprios. As etapas 5, 6 e 7 rodam depois, com a mesma configuração e as mesmas regras.
- O hold passa para ela só quando o desenho estiver aprovado e a sessão dela estiver pronta. Se a regra da etapa 4 falhar, esta campanha ainda para e pergunta.
- O Docker fica com o limite de 26 GiB até o fim da etapa 7, para que as medidas de memória se comparem.

**2027-01-02, correção de um erro do script (etapa 5):** a fila 5 parou em 40 s, com saída 64, antes de qualquer pergunta. O `bench2.py --resume` recusa uma pasta que
começou com outro conjunto de questões. Os outros 20 problemas agora têm um teste próprio, `lcb-last20`, com a sua pasta, e o `decide.py final` junta os dois arquivos.
Nenhuma configuração, limite ou regra mudou.

## Execução

Estado do rig em 31/12 ([nota](../../research/rig-stack-updates-20261231.md#pendências-da-campanha-do-deepseek-1214)): macOS 26.7.5 (o Sushi pede 26.2), `iogpu.wired_limit_mb` em 0 depois do reinício de 26/12, `sushi` não instalado. O disco tinha 1,0 TB livre em 26/12: medir de novo.

- **Disco:** o pack 1 ocupa 332,1 GB, e o rig tinha cerca de 1,0 TB livre em 2027-01-01. Parar se o disco livre ficar abaixo de 300 GB.
- **Instalação:** `INSTALL_EXPECTED_SHA256=4ee4dacff0fc7102850c4c641fe9422008044fa18f343a94cc9b879164ab0652 bash tools/bench/install_engine.sh sushi v2.0.0` (99,6 MB). Ela vai para `~/.local/opt/qwen38/sushi-v2.0.0/`.
- **Download com revisão fixa** (o `sushi pull` não documenta uma opção de revisão):

  ```bash
  uvx --from huggingface_hub hf download beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw --revision 46af6eb13ef4033b1b698fcd4b743772dbb64562 --local-dir ~/.cache/local-llms/deepseek-1214-sushi-2026-12/stq-1.75bpw
  ```

- **Registro do peso:** antes do download, incluir a linha `testing` em `tools/scripts/rig-weights.tsv`, no PR que inicia a campanha.
- **Servidor:** `127.0.0.1:8591`, a porta das campanhas, sem acesso pela rede.
- **Limite de wired:** os três limites ficam no padrão do macOS, sem `sudo`. O orçamento de 96 GiB (103 GB) cabe no `vm.global_user_wire_limit` de 116,8 GB.
- **Memória livre:** em 2027-01-01, sem modelo carregado, o rig teria cerca de 96 GB livres, porque a máquina virtual do Docker usa até 24 GB. O orçamento é de 103 GB. A etapa 1 mostra se o macOS usa swap. Não parar o Docker sem a aprovação do usuário.
- **Memória após a carga:** o Sushi responde em `/v1/models` antes de carregar, então `load_s` e `memory_after_load.py` não valem. Ler `logs/<nome>-mem.jsonl` no fim da checagem `ready.py`.
- **Quem executa:** uma [sessão do app do Claude na conexão SSH `macstudio`](../../AGENTS.md#long-work-on-the-rig-a-desktop-session-on-the-rig-not-a-headless-agent).
- **Antes da primeira fila:** `rig hold deepseek-1214-sushi-2026-12`, que para o driver e trava o painel. Nenhum outro modelo cabe junto. Parar também o serviço de embeddings, com `~/rig-drivers/embed-service.sh stop`, porque a etapa 2 mede velocidade. Nunca alterar `~/rig-drivers/`.
- **Depois da última fila, com qualquer resultado:** `rig release deepseek-1214-sushi-2026-12`, `~/rig-drivers/embed-service.sh` (sem argumento, liga o serviço) e `rig load flashnext-concise`.
- **`rig pause` e `--live-text`:** as etapas 4 e 5 usam `--live-text` e continuam depois de uma pausa. As etapas 1 a 3 não usam `--live-text`.
- **KV cache:** até 20 GB em `~/.cache/local-llms/deepseek-1214-sushi-2026-12/kv-cache`. O `run-arm.sh` apaga a pasta antes de cada partida. Apagar também no fim.
- **Registro:** `logs/<nome>-status.jsonl` guarda `/metrics.json` a cada 5 s, com a leitura do SSD e a taxa de acerto do cache de experts (`expert_stream`).
- **Parar e esperar o usuário se:** o swap crescer mais de 2 GB, o wired passar de 118 GB, houver kernel panic ou o rig não voltar ao estado inicial.

Guia de flags: [usage.md do Sushi 2.0.0](https://github.com/beamivalice/sushi/blob/v2.0.0/docs/usage.md).

## Para olhar depois: DeepSeek no Splash

Referência guardada em 2027-01-01, a pedido do usuário. Ela não muda os braços desta campanha.

Um [post no r/MacStudio](https://www.reddit.com/r/MacStudio/comments/1yyx9lu/) mostra o DeepSeek-V4.1-Flash-1214 sem recusa (`IQ2_XXS`) num fork do Splash 1.9.3. O código e o método estão no [incoai/splash#1680](https://github.com/incoai/splash/pull/1680). Os números são do autor, num M5 Ultra de 80 núcleos e 256 GB, com um chat e sem draft:

| medida | antes | fork |
|---|---:|---:|
| decode a 5K | 28,5 tok/s | 65,8 tok/s |
| decode a 100K | 24,9 tok/s | 62,5 tok/s |
| prefill de 100K | 1.226 tok/s | 1.225 tok/s |
| memória do Mac inteiro a 100K | 157 GB | 158 GB |

**Por que não é um braço.** O passo de decode mais rápido só vale para M5 e M6, e o autor não testou M4. O port original faz cerca de 8 tok/s num [M4 Pro de 48 GB](https://github.com/Thomas-Zenkel/splash-deepseek). Sem as tabelas Engram, o `IQ2_XXS` tem cerca de 138 GB e o `IQ1_M` cerca de 121 GB, então os dois leriam experts do SSD no rig.

**O que podemos aprender:**

1. **Técnicas do passo de decode.** O fork junta passes que esperavam um pelo outro, e abre o passo seguinte antes de o host conhecer o token. Alguma delas ajuda um modelo do rig no M4 Max? A [nemochonk-splash-kernels-2027-01](https://github.com/snagnever/macstudio-local-llm/tree/bench/nemochonk-splash-kernels-2027-01/bench/nemochonk-splash-kernels-2027-01) testou duas outras mudanças no código do Splash, sem ganho.
2. **Método de prova.** O autor compara cada kernel novo com o geral, bit a bit, e o texto de 18 respostas antes e depois. Serve para as nossas mudanças de engine?
3. **Cache e respostas.** Em temperature 0, os três textos de 100K deram outra resposta quando vieram do cache, também antes da mudança. Isso afeta os nossos testes de qualidade com cache?
4. **Prefill.** Um comentário relata 4.700 tok/s no oMLX com o pack `oQ4e`, num M5 Ultra, contra 1.226 do fork. O pack é outro e usa 281 GB, então a comparação não é direta.

## Tasks

- [x] **1. Versão.** Sushi 2.0.0, que tem a correção do #1388 (2027-01-01).
- [x] **2. Scripts.** `sushi` no `tools/bench/install_engine.sh`, `scripts/run-arm.sh`, `scripts/ready.py`, as filas e `scripts/decide.py`, com testes (2027-01-01).
- [ ] **3. Pré-voo.** Instalar, baixar o pack 1 e conferir os hashes. Gravar `results/etapa0-preflight.md`.
- [ ] **4. Sonda.** Na etapa 1, conferir que a `cache_probe` lê o TTFT, os tokens e o acerto do cache nas respostas do Sushi.
- [ ] **5. Filas.** Etapas 1 a 5, com `decide.py` depois de cada uma.
- [ ] **6. Resumo.** `results/summary.md`, estado dos pesos no TSV, `campaign.yaml` e `build.py`. Apagar pesos só com aprovação do usuário.
