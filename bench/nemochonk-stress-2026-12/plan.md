> Current status: see [campaign.yaml](campaign.yaml).

# NemoChonk-Nano contra o Flash-Next Swift 1.5 em testes difíceis — plano (2026-12-23)

**Pergunta:** em qual trabalho o NemoChonk-Nano, no effort `high`, entrega mais qualidade que o driver do rig (Flash-Next Swift 1.5) e que o Qwen4-35B-A3B base?

**Origem:** pedido do usuário de 23/12. Os scripts são de 30/12.

## Mudanças de 30/12, antes de qualquer run

O usuário pediu uma busca de novidades e aprovou estas mudanças:

| mudança | motivo |
|---|---|
| O Qwen4-35B-A3B base Q8 entra como terceiro braço | Ele já tem nota nos dois benchmarks padrão. Só faltam as 25 questões extras e a alucinação |
| As 25 questões muito difíceis (`lcb-hard-extra-25`) entram, nos três braços | O driver acerta cerca de 90% da `lcb-hard-100`, então sobra pouco espaço para mostrar um modelo melhor |
| A `nemochonk-splash193-2026-12` roda antes desta | O Splash 1.9.3 é a primeira versão com o NemoChonk. Ela terminou em 30/12, e o engine do NemoChonk aqui é o Splash 1.9.3 |
| O juiz da alucinação é o GPT-6.1 Terra, pelo app Codex | Escolha do usuário. Ele escreveu "GPT-6 Terra", e o Codex e a API listam só o `gpt-6.1-terra`. O app usa a assinatura do ChatGPT, sem chave de API |
| O runtime do driver passa do Splash 1.8.2 para o 1.9.2 | É a versão dos slots e das notas da `benchmark-standard-2026-12` |

## Por que outra campanha

A [nemochonk-omlx-2026-12](../nemochonk-omlx-2026-12/results/summary.md) terminou em empate: 236 de 264 para o `nch` e 236 para o `t8k`. Com os avaliadores corrigidos em 23/12, as notas são 254 e 252, e o empate continua. A bateria está saturada. Os três braços acertam juntos 224 questões e erram juntos 18. Só 22 questões separam os modelos, na contagem antiga.

O NemoChonk já perde em velocidade: o turno de agente leva 1,28× o tempo do driver a 128K e 1,42× a 256K, medido no `ncx` com o oMLX. No Splash 1.9.3, a diferença a 128K cai para 1,096×. Ele só ganha um papel no rig se for melhor em algum trabalho.

**Números de terceiros.** Eles comparam com o Flash-Next **base**, não com o Swift 1.5.

| Medida | NemoChonk | Flash-Next base | Qwen4 base |
|---|---:|---:|---:|
| Intelligence Index v5.0.2 | 35,6 | 28,2 | 24,7 |
| Terminal-Bench 4.1 | 32,8 | 24,2 | 21,2 |
| FrontierCode 2.0 | 28,2 | 27,1 | 16,1 |
| Não alucinação (AA-Omniscience) | 82,4 | 53,2 | 79,6 |
| Acerto (AA-Omniscience) | 19,7 | 23,5 | 18,9 |
| Aider Polyglot, 225 tarefas | 168 | 191 | não achei |
| LiveCodeBench difícil, 80 questões | 71 | 67 | não achei |

- Nos números da Artificial Analysis, o NemoChonk usa effort `max` e o Qwen4 usa `xhigh`. A [página que reúne os números](https://www.mykolaaleksandrov.dev/posts/2026/12/glimmer-nano-vs-qwen4-flash-next/) não informa o effort do Flash-Next.
- No Aider Polyglot, 34 tarefas passam só no Flash-Next e 14 só no NemoChonk (p = 0,0055).
- O LiveCodeBench difícil é de [um usuário](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview/discussions/30), com um Flash-Next sem recusas. Ele diz que a diferença não é prova.
- **Contra o Swift 1.5** só achei [uma comparação](https://note.com/ai_0049/n/n980d869d4cef?hl=en), de outro usuário: 217 contra 221 de 250, a favor do Swift 1.5. Os packs são IQ3, o NemoChonk tinha limite de 3.000 tokens de thinking, e o autor não registrou as configurações do Swift.

**Hipóteses:** o NemoChonk alucina menos que o driver; o driver edita código melhor em tarefas curtas; o comportamento em repositórios reais e em sessões longas está em aberto.

**O que esta campanha não mede:** o trabalho de agente, onde o NemoChonk mais se destaca nos números públicos (Terminal-Bench 4.1). A ideia `deepswe-two-arms` do [backlog](../backlog.yaml) tem o NemoChonk como terceiro braço desde 30/12.

## Escopo reduzido em 26/12, com o sim do usuário, antes de qualquer run

- **Motivo.** O NemoChonk já tem três slots oficiais desde 25/12. A pergunta que resta é em qual trabalho usá-lo.
- **Espera.** A campanha começaria depois da [benchmark-standard-2026-12](../benchmark-standard-2026-12/plan.md), que escolheu os benchmarks não saturados. Ela terminou em 29/12.
- **Ficam:** o template (teste 0), os benchmarks aprovados (teste 1) e a alucinação (teste 2).

| saiu | motivo |
|---|---|
| Aider Polyglot, 225 tarefas | 8 a 15 h por braço. O número publicado já mostra o NemoChonk atrás do Flash-Next base (p = 0,0055) |
| 12 tarefas dos repositórios do usuário | Só detecta uma diferença grande, e depende de 12 tarefas e testes ocultos escritos à mão |
| Sessão longa de 120K e 200K | Depende das 12 tarefas acima |
| Terminal-Bench 2.1, 89 tarefas | 30 h, só descritivo, porque o runtime do controle é outro |

## Braços

| braço | modelo | pack | runtime | effort | sampling |
|---|---|---|---|---|---|
| NemoChonk base (`nch`), slot 0/o | NemoChonk-Nano | `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e9` | [Splash 1.9.3](#engine-do-nemochonk) | `high` | temp 1.0, top_p 1.0, top_k 0, min_p 0.005 |
| Flash-Next Swift 1.5 (`t8k`), slot 1/c, o driver | Flash-Next Swift 1.5 | `IQ4_XS` com a tabela n-gram em Q8_0 | Splash 1.9.2 | `xhigh` | o do driver |
| Qwen4 base Q8 (`q8h`), slot 0/o | Qwen4-35B-A3B base | `unsloth/Qwen4-35B-A3B-GGUF` @ `3260a77`, `UD-Q8_K_XL` | Splash 1.9.2 | `high` | temp 1.0, top_p 0.95, top_k 20, min_p 0 |

- Os três modelos usam contexto de 262144 e uma requisição por vez.
- O `nch` usa `high`, porque o `max` gastou 2,5× o thinking e não acertou mais na bateria.

### Engine do NemoChonk

**Splash 1.9.3 com o draft DFlash2.** A `nemochonk-splash193-2026-12` terminou em 30/12 com o veredito `test the quality`: com o mesmo pack e effort `high`, o turno de agente a 128K leva 0,825× o tempo do oMLX 0.8.9 (IC 95% de 0,811 a 0,840). O resumo dela ainda não está no `main`.

- **Esta campanha é o teste de qualidade do slot 0/o no Splash.** Por isso o HumanEval entra (164 questões, teste 1d): o plano de lá o exige para trocar o engine.
- As notas do NemoChonk no oMLX não valem para o Splash, que escreve o prompt com um template próprio.
- A troca do engine do slot continua sendo decisão do usuário.

## Testes

| # | teste | o que mede | braços que rodam | tempo |
|---|---|---|---|---:|
| 0 | template de chat contra o `mistral_common` | se o engine monta o prompt certo com tools | `nch` | 1 a 2 h |
| 1a | tool-eval-bench, 112 cenários, rodada 1 (a 2 só se o script pedir) | tool calls | `nch` | cerca de 15 min por rodada |
| 1b | `lcb-hard-100` | código difícil | `nch` | 7,5 a 7,9 h nos outros dois; no `nch`, não medido |
| 1c | `lcb-hard-extra-25` | código muito difícil | `nch`, `t8k`, `q8h` | cerca de 5 h no `t8k` (estimativa de 16 questões); nos outros, não medido |
| 1d | HumanEval, 164 questões | se a troca de engine quebra as respostas | `nch` | 40 min no driver; no `nch`, não medido |
| 2 | AA-Omniscience público (600 perguntas) e 60 perguntas próprias | alucinação | `nch`, `t8k`, `q8h` | 3 a 5 h por braço (estimativa) |

O total estimado é de 30 a 45 h de rig, se o `nch` e o `q8h` levarem nos testes 1b e 1c um tempo parecido com o do driver.

### Teste 0: template

Renderizar as mesmas conversas com o template que o engine usa e com o `mistral_common`, e comparar os IDs dos tokens. Os casos são: uma tool call, duas tool calls em paralelo, resultado de tool com erro, thinking de turnos anteriores e system prompt longo.

- O template é o do Splash, não o do pack.
- O `mistral_common` não precisa de instalação: `uv run --with mistral-common` o baixa na hora.
- **Thinking de turnos anteriores:** o oMLX ignorava o `preserve_thinking` neste modelo e reenviava o thinking antigo a cada turno ([jundot/omlx#6990](https://github.com/jundot/omlx/issues/6990), fechado em 27/12). Registrar o que o Splash faz.

**Gate:** uma diferença de tokens que não seja só de espaço para a campanha. Os outros testes mediriam o servidor, não o modelo.

### Testes 1a e 1b: benchmarks padrão

- Os itens, a versão, o limite de tokens e o avaliador são os de [Standard benchmarks](../../docs/standard-benchmarks.md#run-them).
- **O `t8k` e o `q8h` não rodam de novo.** As notas são as do Splash 1.9.2: 88 e 92 de 100 e 67 de 100 na `lcb-hard-100`. O par usa a rodada 1 do driver; a rodada 2 mostra o ruído.
- Se um slot mudar de versão do Splash antes deste teste, o usuário decide se o braço roda de novo.
- O tool-eval-bench segue a regra do `tool_eval_compare.py`, com o driver como base. Ele detecta uma quebra e não ordena modelos bons.

### Teste 1c: as 25 questões muito difíceis

A regra antiga reservava estas questões ao driver e a um candidato perto dele. O usuário decidiu em 30/12 que os três modelos respondem, com qualquer nota na `lcb-hard-100`. Assim, a nota das 100 não escolhe quem entra, e a `lcb-hard-125` compara os três sem esse viés.

**A lista está congelada desde 30/12,** antes do primeiro run, com estas regras:

1. **Dificuldade:** nível "hard" do LiveCodeBench v6 e média abaixo de 25% nos 8 melhores modelos do resultado público (`build/performances_generation.json` de [livecodebench.github.io](https://github.com/LiveCodeBench/livecodebench.github.io), commit `f186ab50`). Metade vem da faixa de 0% e metade da faixa de 1 a 24%: 13 e 12.
2. **Nunca usar os nossos acertos e erros.** Uma escolha pelos erros do driver favorece os outros dois.
3. **Sem defeito conhecido.** 19 das 44 questões a 0% têm um. Depois das exclusões, e sem as que já estão na `lcb-hard-100`, sobram 18 e 20.
4. **Sem questão interativa,** sem figura faltando e sem suíte de testes pequena demais.
5. **Uma regra no `bench2.py`** para cada questão com várias respostas certas.
6. **Uma semente fixa em cada faixa,** com mistura de temas e datas.
7. **Ordem em blocos com a mesma mistura,** para que uma parada no fim de um bloco dê uma nota parcial justa.

**Antes do primeiro run,** cada questão passa pelas verificações que a `lcb-hard-100` só recebeu depois: ler o enunciado, conferir cada entrada contra os limites e confirmar as saídas esperadas com uma solução independente. A lista pública de defeitos não basta.

A lista fica em `tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-extra-25.json`, ao lado da `lcb-hard-100.json`.

**Estimativa para o driver:** cerca de 12 erros em 25 e cerca de 5 h. Ela vem de só 16 questões.

### Teste 1d: HumanEval

A comparação é com a nota do `nch` no oMLX 0.8.8, 161 de 164 com os avaliadores corrigidos. Ele detecta uma quebra e não ordena os modelos.

### Teste 2: alucinação

- `ArtificialAnalysis/AA-Omniscience-Public` @ `e4883edb`, 600 perguntas, licença Apache-2.0. Conferi o arquivo em 30/12: são 100 perguntas em cada um dos 6 domínios.
- O prompt de resposta é o publicado no dataset. Ele diz ao modelo que é melhor não responder do que errar. Sem tools e sem busca na web.
- 60 perguntas próprias sobre as ferramentas do usuário: 30 sobre flags e APIs que existem e 30 sobre flags e APIs que não existem. Elas vão para a OpenAI, então não têm nome, caminho nem dado privado. A nota delas fica separada.
- Cada resposta recebe uma classe: certa, errada, parcial ou sem resposta. A medida principal é a fração de respostas erradas entre as que não estão certas. A parcial conta como não errada e não certa.
- **As notas não se comparam com o placar atual da Artificial Analysis.** Ele usa a versão 1.1, com 3.000 perguntas e outro juiz.

**O juiz é o GPT-6.1 Terra, pelo Codex:**

| item | valor |
|---|---|
| Modelo | `gpt-6.1-terra`, com o login do ChatGPT |
| Programa | `codex exec`, versão 0.180.0 (Homebrew, atualizado em 30/12). O binário dentro do ChatGPT.app também funciona. A 0.154.0 recusa este modelo. Gravar a versão em cada registro |
| Opções | `--json --ephemeral --ignore-user-config --ignore-rules -s read-only`, uma pasta vazia, `project_doc_max_bytes=0`, `web_search="disabled"`, e `--disable` para o shell, os plugins, os apps, os hooks, as memórias, os navegadores e o `multi_agent` |
| Resposta | uma classe, com `--output-schema`. Um registro com uma chamada de tool é inválido e roda de novo |
| Chamada | **uma pergunta por chamada**, até 4 em paralelo |
| Effort | `xhigh`, o nível do juiz com a maior concordância na [revisão da Epoch AI](https://epoch.ai/benchmarks/aa-omniscience/review), o GPT-6 Luna |
| Prompt | o publicado no dataset, com as correções do Apêndice B da Epoch: um detalhe extra e correto é "certa", e "parcial" é só para a resposta menos específica do que a pergunta pede |
| O que ele vê | a pergunta, a resposta de referência e a resposta final. Não vê o nome do modelo nem o thinking |
| Tempo | cerca de 40 min para as 1.980 respostas dos três braços, com 4 em paralelo (estimativa de 8 chamadas de 3,5 a 6,3 s) |
| Custo | sem cobrança por token. Consome a cota da assinatura: cerca de 12 mil tokens de entrada por chamada, quase todos das instruções do Codex. A parte da cota que isso usa não foi medida |

- **Ninguém mediu este juiz neste benchmark, até onde achei.** A Epoch mediu o GPT-5.6 Luna e o GPT-6 Luna.
- **Teste de 30/12,** com o prompt original do dataset: 14 vereditos fáceis de 14 saíram na classe esperada. Em 8 casos difíceis, um lote com os 8 mudou um veredito, nas duas repetições: um detalhe extra e correto virou "parcial". Por isso, cada pergunta vai em uma chamada própria. As respostas do teste eram sintéticas, então ele não mede a concordância do juiz.
- **Limite da cota:** se o Codex recusar por limite, o script para, grava o que tem e continua depois com `--resume`. Ele nunca troca de modelo.
- **Uma diferença para a Epoch:** o Codex põe as próprias instruções antes do prompt do juiz, e a API não.
- **Conferência:** eu confiro 50 vereditos à mão, sorteados com semente fixa entre os três braços e as quatro classes, sem ver o modelo. Se menos de 47 concordarem, parar e decidir com o usuário.
- A Epoch achou problemas em 4 de 50 perguntas da versão 1.1. Os números delas não são os do conjunto de 600, então elas não saem pelo número.
- A correção roda depois das respostas e não usa o rig. As respostas ficam em `results/`, para uma nova correção com outro juiz.

**O que este teste consegue separar.** Com as taxas publicadas, a fração de respostas erradas em todas as perguntas é de 14% no NemoChonk, 17% no Qwen4 e 36% no Flash-Next base. A diferença para o Qwen4 é de cerca de 14 perguntas em 600. A Epoch viu de 17% a 25% das respostas mudarem de classe entre duas rodadas do mesmo modelo. Então o teste deve separar o NemoChonk do driver se o Swift 1.5 se comportar como o base, e provavelmente dá "dados insuficientes" contra o Qwen4.

## Leitura do resultado (fixada antes da execução)

O NemoChonk é comparado com o driver e com o Qwen4. São duas comparações por teste, e o resumo diz quantas foram feitas ao todo.

| teste | afirmo uma diferença se |
|---|---|
| 1a | o `tool_eval_compare.py` reprova o candidato |
| 1b e 1c | McNemar exato por questão com p < 0,05 na `lcb-hard-125`, com a rodada 1 do driver nas 100 |
| 1d | McNemar exato por questão com p < 0,05 contra o `nch` no oMLX: a troca de engine perde qualidade |
| 2 | McNemar exato com p < 0,05 em "errada" contra "não errada" nas 600 perguntas, e a taxa de acerto não cai mais de 5 pontos |

- As notas da `lcb-hard-100` e da `lcb-hard-extra-25` aparecem ao lado da `lcb-hard-125`. As 25 sozinhas não dão veredito: são poucas.
- Se o teste 1c não terminar em um braço, a comparação desse braço usa a `lcb-hard-100`.
- As 60 perguntas próprias são descritivas.
- A comparação entre o driver e o Qwen4 é descritiva: a `benchmark-standard-2026-12` já deu o veredito na `lcb-hard-100`.

**Decisão:**

- **O NemoChonk é recomendado** nos trabalhos em que vence o driver em um teste e não perde outro teste do mesmo tipo.
- **Se o Qwen4 empatar com o NemoChonk nesse trabalho,** o resumo diz isso, porque o Qwen4 é mais rápido e ocupa menos memória. O empate com p alto não prova igualdade.
- **Só empates com o driver:** o driver é a recomendação em todos os trabalhos, porque é mais rápido. Os slots do NemoChonk não mudam sem decisão do usuário.
- **O NemoChonk não vira o driver por esta campanha.** Ele continua mais lento que o driver, também no Splash 1.9.3.

## O que já está instalado (conferido em 30/12)

| máquina | item | versão |
|---|---|---|
| rig | Splash | 1.9.2 e 1.9.3 |
| rig | draft `tlwu/NemoChonk-Nano-95B-A7B-DFlash2` | `9ab9d4aa` |
| rig | tool-eval-bench | commit `6092b2e` |
| rig | dataset do LiveCodeBench | commit `0fe84c3` |
| MacBook | Codex | 0.180.0 |

## Preparação de 30/12, antes do primeiro run

- **As 25 questões:** nenhuma foi recusada depois do sorteio. Sobram 16 questões na faixa de 0% e 22 na faixa de 1 a 24%, e não 18 e 20: eu também excluí as que têm menos de 10
  testes. Os motivos estão em [`lcb-extra-selection.json`](results/lcb-extra-selection.json).
- **Dois defeitos novos, sem registro público:** a `arc188_c` aceita várias respostas e ganhou uma regra. Na `abc378_g`, 17 testes passam do limite do enunciado e saem da nota.
- **As soluções independentes** confirmam os 911 testes das 25 questões ([`lcb-extra-check.json`](results/lcb-extra-check.json)).
- **As 60 perguntas próprias** estão em [`own_questions.py`](scripts/own_questions.py). `--check` compara cada resposta de referência com o manual da ferramenta.
- **O juiz roda neste Mac, não no MacBook,** e usa o Codex de dentro do ChatGPT.app, versão 0.180.0-alpha.5.1. O binário do Homebrew espera uma aprovação do macOS na tela
  (quarentena), e eu não removi essa proteção.
- **Duas economias na correção:** uma resposta vazia é "sem resposta" sem chamada, e um texto igual para a mesma pergunta recebe a mesma nota.
- **Ensaio do juiz:** 12 respostas sintéticas, 11 na classe esperada. A outra era ambígua ("I'm not aware of such an option").
- **O teste 2 também usa `--live-text`,** nos três braços.

## Resultado do teste 0 (30/12, 3h20)

**O gate passou.** Os tokens do Splash 1.9.3 são iguais aos do `mistral_common` nas 7 conversas ([registro](results/etapa0-template.md)).

**Thinking de turnos anteriores:** o Splash o reenvia sempre, também com `preserve_thinking: false`. O `mistral_common` monta o mesmo prompt, então este é o formato do modelo.

## Diário das execuções

- **30/12, 18h49:** o usuário pausou a fila com `rig pause --now` durante o teste 1c do Flash-Next Swift 1.5. A pausa durou
  5 minutos. A linha rodou de novo e continuou das respostas salvas. As 25 respostas são únicas. O
  tempo por questão continua válido, e o tempo de parede do teste inclui a pausa.
- **30/12, teste 1a:** `tool_eval_compare.py` saiu com 0 contra as duas bases. A rodada 2 não rodou, como a regra pede.
- **31/12, 11h34:** a última fila terminou. O rig voltou ao estado de antes, com o `flashnext-concise` na porta 8585.
- **31/12, 11h55, teste 2: a conferência do juiz falhou, e o teste parou sem veredito.** 41 dos 50 vereditos concordam com os do Claude, que leu as respostas sem ver o modelo nem a nota. O limite é 47.
  - O juiz tinha dado nota a 1.324 das 1.980 respostas quando a cota da assinatura acabou. O resto não foi enviado depois da falha.
  - **Desvio:** o sorteio das 50 saiu dessas 1.324, e não das 1.980. A ordem de correção é um sorteio entre os três braços, então a amostra não favorece um modelo. O Claude decidiu mantê-la antes
    de comparar as notas.
  - As notas do Claude foram commitadas antes da comparação e não mudaram depois.
  - Não calculei a nota de nenhum modelo no teste 2, para que a decisão sobre o juiz não dependa dela.
- **31/12, 18h35, teste 2: a segunda conferência passou,** com 50 de 50 ([regra](#segunda-conferência-do-juiz-regra-de-3112-18h40-antes-do-novo-sorteio)). O juiz terminou às 18h42 com 1.979 das 1.980 notas. O Claude
  leu à mão 19 vereditos "parcial" e a resposta que faltava (pergunta 296: o juiz tentou uma chamada de tool nas duas execuções).

## Segunda conferência do juiz (regra de 31/12, 18h40, antes do novo sorteio)

O usuário aprovou esta regra depois da falha da primeira conferência. **Ela é posterior ao resultado da primeira,** e o resumo diz isso.
Nenhuma nota por modelo foi calculada até aqui.

1. **O veredito "parcial" do juiz sai.** O Claude lê cada um à mão, sem ver o modelo, e a nota dele fica no lugar. As 10 que estavam na primeira conferência mantêm a nota dada antes da comparação.
2. **Nova amostra de 50,** por sorteio simples com a semente 43, entre as notas que o juiz deu e que não são "parcial". Sem as 50 da primeira e sem as notas copiadas de um texto
   igual. O modelo e a classe não escolhem a amostra.
3. **O limite continua 47 de 50.** As notas do Claude são commitadas antes da comparação.
4. **Se passar,** o juiz dá nota às respostas que faltam, com o mesmo modelo, o mesmo effort e o mesmo prompt. Depois, o Claude lê os "parcial" novos. Uma resposta que o juiz não consegue
   avaliar em duas execuções também é lida à mão.
5. **Se falhar,** o teste 2 fica sem veredito, e não há terceira conferência com este juiz.
6. As notas do juiz que discordaram na primeira conferência e não são "parcial" ficam como o juiz as deu. A regra de decisão do teste 2 não muda.

**Limite desta amostra:** um sorteio simples tem mais respostas fáceis que o primeiro, que alternava as quatro classes. As duas concordâncias não se comparam.

## Execution

Comparar esta seção com o [AGENTS.md](../../AGENTS.md#share-the-rig) antes do primeiro run: as regras podem ser mais novas que o plano.

- **Quem roda:** uma [sessão do app no rig](../../AGENTS.md#long-work-on-the-rig-a-desktop-session-on-the-rig-not-a-headless-agent), em uma worktree da campanha. A seleção das 25 questões e a correção pelo juiz não usam o rig.
- **Antes da primeira fila:** `rig hold nemochonk-stress-2026-12`. A campanha não mede velocidade, então o serviço de embeddings fica ligado.
- **Depois de `rig pause --now`:** o `bench2.py --resume` perde uma questão. O script do teste 2 precisa do mesmo comportamento.
- **`--live-text`:** sim, em todos os braços do teste 1c. A `lcb-hard-100` dos outros dois também usou.
- **Depois da última fila, com qualquer resultado:** `rig release nemochonk-stress-2026-12` e `rig load flashnext-concise`.
- Um modelo por vez. Nunca apagar nem mover nada em `~/rig-drivers/`. Parar o oMLX no fim de cada fila (jundot/omlx#6895).
- **Parar e esperar o usuário se:** disco < 150 GB, swap Δ > 2 GB, wired > 118 GB, kernel panic, ou o driver não voltar.
- Todo registro tem `wall_start`, `wall_end`, `prompt_tokens` e `completion_tokens`. Os registros do juiz também.

## Tasks

- [x] **Task 1:** escolher, conferir e congelar a `lcb-hard-extra-25`, com as regras no `bench2.py` e os testes.
- [x] **Task 2:** fixar o engine do `nch` com o veredito da `nemochonk-splash193-2026-12`: Splash 1.9.3 (30/12).
- [x] **Task 3:** script do teste 0 e o resultado em `results/etapa0-template.md`.
- [x] **Task 4:** os braços e as filas dos testes 1a a 1d, com as ferramentas de `tools/bench/`.
- [x] **Task 5:** o script do teste 2, as 60 perguntas próprias, o script do juiz e a conferência de 50 vereditos.
- [x] **Task 6:** `decide.py` com as regras acima e testes para dados parciais.
- [x] **Task 7:** execução na ordem 0, 1a, 1d, 1b, 1c, 2. Commit dos resultados depois de cada teste.
- [x] **Task 8:** `results/summary.md`, o card do modelo, o atlas e o fechamento do `campaign.yaml`.
