# O cursor do agente na página ao vivo: desenho

Data: 2027-01-01. Estado: aprovado pelo usuário em 2027-01-01.

Protótipo: [2027-01-01-rig-live-agent-cursor-mockup.html](2027-01-01-rig-live-agent-cursor-mockup.html). Ele abre no navegador, com dados
inventados. Na aparência e no movimento, o protótipo vence este texto. No comportamento, este texto vence. O código do protótipo é
descartável, e a barra preta no topo não faz parte da página.

Cada decisão tem uma marca: **[usuário]** é uma escolha do usuário. **[proposta]** é uma escolha do autor, que a aprovação confirma.

## Por quê

O agente que roda uma campanha já escreve notas na [página ao vivo](../../../tools/scripts/rig-live/README.md) com `rig note`. A nota abre
embaixo da tela. Quando ela fala de uma questão ou de um momento de um gráfico, a pessoa precisa procurar o lugar.

O usuário quer que o agente chame a atenção de quem assiste: um cursor vai até o lugar, marca, e o comentário chega ao lado.

## Objetivos

1. O agente aponta para um lugar da página com a mesma linha de comando da nota.
2. A pessoa vê um cursor sair da pílula, ir até o lugar e marcá-lo. O texto abre em um balão ao lado **[usuário]**.
3. O cursor fica no lugar certo quando a página rola, muda de tamanho ou se redesenha.
4. Quando o lugar não está na página, a nota aparece como hoje. Nenhuma nota se perde.

## Não objetivos

- **Resposta de quem assiste.** O servidor continua só de leitura **[proposta]**.
- **Vários alvos em uma nota.** Cada nota tem um alvo **[usuário]**.
- **Cursor em uma gravação.** A nota guarda o alvo, então isso pode vir depois sem mudar os dados **[proposta]**.
- **Apontar para uma palavra do texto ao vivo ou para uma linha das tabelas de medições.** O texto se move, e as linhas não têm
  identificador **[proposta]**.

## Antiobjetivos

- **Tirar a pessoa do que ela lê.** A página nunca rola, abre uma parte ou move o foco do teclado sem um clique.
- **Parecer o ponteiro da pessoa.** O cursor tem a cor do agente, e o nome e o logo vão com ele.
- **Parar uma campanha.** Uma nota que falha continua sem efeito na fila.

## O comando

```text
rig note --at <alvo> "<texto>"
```

| Alvo | Aponta para | Exemplo |
|---|---|---|
| `question:<número>` | uma questão do teste atual | `question:12` |
| `chart:<gráfico>` | o valor de agora em `reading`, `writing` ou `memory` | `chart:writing` |
| `chart:<gráfico>@<minuto>` | o valor nesse minuto do teste, como no eixo. Aceita decimal | `chart:writing@23` |
| `phase:<id>` | uma fase da campanha, com o id do índice da campanha | `phase:speed-b` |
| `part:<id>` | o título de uma parte: `mac`, `track`, `result`, `test` ou `measured` | `part:result` |

- `engine` e `charts` não são alvos de `part`: a primeira esconde o título com o texto ao vivo, e a segunda não tem título. Para os gráficos,
  use `chart:<gráfico>` **[proposta]**.
- `rig.py` valida a forma do alvo antes do SSH, como já faz com o texto. Um alvo com forma errada sai com 64 e mostra as formas aceitas.
- No rig, ele confere o que `state.json` permite: a fase existe, e o teste atual tem início. Se não, sai com 64 e não grava a nota.
- Ele não confere se a questão existe, porque `state.json` não tem as questões. A página resolve esse caso.
- Sem `--at`, nada muda.

## Os dados

A linha de `logs/notes.jsonl` ganha o campo `at`, que não existe em uma nota sem alvo:

```json
{"t": 1798852557.8, "agent": "claude", "text": "...", "phase": "quality-a",
 "at": {"kind": "chart", "id": "writing", "t": 1798851937.0, "step": "quality-a-1", "started": 1798850557.0}}
```

- `id` é o número da questão (inteiro), o nome do gráfico, o id da fase ou o id da parte.
- `t` existe só em `chart`. É a hora em segundos, igual ao início do teste mais os minutos. Sem `@`, é a hora da nota.
- `step` existe só em `question` e `chart`. É o teste atual, ou o último que terminou, com a regra que `note()` já usa para a fase.
- `started` acompanha `step`. É o início dessa tentativa, porque um teste que roda de novo guarda o mesmo id. A nota de uma tentativa não aponta
  para a seguinte, também depois de `rig pause` **[proposta]**.
- `reader.py` repassa `at` só quando ele é válido. Um `at` inválido vira `null`, e a nota continua.
- Um leitor antigo ignora o campo. Uma nota antiga não tem o campo. As gravações já copiam a linha inteira.

## O comportamento

### A chegada

1. A pílula chama, como hoje. Depois o cursor sai do logo, e a pílula some.
2. O cursor vai até o alvo em uma curva, em 0,4 s a 1,05 s, conforme a distância. O logo e o nome vão com ele.
3. Ele toca o alvo. Uma linha à mão **[usuário]** se desenha em volta, e o balão cresce a partir do cursor.
4. O texto entra palavra por palavra, como hoje. O leitor de tela recebe o texto no mesmo `#heard`.

### A marca

- **Questão:** a linha contorna o número, o nome e, em tela menor que 760 px, o custo. Ela não contorna a linha inteira.
- **Gráfico:** um círculo de 34 px no ponto. O valor é o do ponto mais próximo daquela hora, com a função `valueAt` que já existe.
- **Fase:** a linha contorna a fase, em qualquer uma das seis vistas.
- **Parte:** a linha contorna as palavras do título.
- A linha não sai da tela.

### O balão

- Ele abre abaixo e à direita do cursor. Sem espaço, muda de lado. Ele não cobre a ponta do cursor.
- Em tela menor que 760 px, ele fica embaixo, e o cursor continua no alvo **[proposta]**.
- Ele tem o logo, "Claude, an AI agent", "Live", o texto, "History: N notes" e o botão de fechar. "Live" segue a regra de hoje, de 60 s.
- Ele fecha após 20 s, com o botão ou com Esc. O tempo para enquanto o ponteiro ou o teclado está nele.
- Ao fechar, a marca some, o cursor volta e a pílula reaparece.
- Um clique na pílula aponta de novo, se o alvo da última nota está na página. Se não, abre a nota como hoje **[proposta]**.

### O alvo fora da tela

- O cursor para na borda de cima ou de baixo, com a ponta para o lado do alvo. O balão tem o botão "Show me".
- "Show me" rola a página até o alvo. Se a pessoa rola sozinha, o cursor vai ao alvo quando ele aparece.
- **Uma questão escondida** conta como fora da tela. A lista mostra 10 questões, e o filtro ou a parte fechada escondem outras. Neste caso,
  "Show me" tira o filtro, mostra todas as questões e rola **[proposta]**.
- **Uma fase escondida** também conta como fora da tela. Ela pode estar fora da fila que rola para o lado, ou atrás de um botão como "5 earlier"
  nas vistas de grupos, cartões e lista. "Show me" rola a fila ou abre o grupo **[proposta]**.
- Por isso, um alvo tem três estados: visível, escondido ou ausente. Os dados da campanha dizem se ele é ausente, e não o DOM.

### O alvo que não está na página

A nota abre na pílula, como hoje, nestes casos:

- o teste da página não é o `step` do alvo, ou tem outro `started`;
- a questão, a fase, a parte ou o valor do gráfico não existe, ou a parte não aparece agora;
- o alvo some enquanto o cursor está nele.

### Quando mais de uma coisa acontece

| Situação | O que a página faz |
|---|---|
| Uma nota com alvo chega com o cursor em outro alvo | O cursor vai direto ao novo alvo, e o balão troca o texto |
| Uma nota sem alvo chega com o cursor em um alvo | O cursor volta, e a nota abre na pílula |
| O histórico está aberto | Nada abre, como hoje. A lista recebe a nota |
| A nota tem mais de 10 minutos, ou a página acabou de abrir | Nada aponta sozinho, como hoje |
| Movimento reduzido, ou a página aberta no próprio rig | Sem voo e sem desenho. A marca, o cursor e o balão aparecem prontos |
| Uma gravação, outra campanha ou uma campanha encerrada | Não há cursor, como hoje não há pílula |

## Como construir

- **Um arquivo novo, `guide.js`,** com o lugar do alvo, o cursor, a marca e o balão. `agent.js` continua com a pílula, o histórico e a decisão
  de qual nota abre, e chama `guide.js` **[proposta]**.
- **Guarde o nome do alvo, nunca o nó.** A página refaz as fases e os gráficos. Meça o lugar de novo em cada quadro, mas só enquanto o cursor
  está na tela.
- **Use os nós que já existem:** `rows.nodes` para as questões, `data-step` para as fases, `c.X` e `c.Y` para os gráficos.
- **As fases precisam de um mapa de id para nó.** Nas vistas de grupos, `data-step` da fase do meio é `now <id>`, e as fases em "Next" não têm
  `data-step`.
- **A marca do agente no gráfico é separada da marca do ponteiro** (`browse`). As duas podem aparecer juntas.
- **Com movimento reduzido, a página desenha uma vez por segundo.** O lugar precisa de uma medida também em cada rolagem.
- **O texto entra como texto.** `at` nunca entra em um seletor CSS nem em HTML.
- O arquivo novo precisa entrar em `SCRIPTS` de `server.py`, em `install.sh`, em `index.html` e nas listas dos testes do servidor, da instalação
  e dos visitantes.

## As regras para o agente

Entram em `docs/rig-operations.md`, com um resumo no brief da skill `campaign-start`:

- Aponte quando a nota fala de um lugar que a pessoa pode ver. A maioria das notas não precisa de alvo.
- O texto faz sentido sem o cursor: escreva "In question 12", e não "here". O histórico e as gravações mostram só o texto.
- Os limites da nota são os mesmos: inglês, 280 caracteres, sem "I", sem caminho e sem nome de pessoa.

## Testes

- `test_rig.py`: cada forma de alvo, as formas erradas, a passagem por SSH, a hora do gráfico e a nota sem `--at`.
- `test_rig_live_view.py`: um `at` válido passa, e um inválido vira `null` sem perder a nota.
- `test_rig_live_page.py` e `rig_live_page.js`: a chegada, cada caso de "O alvo que não está na página" e cada linha da tabela acima. O DOM de
  teste devolve tamanho zero, então ele precisa de medidas para estes testes.
- No navegador, antes do merge: os dois temas, computador e celular, as seis vistas das fases, e a fluidez. O protótipo foi testado em um
  navegador com 6 quadros por segundo, então a fluidez não foi verificada.

## Documentos e entrega

- Atualize `tools/scripts/rig-live/README.md`, `docs/rig-operations.md`, `.claude/skills/campaign-start/brief.md` e a ajuda de `rig.py`.
- Depois do merge, o rig precisa do novo checkout e de `tools/scripts/rig-live/install.sh`. A instalação para só a página por alguns segundos.
- Com o rig atualizado e a página antiga, a nota com alvo abre como nota normal.
