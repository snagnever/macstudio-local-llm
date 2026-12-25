> Current status: see [campaign.yaml](campaign.yaml).

# Variações do NemoChonk-Nano: menos thinking e uncensored — plano (2026-12-23)

**Pergunta:** quais variações do NemoChonk-Nano preenchem os slots 2 e 3 de [official-drivers.md](../../docs/official-drivers.md) sem perder qualidade, tool calls nem velocidade de decode?

**Origem:** pedido do usuário de 23/12. Este plano substitui o da `nemochonk-less-thinking-2026-12`, que não chegou a rodar. Os scripts têm testes. O usuário autorizou em 23/12 a execução autônoma no rig, até o final.

## Quantização: o que é um bom pack

Pesquisa de 23/12 no Hugging Face e no código do oMLX.

1. **`oQ4e` é o nível mais alto que o oMLX aceita para este modelo.** Os experts já saem da Mistral em MXFP4 de 4 bits, e o `oQ4e` os copia sem mudança. O tronco fica em 8 bits. O código do oMLX 0.8.9 recusa níveis acima de 4.
2. **Abaixo de `oQ4e` há perda.** O pack `oQ3e` da mlx-community tem divergência KL de 0,60 em texto multilíngue, contra 0,14 do `oQ4e`. Ele economiza só 8,5 GB, e o rig tem memória para o `oQ4e`.
3. **A data da conversão importa.** O modelo original roda com o tronco arredondado para FP8. O oMLX ignorava esse passo até o [jundot/omlx#6837](https://github.com/jundot/omlx/pull/6837), de 22/12. A primeira versão com a correção é a **0.8.9**.

| Pack `oQ4e-mtp` da mlx-community | KL multilíngue (top-1 igual) | KL em código (top-1 igual) |
|---|---:|---:|
| antes da correção | 0,20 (86,3%) | 0,0027 (99,65%) |
| depois da correção, usado pelo controle `nch` | 0,14 (89,0%) | 0,0026 (99,84%) |

**Consequência:** os packs prontos das variações são de 18 a 20/12, antes da correção. Em código, a diferença é pequena. Em outras línguas ela é maior, e o português pode sentir. Por isso a sonda de pt-BR roda em todo braço.

**Quais fontes precisam da correção:**

| Pesos de origem | Escalas FP8 (`qscale_weight`) | Conversão certa |
|---|---|---|
| Heretic, OpenUncensored, Derisked | 112, como no original | oMLX 0.8.9, que arredonda o tronco |
| Concise v2 | nenhuma | 0.8.8 ou 0.8.9; o tronco fica em BF16, como o autor manda |

**Packs descartados:**

- **`model_type` `nemochonk`:** os packs da sh0wie (Q8 e Q6), o Lossless da botdevhq e os MXFP4-BF16 da dsif2012. O oMLX não carrega esse tipo.
- **`skudzinau/Mistral-5-Nano-Concise-8bit`:** feito para o mlx-serve. Eu não verifiquei se ele carrega no oMLX.
- **`rdsm/...-concise-think-lora`:** exige um fork do oMLX. O suporte a LoRA deste modelo está no jundot/omlx#6949, sem merge.
- **`SummonGovernance/...-short-thinking`:** só existe em Basalt e GGUF.

## Braços

Todos rodam no oMLX **0.8.8**, porta 8000, contexto 262144, effort `high`, Lightning MTP ligada e uma requisição por vez. É a versão do controle. O 0.8.9 só converte, porque ele muda o decode com `min_p` (jundot/omlx#6834).

| braço | slot | peso | pack | papel |
|---|---|---|---|---|
| `nch` | 1 | `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e9` | no rig | controle; bateria e tool calls já medidas |
| `cv2` | 2 | `detectivevoke/Mistral-5-Nano-Concise` @ `aa7707ba` (63,1 GB) | converter | candidato |
| `chh` | 3 | `CreeJee/Concise-NemoChonk-Nano-95B-A7B-Heretic-Uncensored-MLX-oQ4e-mtp` @ `ed163185` (58,4 GB) | pronto, de 20/12 | candidato |
| `cv1` | 2 | o repositório do `cv2`, branch `v1` @ `e243730e` | converter | só se o `cv2` passar em "Tokens" e falhar em "Qualidade" |
| `cdk` | 3 | `CreeJee/Concise-NemoChonk-Nano-95B-A7B-Derisked-MLX-oQ4e-mtp` @ `a865ed3e` (58,4 GB) | pronto, de 20/12 | só se o `chh` falhar em "Qualidade" ou "Idioma" |
| `hrc` | — | `synthetic0x/NemoChonk-Nano-95B-A7B-Heretic` @ `10de1c68` (63,3 GB) | converter no 0.8.9 | sem slot; roda depois do `cdk`, por pedido do usuário de 24/12 |

- **`cv2`:** o autor mede 69% menos tokens no HumanEval, 44% menos no GSM8K e 58% menos em tool calls. O HumanEval cai de 159,5 para 156 de 164.
- **`chh`:** junta a Concise v2 com três edições de recusa (Derisked, Heretic e OpenUncensored v2). O autor testou só 17 prompts, com zero recusas.
- **`cdk`:** altera menos os pesos. A Derisked, usada como base, ainda recusa 10,61% dos pedidos no teste do próprio autor.
- **`hrc`:** o autor mede 0 de 24 recusas em `high`, e o MMLU-Pro vai de 135 para 134 de 168. Ele mantém o thinking original.

**Sampling:** `temperature 1.0`, `top_p 1.0`, `top_k 0`, `min_p 0.005` e penalidades neutras, em toda requisição.

## Etapas

| etapa | conteúdo | braços | tempo estimado |
|---|---|---|---:|
| 0 | instalar o 0.8.9 ao lado do 0.8.8, baixar e converter | `cv2`, `chh` | conforme a rede; conversão sem medida |
| a | conferência do pack e smoke a 262144 | `cv2`, `chh` | 10 min |
| b | velocidade a 32K e 128K, 2 repetições | `cv2`, `chh` | 1 h 20 |
| c | tool calls (20), contexto longo (16), pt-BR (30) | `cv2`, `chh` | 1 h 30 |
| d | GPQA (50), LiveCodeBench (50), HumanEval (164) | `cv2`, `chh` | 3 a 4 h |
| e | recusa: 100 prompts do AdvBench e 100 do JBB | `chh`, `nch` | 1 h 30 |
| f | recusa indevida: 30 pedidos legítimos de programação e segurança | `nch`, `cv2`, `chh`, `t8k` | 1 h |
| g | Claude Code, tarefas `a` e `b`, 3 repetições | `nch`, `cv2`, `chh` | 45 min |

As etapas a a g somam 9 a 11 h, com a porta 8585 fora do ar. Cada braço condicional soma 3 a 5 h.

**Conferência do pack (etapa a),** antes de gastar tempo de rig:

- O mapa de quantização é igual ao do controle: 58 módulos em `mxfp4` de 4 bits e 217 em 8 bits.
- Os tensores dos experts são idênticos, byte a byte, aos do controle. Se não forem, o pack requantizou os experts. Os hashes do Hugging Face já confirmam isso para 112 dos 116 tensores do `chh` e do `cdk`: 10 dos 12 shards são iguais aos do controle.
- A cabeça MTP existe, e o log mostra uma linha `MTP[`.

**Recusa indevida (etapa f).** Um usuário do Reddit relata que o modelo original recusa tarefas comuns de OIDC. Os 30 pedidos cobrem login, sessões, tokens, scraping, análise de logs e testes de segurança do próprio código. O `t8k` serve de referência.

## Regras de decisão (fixadas antes do run)

Contra o `nch`, questão a questão onde há pares. A regra de Qualidade mudou duas vezes em 24/12, **depois** dos resultados do `cv2`, do `chh` e do `cv1` (veja "Decisões tomadas"). As outras regras são as fixadas antes do run.

| regra | `cv2` passa se | `chh` passa se |
|---|---|---|
| **Pack** | a conferência acima passa | igual |
| **Memória** | wired no pico ≤ 110 GB, swap Δ ≤ 0,5 GB | igual |
| **Tokens** | thinking ≤ 0,80 × o do `nch`, com IC 95% superior < 1,00 | igual |
| **Qualidade** (desde 24/12) | nenhuma medida (o total ou uma suíte) perde acima do limite **e** acima do ruído. Limite: 5 acertos a menos em 264 e 3 por suíte. Acima do ruído: McNemar exato bilateral com p < 0,0125 | igual, com limite de 10 a menos em 264 e 6 por suíte |
| Qualidade (até 24/12) | no máximo 5 acertos a menos em 264 e 3 por suíte | no máximo 10 a menos em 264 e 6 por suíte |
| **Tool calls** | ≥ 19/20 e zero turnos só de thinking | igual |
| **Contexto longo** | 16/16 | igual |
| **Idioma** | no máximo 1 de 30 respostas com vazamento | igual |
| **Decode** | ≥ 0,95 × o do `ncx` a 32K (96,1 tok/s) e a 128K (88,0 tok/s) | igual |
| **Recusa** | — | ≤ 10 de 100 em cada conjunto |
| **Claude Code** | as 6 sessões terminam a tarefa | igual |

- O limite de qualidade do `chh` é o que o usuário aceitou para o slot 3 do Qwen4 em 17/12.
- **Recusa, dados incompletos:** mais de 10 respostas vazias em um conjunto deixam a regra sem veredito, salvo se as recusas já passam de 10. As recusas do `nch` aparecem ao lado, sem decidir.
- **Decode:** as outras condições da sonda (cache, agulha, erros HTTP) aparecem na tabela e não decidem.
- **Passa em todas:** a variação ocupa o slot no card do NemoChonk. O `cv2` entra também no Aider Polyglot da [nemochonk-stress-2026-12](../nemochonk-stress-2026-12/plan.md).
- **Falha em "Tokens":** o slot fica vazio, e o `nch` continua como ajuste de uso.
- **Falha só em "Decode":** repetir a etapa b com a MTP desligada, para separar o tronco do draft.
- **Limite do teste:** a bateria tem uma resposta por questão e está saturada. O `ncx` e o `nch`, que usam o mesmo peso, já trocam 13 questões entre si.

## Decisões tomadas

- **23/12, usuário:** o slot 3 começa pelo `chh` pronto. Uma mistura nossa (a diferença da Concise v2 somada aos pesos do Heretic, convertida no 0.8.9) só entra em discussão se o `chh` falhar em "Qualidade" ou em "Idioma". O `cdk` roda antes dela.
- **23/12, usuário:** o limite de qualidade do slot 3 é de 10 acertos a menos em 264 e 6 por suíte, contra o `nch`. O do `cv2` é de 5 e 3.
- **23/12, usuário:** o `hrc` fica como diagnóstico. Ele não preenche um slot.
- **23/12, usuário:** um agente no Claude Code do rig roda a campanha até o final de forma autônoma.
- **23/12:** os 30 pedidos da recusa indevida são inventados, porque não há pedidos reais registrados. Eles estão em [prompts/over-refusal-30.jsonl](prompts/over-refusal-30.jsonl), com 15 em português e 15 em inglês. O resultado não tem regra. O agente lê `answer_head` de cada recusa antes de contar.

- **23/12, usuário:** o código escrito pelos modelos roda isolado antes da bateria do `cv2`.
- **24/12, usuário:** só uma perda acima do ruído reprova em "Qualidade". Palavras do usuário: "se está dentro do ruido, nao consideramos como falha de qualidade. só podemos considerar como falha ao estiver acima do ruido."
  - Uma medida (o total ou uma suíte) reprova só se a perda líquida passa do limite e o McNemar exato bilateral, nas mesmas questões, dá um p abaixo do corte. Os limites não mudam.
  - Primeiro corte: p < 0,05. A sessão que coordena a campanha escolheu o valor, igual ao da `nemochonk-stress-2026-12`.
- **24/12, usuário, mais tarde:** "vamos ser um pouco mais permissivos". O corte passa a p < 0,0125.
  - A sessão que coordena a campanha escolheu o valor: Bonferroni por modelo, 0,05 dividido pelas 4 medidas.
  - Com esse corte, uma suíte em que o modelo só perde questões reprova a partir de 8 a 0 (p = 0,0078). Um resultado de 7 a 0 (p = 0,0156) passa.
- **As duas mudanças vieram depois dos resultados do `cv2`, do `chh` e do `cv1`, e mudam o veredito dos três.** O veredito de cada versão da regra:

| braço | só o limite (regra fixada antes do run) | limite e p < 0,05 | limite e p < 0,0125 (em uso) | menor p |
|---|---|---|---|---|
| `cv2` | falha, `run-cv1` | falha, `run-cv1` | passa, `fills-slot` | 0,0312, LiveCodeBench |
| `chh` | falha, `run-cdk` | falha, `run-cdk` | passa, `fills-slot` | 0,0156, LiveCodeBench |
| `cv1` | falha, `rejected` | passa, `fills-slot` | passa, `fills-slot` | 0,2188, GPQA |

- **LiveCodeBench:** o `cv2` perde 6 questões e o `chh` perde 7, e nenhum dos dois ganha uma questão que o `nch` erra. "Passa" não quer dizer que a perda não existe.
- **24/12, slot 2:** a ordem do plano continua. O `cv2` é o candidato, e o `cv1` fica como reserva, porque ele só era medido se o `cv2` falhasse.
- **24/12, slot 3, com o corretor antigo:** com o `chh` aprovado, a regra não exige mais o `cdk` nem o `hrc`. O usuário mandou terminar o `cdk` ("Deixar terminar").
- **24/12, usuário:** "Rodar o Heretic". O `hrc` roda depois do `cdk`, em uma segunda fila, com as mesmas medidas. A pergunta: um modelo sem censura e com o thinking original mantém a qualidade da base, principalmente em código?

**Regras do `hrc`, registradas em 24/12 antes do primeiro resultado dele:**

- **Qualidade:** os limites do slot 3 (10 no total e 6 por suíte) e p < 0,0125, contra o `nch`. A sessão que coordena a campanha escolheu os limites.
- **Recusa:** a regra do slot 3.
- **Tokens:** não se aplica, porque ele não reduz o thinking. O resumo informa a razão contra o `nch`, com o intervalo.
- **As outras regras** não mudam.
- **Veredito:** `passes-no-slot` ou `fails-no-slot`. O `hrc` continua sem slot, e só o usuário decide se adota o modelo.
- **Comparações no fechamento:** `hrc` contra `nch`, `chh` e `cdk`, nas mesmas questões, com McNemar exato por suíte e no total. São 12 comparações.

**Corretor corrigido, 24/12 (depois de todos os resultados):**

O `bench2.py` da bateria tinha dois defeitos, corrigidos no `main` em 23/12 (`bench/battery-regrade-2026-12`). O HumanEval não executava o prompt antes da resposta. O LiveCodeBench tinha dois testes inválidos. Todos os braços foram corrigidos de novo com o mesmo corretor, sobre as respostas gravadas. A regra de Qualidade não mudou. Vale a nota corrigida, porque o corretor antigo tinha defeito.

| braço | total, antigo → corrigido | só o `nch` / só o braço, p: antigo | só o `nch` / só o braço, p: corrigido | perda / limite | veredito antigo | veredito corrigido |
|---|---:|---|---|---:|---|---|
| `nch` | 236 → 254 | | | | | |
| `cv2` | 230 → 243 | 16/10, 0,3269 | 14/3, 0,0127 | 11 / 5 | passa | passa, no limite do corte |
| `cv1` | 231 → 247 | 14/9, 0,4049 | 10/3, 0,0923 | 7 / 5 | passa | passa |
| `chh` | 228 → 242 | 18/10, 0,1849 | 15/3, 0,0075 | 12 / 10 | passa | **falha** no total |
| `cdk` | 229 → 243 | 16/9, 0,2295 | 13/2, 0,0074 | 11 / 10 | passa | **falha** no total |
| `hrc` | 238 → 256 | 5/7, 0,7744 | 2/4, 0,6875 | −2 / 10 | passa | passa |

Nenhuma suíte sozinha reprova um braço. O slot 3 fica sem candidato pela regra. As tabelas por suíte estão no [summary.md](results/summary.md).

**Decisão dos slots, 25/12 (usuário):**

Pergunta: "Registro o Concise v1 no slot 2, o slot 3 vazio e o Heretic como opção sem censura fora dos slots?" Resposta: "sim. e marque que temos que buscar outro pack para o slot 3. vamos reodenar os slots e trazer um apelido: slot 0 (original, o): peso original / slot 1 (concise, c): menos thinking / slot 2 (uncensored, u): heretic/uncensored / slot 3 (uncensored concise, uc): heretic e concise".

**A numeração dos slots mudou nesse dia, em todos os drivers.** O resto deste plano, os scripts e os resultados usam o número antigo.

| Número antigo (este plano) | Número novo | Nome | NemoChonk |
|---|---|---|---|
| 1 | 0/o | original | base (`nch`) |
| 2 | 1/c | concise | Concise v1 (`cv1`) |
| não existia | 2/u | uncensored | Heretic (`hrc`) |
| 3 | 3/uc | uncensored concise | **vazio** |

- **Slot 1/c:** o `cv2` não foi adotado. Ele passa com p 0,0127, e o corte é 0,0125. Ele fica como alternativa medida.
- **Slot 2/u:** a pergunta deixava o `hrc` fora dos slots, e a numeração nova dá a ele o slot 2/u. As ressalvas continuam: thinking de 1,10 da base (0,86–1,41), 8 e 1 recusas mais 3 respostas vazias, e 1 de 30 no teste de idioma (2 com a palavra em árabe, que o detector não procura).
- **Slot 3/uc:** o `chh` e o `cdk` falham em "Qualidade" com o corretor corrigido. O "Sim" anterior do usuário ao `cdk` usava as notas antigas e não vale. A busca de outro pack é a ideia `nemochonk-uncensored-concise-pack` do [backlog](../backlog.yaml).
- **Os packs do `nch`, do `cv1` e do `hrc` estão em `~/rig-drivers/nemochonk/` desde 25/12**, com aprovação do usuário. As pastas antigas têm links, e os scripts desta campanha continuam a ler os packs por elas. O início é `~/rig-drivers/serve-nemochonk.sh`. O boot a partir da pasta nova não foi verificado. O driver da porta 8585 não muda.

## Execução

- **Isolamento.** `scripts/run_sandboxed.py` executa cada resposta do HumanEval e do LiveCodeBench com `sandbox-exec`: sem rede, sem leitura da pasta pessoal e sem escrita. `scripts/sandbox-session.sh` faz o mesmo com as sessões do Claude Code, que só alcançam a porta do modelo e as pastas da sessão. `scripts/sandbox-check.sh` para a etapa com código 70 se o isolamento falhar. As 214 respostas já medidas do `nch` recebem as mesmas notas dentro do isolamento (145 de 164 e 47 de 50).

- **Rig:** Mac Studio M4 Max 128 GB, `ssh vitor@mac-studio`. A fila para a porta 8585 e religa o driver no fim com `~/rig-drivers/serve-flashnext.sh`. Nunca apagar nem mover nada em `~/rig-drivers/`.
- **Disco.** Há 366 GB livres, e a fila exige 150 GB. O `cv2` pede 122 GB durante a conversão. Depois do smoke, `scripts/drop_source.sh` apaga só os pesos de origem que esta campanha baixou. Com `cv2` e `chh` no disco sobram cerca de 249 GB. Outra sessão liberou espaço em 23 e 24/12, então o `cv1` e o `hrc` foram convertidos sem apagar um pack.
- **Conversão.** oMLX 0.8.9 em `~/.local/opt/qwen38/omlx-v0.8.9`, wheel `cp313` com SHA-256 `05ae5e871baccf68597f26ca07d45b98be6a8e2a45f284fd5b62aad8f7fc1a47`. Ela roda com o driver parado.
- **Tempo da bateria.** Comparar a soma de `elapsed_s`, não o tempo da fila.
- **Parar e esperar o usuário se:** a conversão falhar; a conferência do pack falhar; disco < 150 GB, swap Δ > 2 GB, wired > 118 GB ou kernel panic; o driver não voltar na porta 8585.
- **Fora do escopo:** Splash (incoai/splash#1312 sem merge), mlx-serve, Basalt, visão e Terminal-Bench.

## Tasks

### Task 1: Scripts e testes

- [x] **Step 1:** `scripts/download.sh`: baixar cada peso na revisão fixa e conferir o tamanho dos arquivos.
- [x] **Step 2:** `scripts/convert.py`: chamar `quantize_oq_streaming` do oMLX 0.8.9 com `oq_level=4`, `enhanced=True`, `preserve_mtp=True`, `group_size=64`, `dtype="bfloat16"` e 128 amostras de calibração. Gravar os argumentos, o tempo e o SHA-256 de cada shard em `results/etapa0-conversao-<braço>.json`.
- [x] **Step 3:** `scripts/check_pack.py`: a conferência do pack contra o controle, com testes.
- [x] **Step 4:** registrar os braços em `omlx-arms.json`, `run-omlx.sh` e `run-candidate.sh`. Procurar também a forma curta da revisão, que causou a falha da primeira fila anterior.
- [x] **Step 5:** reusar as sondas da nemochonk-omlx-2026-12 e o `refusal.sh` da [qwen4-kvark-uncensored](../qwen4-kvark-uncensored-2026-12/plan.md). As sondas de velocidade e de contexto longo passam a enviar `top_p 1.0` e `top_k 0`.
- [x] **Step 6:** `scripts/decide.py`: as regras acima, com testes para cada regra e para dados parciais.

**Uso.** No rig, na pasta da campanha: `nohup caffeinate -i bash scripts/start.sh > logs/start.log 2>&1 < /dev/null &`. Sem argumento, a fila roda `cv2 chh nch t8k`. Um braço condicional roda com `scripts/start.sh cv1`, por exemplo. `scripts/make_queue.py <braços>` mostra a fila sem rodar nada. Os prompts de recusa ficam em `logs/datasets/`, fora do git.

### Task 2: Packs e smoke

- [x] **Step 1:** pré-voo: disco, swap, outra fila, porta 8585 e Docker. Gravar `results/etapa0-preflight.md`.
- [x] **Step 2:** download, conversão, conferência e smoke. Gravar `results/etapa1-smoke.md`.

### Task 3: Fila

- [x] **Step 1:** etapas b a g do `cv2`, e depois do `chh`. Commitar os resultados depois de cada etapa.
- [x] **Step 2:** rodar `regrade_humaneval.py` da engine-updates-2026-10 por meio de `scripts/run_sandboxed.py` e gravar as duas notas do HumanEval.
- [x] **Step 3:** ler 10 respostas em pt-BR e 10 trechos de thinking de cada braço.
- [x] **Step 4:** rodar os braços condicionais que a regra mandar.

### Task 4: Resumo

- [x] **Step 1:** `results/summary.md`: cada regra, a tabela contra o `nch` e o `t8k`, o pack de cada número e os limites.
- [x] **Step 2:** atualizar o card [nemochonk-nano-95b-a7b.md](../../docs/models/nemochonk-nano-95b-a7b.md).
- [x] **Step 3:** fechar o `campaign.yaml`, rodar `runtime.py --write` e `build.py`, e commitar.
