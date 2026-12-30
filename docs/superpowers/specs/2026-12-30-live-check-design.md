# Correção ao vivo: o avaliador na página ao vivo — desenho

Data: 2026-12-30. Estado: aprovado pelo usuário em 2026-12-30. No mesmo dia, depois da construção, o usuário trocou a coluna ao lado do texto por uma
linha abaixo dele. As seções de aparência descrevem a linha, e o protótipo ainda mostra a coluna. Por isso, na aparência da linha e do mapa, este texto
vence.

Protótipo: [2026-12-30-live-check-mockup.html](2026-12-30-live-check-mockup.html). Ele abre no navegador, com respostas gravadas de
`benchmark-standard-2026-12` e correções refeitas com o avaliador atual. Quando este texto e o protótipo divergem na aparência, o protótipo
vence. No comportamento, este texto vence: o protótipo recebe `check` pronto, e não tem o estado "Failed". O código do protótipo é
descartável, a barra preta no topo não faz parte da página, e as fórmulas aparecem sem desenho porque o arquivo não leva o Temml.

Cada decisão tem uma marca: **[usuário]** é uma escolha do usuário; **[proposta]** é uma escolha do autor deste desenho, que a
aprovação do documento confirma.

## Por quê

A [página ao vivo](../../../tools/scripts/rig-live/README.md) mostra o modelo enquanto ele lê, pensa e responde. Depois da resposta, ela
não diz nada até o registro da questão chegar. O registro só tem a nota. Quem acompanha não vê a correção, e não sabe por que uma
resposta está errada sem abrir a questão.

O usuário quer ver a correção enquanto ela acontece, o acerto ou o erro, e o motivo.

O motivo já existe dentro do avaliador, que é um programa: ele roda a resposta com os testes da questão. Hoje o `bench2.py` guarda só um
código, como `fail_test32:mismatch`, com o começo do `stderr` quando o programa para com um erro. Ele descarta a entrada, a saída esperada
e a saída do programa.

## Objetivos

1. Uma pessoa vê, sem abrir nada, que a resposta está em correção, quantos testes já rodaram, e se ela está certa ou errada.
2. Uma resposta errada mostra o motivo em uma frase e, quando existem, a entrada, a saída esperada e a saída do programa.
3. A pessoa vê onde estão os erros no conjunto de questões.
4. Com dados incompletos, a página mostra o que sabe e diz o que falta. Ela nunca inventa um motivo.
5. O resultado ocupa uma só linha, e a pessoa abre os detalhes quando quer.

## Não objetivos

- **Explicar o erro com um modelo de linguagem.** O motivo é determinístico, tirado do avaliador **[usuário]**.
- **Mostrar a correção em um replay.** A gravação de um passo encerrado não lê o arquivo do texto ao vivo, e continua assim. A lista de
  questões do replay mostra o motivo, que vem do registro **[proposta]**.
- **tool-eval-bench, sondas e laços de ferramentas.** Eles ficam sem a linha. O `tool_eval.py` só grava os registros no fim de todos os
  cenários, então a página não tem hoje nenhum resultado parcial deles. Isso é outro trabalho **[proposta]**.
- **Corrigir uma questão enquanto o modelo responde a próxima.** A correção usa o processador da máquina que é medida **[proposta]**.

## Antiobjetivos

- **Mudar uma nota.** `correct`, `grade_reason` e a ordem dos testes ficam iguais, com ou sem o texto ao vivo.
- **Parar um teste.** Uma falha ao publicar a correção nunca encerra o `bench2.py`.
- **Quebrar um script que usa o avaliador.** Campanhas encerradas importam o `bench2` e trocam funções dele.

## Como os dados chegam à página

O avaliador escreve cada etapa no arquivo do texto ao vivo, `logs/<nome>-text.jsonl`, que a página já lê **[usuário]**. Não há
arquivo, serviço ou conexão nova.

```
bench2.py ── resposta ──> live_text.ask()      linhas start, read, think, answer, end
          ── correção ──> live_text (novo)     linhas check, test, verdict
          ── registro ──> <run>.jsonl          campos de hoje + grade_detail (novo)
                               │
reader.py ── Talk + correção ──┴──> step.check ──> SSE ──> check.js
```

### Linhas novas no arquivo do texto ao vivo

O formato da linha não muda: `{"t", "question", "kind", "value"}`. As linhas novas vêm depois do `end` da mesma questão.

| `kind` | `value` | Quando |
|---|---|---|
| `check` | o número de testes que vão rodar, ou `null` quando a correção não tem testes | a correção começa |
| `test` | quantos testes já terminaram | no máximo uma linha a cada 0,25 s, e sempre no último teste |
| `verdict` | `{"correct": true, false ou null, "done": n ou null, "of": n ou null, "reason": motivo ou null}` | a correção termina |

- O número de testes não conta os que o avaliador pula (`LCB_INVALID_TESTS`).
- Um pedido que falhou (`error`), ou uma resposta que chegou ao limite de tokens sem texto, não tem linhas de correção. O registro já
  separa os dois casos, e a página também: "Failed" e "No answer".
- Como na escrita do texto, um arquivo que não aceita a linha gera um aviso no `stderr`, e o teste continua.
- Uma página antiga ignora os tipos novos, e uma página nova aceita um arquivo sem eles.

### O motivo

`reason` tem `kind` e só os campos que esse tipo usa. Cada texto tem no máximo 300 caracteres, com `…` no fim quando foi cortado: a entrada
de um teste do LiveCodeBench chega a 16,8 MB.

| `kind` | Vem de | Campos | Frase na página, depois de "Wrong" |
|---|---|---|---|
| `output` | livecodebench | `test`, `input`, `expected`, `got`, `many` | Test 33 of 44 gave another output. |
| `error` | livecodebench, humaneval | `test`, `input`, `expected`, `error` | The program stopped with an error in test 1 of 24. |
| `timeout` | livecodebench, humaneval | `test`, `input`, `expected` | Test 7 of 40 took too long. |
| `choice` | mmlu, gpqa | `expected`, `got` | It chose B, and the right answer is D. |
| `value` | math, drop | `expected`, `got` | It gave another answer. |
| `missing` | todos | `what`: `code` ou `result` | The answer has no code. / The answer has no result. |
| `cut` | todos | nenhum | The answer reached the token limit. |

- `test` é a posição entre os testes que rodam, a partir de 1, para combinar com `of`. O humaneval é um programa só: ele não tem `test`, e a
  frase não cita um número.
- `many` é verdadeiro quando o problema aceita mais de uma saída (`LCB_RULES`). O rótulo muda de "Expected" para "One right output".
- `error` é a última linha do `stderr`, sem caminhos de arquivo, porque a página promete não mostrar caminhos. Hoje a promessa já falha:
  `grade_reason` pode ter o caminho do arquivo temporário, e `/api/question` o envia. O `reader.py` passa a tirar os caminhos antes de
  enviar, e o registro não muda **[proposta]**. `input`, `expected` e `got` mantêm um caminho, porque ele é dado da questão.
- Quando `choice` ou `value` não encontra uma resposta no texto, o tipo é `missing`.
- `no_tests` e `no_fn_name` são falhas do teste, e não do modelo. A nota continua a de hoje, sem `reason`.

### O registro da questão

O registro ganha um campo, `grade_detail`, com o mesmo objeto de `verdict` sem `correct`: `{"done", "of", "reason"}`. O `bench2.py` o
grava sempre, também sem `--live-text` **[proposta]**. Assim uma campanha sem texto ao vivo mostra o motivo quando o registro chega, e a lista de
questões mostra o motivo em um replay. `grade_detail` é `null` só em um pedido que falhou ou em uma resposta sem texto no limite de
tokens. Uma resposta sem texto que terminou sozinha é corrigida e tem o motivo `missing`. `grade_reason` não muda.

### O `bench2.py`

- **A correção começa logo depois da resposta.** Hoje o `bench2.py` lê o estado do sistema (`get_system_state`) antes de corrigir. As duas
  tarefas passam a correr ao mesmo tempo, e o registro espera as duas **[proposta]**. Pela minha estimativa, o resultado aparece de 2 a 4 s
  depois da resposta, em vez de cerca de 6 s. Isso não foi medido no rig. `wall_start`, `wall_end` e `elapsed_s` são só do pedido ao
  modelo, e não mudam.
- **As assinaturas não quebram.** `grade()` e `grade_livecodebench()` ganham no máximo um argumento opcional no fim e continuam a devolver
  três valores. `_run_lcb_functional_test` e `_run_lcb_stdin_test` continuam a devolver dois valores, e a segunda só recebe `rule` quando o
  problema tem
  uma: duas campanhas encerradas trocam essa função por outra sem esse argumento.
- **A saída do programa** vem do resultado que `_run_lcb_program` guarda do último teste, limpo antes de cada um **[proposta]**. O valor é
  guardado por thread: `lcb_regrade.py` e scripts de campanhas chamam o avaliador em várias threads. Com uma função trocada, o motivo pode vir
  sem `got` e sem `error`, e a página mostra só o que recebeu.

### O serviço (`reader.py`)

O passo ganha o campo `check`, no `snapshot` e no `update`, pelo caminho que os outros campos já usam. Ele é sempre a correção de agora ou a
última, e a página não precisa procurar o resultado em outro lugar:

```
check = null | {question, of, done, state, reason, code}
state = "checking" | "right" | "wrong" | "open" | "none" | "failed"
```

O serviço usa a primeira fonte que serve:

1. **As linhas de correção** da questão mais recente do arquivo do texto ao vivo.
2. **O fim da resposta:** o texto acabou bem, e a questão não tem linha de correção nem registro. O estado é `checking`, com `of` e `done` em
   `null`. É o caso de um `bench2.py` antigo.
3. **O último registro de questão**, com `grade_detail`. Sem esse campo, `reason` é `null` e `code` tem o `grade_reason`, sem caminhos.
4. **Nada:** `null`.

- `open` é uma resposta sem nota (`correct` é `null`). `none` é uma resposta sem texto no limite de tokens. `failed` é um pedido que falhou.
- As linhas de correção valem até a correção da próxima questão, ou até existir o registro de **outra** questão mais nova. O registro da
  mesma questão não tira o motivo da tela.
- **Uma correção sem veredito some** quando a próxima questão começa ou quando o passo para, por exemplo com `rig pause --now`. Se o registro da
  mesma questão existe, ele dá o resultado.
- Em um passo encerrado, `check` vem do último registro.
- `GET /api/question` ganha o objeto `check` da questão pedida, feito de `grade_detail`, ou `null` quando o campo não existe.
- **Uma nota corrigida depois** (`results/regraded/`) só mantém o detalhe quando `correct`, o número do teste e o tipo do erro em
  `grade_reason` são iguais aos do
  registro. Senão, o motivo antigo pode ser falso: `reason` é `null` e `code` tem o motivo da nota corrigida **[proposta]**.

## O que a página mostra

Os textos da página são em inglês.

### Quando a linha aparece

A linha aparece desde a primeira questão de um teste com avaliador, e não só depois do primeiro resultado. Assim os gráficos não mudam de
lugar no meio do teste.

| Situação | A página mostra |
|---|---|
| Teste com avaliador, sem nenhum resultado | A linha, com "The first result comes when the answer to question 1 is complete." |
| Teste com avaliador, com resultados | A linha, com o último resultado até a próxima correção |
| `rig pause` durante um teste | A linha, com o último resultado |
| Pausa entre dois testes, ou resultado final | Nem o teste nem a linha: a página já mostra a pausa ou o resultado no lugar deles |
| Teste sem avaliador, sonda, laço de ferramentas, tool-eval-bench | Nem a linha, nem o mapa, nem a etapa Check |
| Replay, ou campanha que não está ao vivo | O mesmo que na linha anterior |

Um teste tem avaliador quando mandou uma linha de correção ou quando um registro **de questão** tem nota. Antes do primeiro registro, um teste com
lista de questões conta como teste com avaliador.

### A linha do resultado

A linha fica logo abaixo do texto ao vivo e tem 26 px **[usuário]**. Da esquerda para a direita:

1. **De quem é o resultado** **[usuário]:** "Current" para a questão do texto ao vivo, "Previous" para uma anterior, e "Last" sem texto ao vivo ou
   quando a pessoa pausou o texto em uma questão mais antiga do que a do resultado.
2. **O sinal e a palavra:** "Right" em verde com ✓, "Wrong" em vermelho com ✕ **[usuário]**, "Checking", "No answer", "Failed" ou "Not graded". O verde é o
   `--ok` da página. O resto da página continua com o azul para acertos.
3. **O nome da questão**, sublinhado. Um clique abre a questão na lista **[usuário]**.
4. **O motivo em uma frase.** Em um acerto: "It passed all 43 tests." Durante a correção: uma barra fina e "Test 12 of 44".
5. **A seta dos detalhes**, só quando ela tem algo para mostrar. O nome dela para leitores de tela é "Show the details" ou "Hide the details". O navegador guarda
   a escolha, e a página começa com os detalhes fechados **[usuário]**.

O resultado e o motivo ocupam sempre uma só linha **[usuário]**. Uma frase longa demais termina com "…", e a seta mostra a frase inteira. Abaixo de 600 px, um
acerto ou um erro tem só o sinal e o número da questão.

**Os detalhes** abrem abaixo da linha: Input, Expected e The program gave, ou Error. Cada um tem no máximo oito linhas. Eles empurram para baixo o que vem depois.

### As respostas até agora

Abaixo da linha, "Answers so far" **[usuário]** tem a contagem à direita ("77 right, 18 wrong, 2 with no answer") e o mapa: uma fila com uma marca por
questão, de ponta a ponta, alinhada com o desenho dos tokens **[usuário]**. Abaixo de 900 px, a fila tem 50 marcas. Com o mapa na página, o título do teste não
repete a contagem.

| Marca | Questão |
|---|---|
| cinza | certa, ou sem nota |
| vermelha | errada |
| só o contorno | sem resposta, ou com um pedido que falhou |
| preta que pisca | a de agora |
| muito clara | ainda não começou |

O ponteiro sobre uma marca mostra o nome e o estado da questão. Um clique abre a questão na lista; perto de uma marca, vale a mais próxima. Um teste com mais
de 200 questões tem só a contagem, porque as marcas ficam pequenas demais **[proposta]**.

### O resto da página

- **O desenho dos tokens** fica entre as etapas e o texto **[usuário]**. O tamanho de um quadrado e de um ponto aparece com o ponteiro sobre o desenho, então
  uma tela de toque não o mostra.
- **As fases** ficam entre os gráficos e o resultado parcial, em todas as telas. A faixa do topo tem a fase de agora.
- **A etapa Check** vem depois de Read, Thinking e Answer, com "12 of 44". Ela fica clara antes da correção.
- **O título** diz "Checking the answer to question 97" e depois "Question 97 is wrong", até a próxima questão começar.
- **A questão aberta na lista** mostra o mesmo resultado, a mesma frase e os mesmos detalhes, com até doze linhas.
- **A ajuda da página** ganha a etapa Check: "A program runs the answer with the tests of the question. It is right only when it passes all of
  them."

### O movimento

- O serviço olha os arquivos a cada segundo. Os testes que chegam em um olhar entram um após o outro durante cerca de um segundo.
- O resultado aparece só depois do último teste e das últimas palavras da resposta. Até lá, o placar, o mapa e a lista também esperam, para
  a página não contar o resultado antes de mostrá-lo.
- O veredito ao vivo pode chegar antes do registro. A linha o mostra logo, e o placar, o mapa e a lista esperam o registro.
- Uma página que abre depois do resultado mostra o resultado, sem repetir a correção.
- Sem movimento quando o sistema do leitor pede menos movimento, e no próprio Mac Studio, como no resto da página.
- **A linha tem sempre a mesma altura** com os detalhes fechados, então os gráficos abaixo não se movem.

### Quando faltam dados

| O que existe | A página mostra |
|---|---|
| Tudo | A correção ao vivo e o motivo completo |
| Texto ao vivo sem linhas de correção (um `bench2.py` antigo) | "Checking" depois do fim da resposta, sem número, e o resultado com o registro |
| `grade_detail` sem texto ao vivo | O resultado completo quando o registro chega, sem a etapa Check ao vivo |
| Só o código de hoje em `grade_reason` | "Test 33 gave another output." e "This test did not save the input and the output." |
| Só a nota | "Wrong" e "This test did not save the reason." |
| Resposta sem nota em um teste com avaliador | "Not graded" |

Nos registros antigos, o número do teste vem do código, que conta também os testes pulados. Nos 13 problemas com testes pulados, ele
pode ser maior que a posição entre os que rodaram. Os registros antigos não mudam **[proposta]**.

## Limites conhecidos

- A página fica até 2 s atrás do que acontece, como o texto ao vivo.
- O custo da escrita não foi medido no rig. A correção acontece quando o modelo não recebe pedidos, e escreve no máximo quatro linhas por
  segundo, então o tempo das respostas não deve mudar. A regra de não usar `--live-text` em uma campanha que mede velocidade continua.
- Cada braço de uma comparação deve usar a mesma versão do `bench2.py`: a pausa entre duas questões fica menor com a correção em paralelo.
- O protótipo só tem questões do LiveCodeBench. As frases de `choice`, `value`, `missing` e `cut` não foram vistas na tela.
- O mapa só foi visto com 100 questões. Com 200, cada marca tem cerca de 3 px em uma tela de 1.280 px.

## Arquivos que mudam

| Arquivo | Mudança |
|---|---|
| `tools/bench/probe/live_text.py` | os três tipos novos, com a mesma tolerância a falhas |
| `tools/local-llm-bench-m4-32gb/scripts/bench2.py` | publica a correção, grava `grade_detail`, lê o estado do sistema em paralelo |
| `tools/scripts/rig-live/reader.py` | `step.check`, o objeto em `/api/question` e a retirada de caminhos |
| `tools/scripts/rig-live/check.js` (novo) | a linha, os detalhes, o mapa e a etapa Check |
| `tools/scripts/rig-live/index.html`, `server.py`, `install.sh` | a marcação e o estilo; o arquivo novo nas listas `SCRIPTS` e `SOURCES` |
| `tools/scripts/rig-live/README.md`, `tools/bench/README.md`, `CLAUDE.md` | o que a página mostra, o formato dos dados e o que `--live-text` grava |

A cópia antiga em `remote-setup/scripts/bench2.py` não muda.

## Pronto quando

1. O avaliador antigo e o novo, na mesma máquina e com as mesmas respostas, dão o mesmo `correct` e o mesmo `grade_reason`, com e sem `LIVE_TEXT`. A
   prova usa as 100 respostas de `flashnext-lcb-hard-r1.jsonl`, no MacBook, e passa pelo código que publica a correção. A comparação troca
   por um texto fixo o nome do arquivo temporário, que é aleatório e aparece em `grade_reason`. As notas gravadas não servem de base: 8 das 100 já diferem das
   corrigidas. Uma diferença só de tempo limite se explica com uma repetição do mesmo problema.
2. Os testes que importam o `bench2` passam, inclusive os das campanhas encerradas.
3. Há testes para: cada tipo de motivo; o corte em 300 caracteres; a retirada de caminhos; um arquivo que não aceita a escrita; uma função trocada
   sem `rule`; o avaliador em várias threads; a correção que some depois de uma pausa; a nota corrigida que confirma e a que muda o
   resultado; e cada linha da tabela "Quando faltam dados".
4. A página foi vista a 390, 1.000 e 1.280 px, clara e escura, com os detalhes abertos e fechados, sem rolagem horizontal, e com a linha
   de 26 px nas três cenas do protótipo.
5. Um teste curto no rig mostra a correção do início ao fim, sem usar o rig durante a medição de outra campanha.

Um merge não muda o rig. O pull request diz para rodar o `install.sh` da página ao vivo. As campanhas em andamento continuam com a versão das
ferramentas do worktree delas.
