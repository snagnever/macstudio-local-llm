> Current status: see [campaign.yaml](campaign.yaml).

# DeepSeek-V4.1-Flash-1214 no Sushi — runbook (2026-12-26)

**Perguntas:**

1. O DeepSeek-V4.1-Flash-1214 roda no rig com velocidade útil para uso sob demanda, sem swap e sem loops?
2. Ele resolve mais problemas difíceis que o driver Flash-Next Swift 1.5?

**Origem:** pedido do usuário de 26/12. O papel em teste é "modelo sob demanda", por exemplo uma revisão de código durante a noite. Ele não é candidato a driver.

## O que já se sabe

- **Modelo.** 763B parâmetros: 552B de pesos principais e 196B de tabelas Engram. São 16B ativos por token, contexto de 1M e licença MIT ([card](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214)).
- **Como cabe em 128 GB.** O Sushi mantém parte dos experts na memória e lê o resto do SSD. As tabelas Engram ficam sempre no SSD.
- **Histórico no rig.** Na [deepseek-v4-flash](../deepseek-v4-flash/), só o ds4 serviu bem, e o pack de 2 bits não virou driver. A [degeneration](../degeneration/) ligou os loops à quantização de 2 bits.
- **Nenhuma medida publicada é de M4 Max.** As medidas abaixo são do Sushi 1.x. O M5 tem aceleradores neurais que o M4 não tem, então o prefill do rig deve ficar abaixo dos números de M5.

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
| **2** | [beamster 2.7bpw v2](https://huggingface.co/beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-2.7bpw) | `18a9075` | 196,6 GB | 399,6 GB | KLD 0,0414; top-1 94,6% (código 98,3%, raciocínio 93,2%) | etapa 4: mais qualidade, mais leitura do SSD |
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

## Braços

| braço | pack | `--memory-budget-gb` (GiB) | viés do cache de experts |
|---|---|---:|---|
| 1.75 exato (`d175`) | 1 | 96 GiB | desligado |
| 1.75 com mais memória (`d175m`) | 1 | 108 GiB | desligado |
| 1.75 com viés (`d175b`) | 1 | a melhor das duas acima | 0,35, com perda de precisão |
| 2.7 (`d270`) | 2 | a mesma do `d175b` | o escolhido na etapa 2 |

Todos usam effort `high`, temperature 1.0, top_p 1.0, uma requisição por vez, `--no-vision` e DSpark ligado. O viés (`--expert-cache-bias`) troca experts raros por experts que já estão na memória, então ele muda as respostas. O 0,35 vem do [#1145](https://github.com/beamivalice/sushi/issues/1145), medido na 1.x. A 2.0.0 aceita o número, mas também tem níveis prontos que se calibram por camada, e o mais próximo é `low` (0,40). Escolher entre os dois no cartão de desenho.

**Referência:** o driver `t8k` (Flash-Next Swift 1.5 `IQ4_XS`, tabela n-gram `Q8_0`, Splash 1.8.2, `xhigh`) faz `T_turno` de 5,8 s, 119 tok/s e cold TTFT de 158 s a 128K. `T_turno` é a mediana do TTFT do `tool_turn` mais 512 tokens divididos pela mediana do decode quente.

## Etapas

| etapa | conteúdo | tempo |
|---|---|---:|
| 0 | disco, instalação, download do pack 1, hashes | depende da rede (332 GB) |
| 1 | smoke do `d175`: load, 4K, uma tool call, memória | 20 min |
| 2 | velocidade a 32K e 128K: `d175`, `d175m`, `d175b`, 2 boots cada | até 3 h |
| 3 | estabilidade do melhor braço: 20 sessões de tool call, 10 respostas longas para achar loops | medir na etapa 1 |
| 4 | pack 2: download, smoke e velocidade do `d270` | até 1h30, fora o download |
| 5 | qualidade: a lista [`lcb-hard-100`](../../docs/standard-benchmarks.md#the-names-of-the-livecodebench-lists) | medir com 10 problemas |

A etapa 4 roda só se a etapa 2 passar. A etapa 5 roda no melhor braço que passar na etapa 3.

## Regras de decisão (fixadas antes do run)

Os limites de velocidade são uma escolha para uso sob demanda. Eles não vêm de medida.

| regra | passa se |
|---|---|
| **Carga** | o modelo sobe e responde a 4K com a resposta certa |
| **Memória** | swap Δ ≤ 0,5 GB e wired ≤ 118 GB em todo boot |
| **Prefill** | cold TTFT ≤ 600 s a 128K |
| **Decode** | decode quente ≥ 20 tok/s a 128K, com sampling |
| **Turno** | `T_turno` ≤ 30 s a 128K |
| **Loops** | zero loop em 10 respostas longas |
| **Tool calls** | ≥ 19 de 20 sessões certas |
| **Qualidade** | mais acertos que o `t8k` nos mesmos 100 problemas, com intervalo pareado de 95% acima de zero |

- **Tudo passa:** propor ao usuário o DeepSeek como modelo sob demanda, com o custo em disco e o tempo por tarefa.
- **"Qualidade" não separa:** o DeepSeek não ganha papel no rig, porque é mais lento que o driver.
- **"Carga" ou "Memória" falha no pack 1:** parar. Propor ao usuário o ds4 ou o `IQ1_S` da ISTA.
- **"Prefill" ou "Decode" falha em todos os braços:** parar antes da etapa 4, porque o pack 2 lê mais do SSD.
- **`d175b` só vence se** o decode for ≥ 1,15 × o do melhor braço exato. Senão, fica o exato.

## Execução

Estado do rig em 31/12 ([nota](../../research/rig-stack-updates-20261231.md#pendências-da-campanha-do-deepseek-1214)): macOS 26.7.5 (o Sushi pede 26.2), `iogpu.wired_limit_mb` em 0 depois do reinício de 26/12, `sushi` não instalado. O disco tinha 1,0 TB livre em 26/12: medir de novo.

- **Disco:** o pack 1 ocupa 332,1 GB e o pack 2 mais 196,6 GB. Parar se o disco livre ficar abaixo de 300 GB.
- **Instalação:** baixar `sushi-bin-macos-arm64.tar.gz` da [v2.0.0](https://github.com/beamivalice/sushi/releases/tag/v2.0.0) para `~/.local/opt/qwen38/sushi-v2.0.0/` e conferir o SHA-256 (`4ee4dacff0fc7102850c4c641fe9422008044fa18f343a94cc9b879164ab0652`, 99,6 MB).
- **Download com revisão fixa** (o `sushi pull` não documenta uma opção de revisão):

  ```bash
  uvx --from huggingface_hub hf download beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw --revision 46af6eb13ef4033b1b698fcd4b743772dbb64562 --local-dir ~/.cache/local-llms/deepseek-1214-sushi-2026-12/stq-1.75bpw
  ```

- **Registro do peso:** antes do download, incluir a linha `testing` em `tools/scripts/rig-weights.tsv`, no PR que inicia a campanha.
- **Servidor:** `127.0.0.1:12345`, sem acesso pela rede.
- **Limite de wired:** o orçamento de 108 GiB pede `iogpu.wired_limit_mb` ≥ 120000. O [guia da 2.0.0](https://github.com/beamivalice/sushi/blob/v2.0.0/docs/usage.md#deepseek-launch) recomenda 125000, com `vm.global_user_wire_limit` e `vm.user_wire_limit` em 131072000000. Sem os dois últimos, o macOS limita a memória wired e o prefill fica mais lento, sem erro. Os três voltam ao padrão no reboot, e só o usuário os define.
- **Quem executa:** uma [sessão do app do Claude na conexão SSH `macstudio`](../../AGENTS.md#long-work-on-the-rig-a-desktop-session-on-the-rig-not-a-headless-agent).
- **Antes da primeira fila:** `rig hold deepseek-1214-sushi-2026-12`, que para o driver e trava o painel. Nenhum outro modelo cabe junto. Parar também o serviço de embeddings, com `~/rig-drivers/embed-service.sh stop`, porque a etapa 2 mede velocidade. Nunca alterar `~/rig-drivers/`.
- **Depois da última fila, com qualquer resultado:** `rig release deepseek-1214-sushi-2026-12`, `~/rig-drivers/embed-service.sh` (sem argumento, liga o serviço) e `rig load flashnext-concise`.
- **`rig pause --now` e `--live-text`:** decidir ao escrever os scripts. As etapas 1 a 4 medem velocidade e não usam `--live-text`.
- **KV cache:** o Sushi grava até 20 GB em `~/.sushi/kv-cache`. Medir e registrar.
- **Registro:** cada linha tem `wall_start`, `wall_end`, `prompt_tokens`, `completion_tokens`, leitura do SSD e taxa de acerto do cache de experts.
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
- [ ] **2. Scripts.** Incluir `sushi` no `tools/bench/install_engine.sh`. Usar [tools/bench/](../../tools/bench/README.md) para o servidor, a fila e a sonda. Criar `scripts/serve-arm.sh`, `scripts/chain.sh` e `scripts/decide.py`, com testes para cada regra.
- [ ] **3. Sonda.** Conferir que a `cache_probe` lê o TTFT, os tokens e o acerto do cache nas respostas do Sushi.
- [ ] **4. Pré-voo.** Pedir ao usuário os três limites de wired. Registrar o peso, instalar, baixar o pack 1 e conferir os hashes. Gravar `results/etapa0-preflight.md`.
- [ ] **5. Filas.** Etapas 1 a 3. Escrever o tempo previsto da etapa 5 neste plano.
- [ ] **6. Pack 2.** Etapa 4, se a regra permitir: baixar sem os arquivos `engram-*` e clonar os do pack 1.
- [ ] **7. Qualidade.** Etapa 5, depois da lista de 100 problemas pronta.
- [ ] **8. Resumo.** `results/summary.md`, estado dos pesos no TSV, `campaign.yaml` e `build.py`. Apagar pesos só com aprovação do usuário.
