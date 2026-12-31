# Padrão das páginas públicas: moldura comum, capa, índice e miniatura social — desenho

Data: 2026-12-29. Estado: revisado por um construtor, para aprovação do usuário. Branch: `feat/report-page-standard`.

Protótipo: [2026-12-29-report-page-standard-mockup.html](2026-12-29-report-page-standard-mockup.html). Ele abre no navegador com as escolhas
aprovadas. Quando este texto e o protótipo divergem na aparência, o protótipo vence. O código dele é descartável.

Cada decisão tem uma marca: **[usuário]** é uma escolha do usuário; **[proposta]** é uma escolha do autor deste desenho, que a
aprovação do documento confirma.

## Por quê

O site publica 44 páginas de relatório em `reports/`, mais o index e o tracker. As páginas recentes têm quase a mesma aparência,
mas cada arquivo tem a sua cópia do CSS. Das 11 páginas criadas desde 2026-12-15:

| Item | Páginas que têm |
|---|---|
| Link para o index | 5 |
| Índice da página | 2 |
| Título e resumo sociais | 10 |
| Imagem social | 0 |
| Imagem de topo | 0 |

Nove das 11 são editadas à mão. Só `official-drivers.html` e `benchmark-atlas.html` têm gerador, e as duas usam o CSS de
`tools/reports/drivers.py`.

O usuário quer que toda página pública nova saia do mesmo código, com a mesma aparência, e que um link dela tenha uma boa miniatura.

## Objetivos

1. Uma moldura comum, escrita por uma ferramenta: metadados, CSS, barra do site, capa, título, índice e script.
2. Uma capa abstrata por página, gerada por código, no estilo "Células".
3. Uma imagem social de 1200 × 630 por página.
4. Link para o index em todas as páginas de `reports/`.
5. O index gerado dos mesmos dados, com a miniatura de cada capa.
6. Uma checagem no CI que falha quando uma página está fora do padrão ou desatualizada.
7. As 11 páginas recentes, o index e o tracker no padrão.
8. As regras em `AGENTS.md`, `reports/README.md` e `tools/README.md`.

## Não objetivos

- Não mudar números, conclusões ou gráficos dos relatórios.
- Não dar a aparência nova às páginas antigas. Elas recebem só a barra do site e os metadados sociais.
- Não adotar um gerador de site nem um framework.
- Não criar imagens com um modelo de IA.
- Não mudar as páginas do rig (`rig-live`, `rig-panel`, `rig-router`) nem as demos.

## O que tornaria o resultado ruim

- Uma capa que parece um gráfico com dados medidos.
- Um índice com rolagem horizontal, em qualquer largura.
- Uma barra fixa que se confunde com o texto da página.
- Uma página no padrão que depende de outro site para mostrar a sua aparência.
- Um relatório novo que exige copiar o CSS de outro.

## A moldura

### Fonte única

**[proposta]** O arquivo `reports/<página>.html` continua a ser a fonte do conteúdo. A ferramenta escreve blocos entre comentários
marcadores, como `tools/reports/stack.py` já faz. O autor edita só o que está fora dos blocos. Assim, a mesma ferramenta serve para uma
página editada à mão, uma página com gerador e uma página antiga.

| Peça | Local |
|---|---|
| Ferramenta | `tools/reports/page.py`, com `--check` |
| Dados de cada página | `tools/reports/pages.yaml` |
| CSS comum | `tools/reports/page.css`, escrito dentro de cada página |
| Desenho das capas | `tools/reports/covers.py`, em Python sem dependências |
| Capas do index | `reports/assets/covers/<página>.svg` |
| Imagens sociais | `reports/assets/cards/<página>.png` |
| Fonte | `reports/assets/fonts/`, com a licença |

`page.py` tem uma função que `drivers.py`, `atlas.py` e `tools/campaigns/build.py` chamam, como `atlas.py` já chama `stack.render`.
`page.py` e `stack.py` podem rodar em qualquer ordem, e rodar de novo não muda o arquivo.

### Dados de uma página

| Campo | Conteúdo |
|---|---|
| `frame` | `full` (padrão novo) ou `bar` (página antiga: só a barra e os metadados) |
| `category` | Uma das cinco categorias |
| `composition` | De 1 a 5. A ferramenta propõe a próxima da categoria para uma página nova |
| `headline` | O título completo, na placa |
| `title` | O título curto, para o index e a imagem social: até 70 caracteres |
| `summary` | O resumo, para o index e os links: até 200 caracteres |
| `date` | A data da última mudança de conteúdo. O valor inicial é a data do cartão atual do index, não a data do protótipo |
| `seed` | Opcional. O valor padrão é o nome da página. As 24 páginas do protótipo recebem a semente dele, para manter as capas aprovadas |

Os textos do site ficam em inglês. `title` e `summary` seguem as regras de nomes de modelos de `AGENTS.md`.

Uma página `bar` tem todos os campos, menos `headline`. Ela precisa de categoria e composição, porque a capa dela aparece no index e na
imagem social.

### Barra do site **[usuário: link para o index]**

No topo, sem ficar fixa: o logo Studio Prompt e o nome "Mac Studio Local LLM", que abrem o index; o link "All reports"; e o botão de tema.
No celular, o link "All reports" sai, porque o logo já leva ao index.

O botão alterna claro e escuro, começa no tema do sistema e guarda a escolha na chave `theme`, que o index já usa. **[proposta]**
Nas páginas `bar`, a barra não tem o botão, porque cada uma trata o tema do seu jeito.

### Metadados

Em uma página `full`, a ferramenta escreve todos os metadados, e o autor não escreve nenhum. Em uma página `bar`, ela escreve só os que
faltam e não muda os que existem. Assim, uma página antiga não fica com metadados repetidos, e o texto dela continua igual.

### Topo: placa sobre a arte **[usuário]**

A capa ocupa a largura toda. O título fica em uma placa da cor do fundo, alinhada ao texto e sobreposta à parte de baixo da capa. A placa
chega sempre à borda inferior da capa, também com um título de uma linha. Abaixo do título: a data e a categoria.

> Mudança de 30/12/2026 **[usuário]**: o texto usa Source Serif 4 com 18 px, o resto usa Schibsted Grotesk, e o primeiro parágrafo é igual
> aos outros. O uso atual está em [reports/README.md](../../../reports/README.md#fonts).

O título e os `h2` usam Schibsted Grotesk **[usuário]**. O texto e as tabelas continuam na fonte do sistema. **[proposta]** O arquivo da
fonte fica no site, e a página não faz pedido a outro domínio. Sem o arquivo, a página usa a fonte do sistema.

### Índice

**[usuário]** A forma depende da largura da tela:

- **A partir de 1040 px:** lista lateral, fixa durante a rolagem, com a seção atual em destaque.
- **Abaixo de 1040 px:** barra com a seção atual e a posição, por exemplo "Decode" e "3 of 10". Um toque abre a lista vertical
  completa. A lista fecha depois da escolha, com Escape ou com um toque fora dela.

**[usuário]** Quando a barra fica fixa no topo, ela muda: ocupa a largura toda, na cor principal da categoria, com texto branco e sombra.
Antes disso, no fluxo da página, ela tem o fundo da página. A cor é a mesma nos dois temas. Uma linha branca mostra o avanço entre as seções.

A lista vem das seções da página. Cada seção tem um `id` e um nome curto no atributo `data-toc`, até 26 caracteres, porque os títulos das
seções são frases. Só as seções do primeiro nível entram: as
categorias internas do `benchmark-atlas` ficam fora. A seção "Full stack" entra sem ação do autor. Uma página com menos de três seções não tem índice.

O índice funciona sem script como lista de links comum. O foco do teclado fica visível, e o movimento respeita `prefers-reduced-motion`.

## As capas

### Estilo **[usuário: Células]**

Uma grade de 128 colunas, uma por GB de memória da máquina, e 34 linhas. A altura de cada célula vem de uma função do assunto. As células
vazias viram um traço fino.

### Categoria e variação **[usuário]**

A categoria fixa a cor e o tipo de desenho. A página define a composição, a segunda cor e os detalhes, a partir do seu nome.

| Categoria | Cor principal | Composições |
|---|---|---|
| `speed`, engines and speed | `#1f5fbf` | corredores, setas, faixas que aceleram, leque, anéis em movimento |
| `compare`, model comparison | `#c2451f` | dois conjuntos, faixas opostas, duas ondas, duas tramas, metades que não se encontram |
| `memory`, weights and memory | `#12694f` | relevo, blocos empilhados, molduras, camadas, páginas de memória |
| `agents`, agents and harnesses | `#6a3391` | um caminho, agente e subagentes, ciclos, quatro sessões, passos |
| `reference`, reference | `#a8650a` | catálogo, discos, estantes, mosaico, mostrador |

O texto branco sobre as cinco cores tem contraste de pelo menos 4,6 para 1.

- As cinco composições de cada categoria, as cores claras, as cores escuras e as segundas cores são as do protótipo.
- Páginas seguidas da mesma categoria têm composições diferentes. Depois da quinta, a composição se repete com outra semente.
- O desenho em Python usa o mesmo algoritmo do protótipo, para que as 24 capas saiam iguais às aprovadas.
- A mesma entrada produz sempre o mesmo arquivo. Uma capa publicada só muda quando os dados da página mudam.
- Uma composição nova não pode parecer um gráfico de barras, de linhas ou de pontos com eixos.
- **[proposta]** A capa tem versão clara e escura e acompanha o botão de tema da página. No index, a miniatura pode seguir só o tema do sistema
  quando o navegador não permite mais.
- A capa é decorativa: um leitor de tela a ignora.
- O protótipo gera 111 KB por capa, e o site a envia em cerca de 16 KB comprimidos. O alvo do arquivo final é 40 KB sem compressão. O
  construtor escolhe como chegar lá, por exemplo com linhas tracejadas para as células vazias.

### Categoria de cada página **[proposta]**

| Categoria | Páginas |
|---|---|
| `speed` (15) | `splash192-drivers-2026-12`, `qwen38-flashnext-splash-versions`, `qwen38-flashnext-parallel-sessions`, `qwen38-flashnext-concurrency`, `qwen38-flashnext-splash161`, `qwen38-flashnext-splash160`, `qwen38-flashnext-uncensored-speed`, `qwen38-flashnext-perf-lines`, `qwen38-flashnext-effort-tail`, `qwen38-flashnext-driver`, `qwen38-flashnext-overview`, `qwen38-27b-stacks`, `stack-updates-2026-12`, `overview`, `perf-lines` |
| `compare` (9) | `nemochonk-vs-drivers-2026-12`, `nemochonk-omlx-2026-12`, `qwen38-flashnext-base-vs-swift`, `qwen38-flashnext-swift15`, `qwen4-less-thinking-2026-12`, `qwen4-specialist-2026-12`, `flashnext-vs-qwen4-inkling`, `quality-benchmarks-charts`, `terminal-bench-scoreboard` |
| `memory` (5) | `flashnext-ngram-q8-results`, `flashnext-ngram-table-q8`, `qwen38-flashnext-gguf-weights`, `flashnext-uncensored-lora-2026-12`, `qwen4-kvark-uncensored-2026-12` |
| `agents` (7) | `qwen38-flashnext-harness-delivery`, `agent-build-off`, `layout-skill-bench`, `harness-matrix-svgbench`, `gpt-5.6-sol-svgbench`, `artifacts`, `opencode-metrics` |
| `reference` (8, mais o tracker) | `benchmark-atlas`, `official-drivers`, `qwen38-flashnext-rig-card`, `qwen4-rig-card`, `qwen38-flashnext-m4max-guide`, `qwen4-35b-community-findings`, `benchmarks`, `benchmark-charts` |

As 24 páginas do protótipo mantêm a composição dele. As outras 20 recebem a próxima da categoria, da mais antiga para a mais nova.

## Imagem social **[proposta]**

A capa clara, com a placa no canto inferior esquerdo, o logo e o título curto. É a opção "Placa sobre a arte" do protótipo. A opção "Título ao
lado da arte" fica fora.

- O tamanho é 1200 × 630. O título cabe em até três linhas.
- Cada página tem `description`, `og:title`, `og:description`, `og:type`, `og:url`, `og:image` com largura e altura, e `twitter:card` com
  `summary_large_image`. O endereço da imagem é absoluto.
- `page.py --cards` cria as imagens com o Chrome deste Mac. Elas entram no git.
- O CI não tem o Chrome. A ferramenta guarda um resumo criptográfico das entradas de cada imagem, e `--check` falha quando ele não corresponde
  aos dados atuais.
- As cinco páginas que já têm uma imagem própria mantêm a sua, com um campo `card` em `pages.yaml`.

## Index **[proposta]**

`page.py` escreve `reports/index.html` a partir de `pages.yaml`. A regra atual de escrever um cartão à mão sai de `AGENTS.md`.

- **[usuário, 2026-12-29]** Até três colunas de capas com 165 px de altura, da página mais nova para a mais antiga. O título, o resumo e a
  data ficam em uma placa de vidro fosco sobre a parte de baixo da capa. A primeira versão era uma lista com miniatura pequena.
- Um filtro por texto, como hoje, e um filtro por categoria. **[usuário, 2026-12-29]** O botão de cada categoria tem um selo: um sinal
  de 8 por 6 traços sobre o fundo da categoria. O botão selecionado fica preto no tema claro e branco no escuro.
- O tracker e a página dos drivers oficiais ficam no início, porque são as páginas que o leitor consulta mais de uma vez.
- As nove demos ficam no fim, com uma captura de tela no lugar da capa e o texto abaixo dela. Os dados delas ficam em `pages.yaml`.
- Os textos longos das seções atuais saem do index. **[usuário, 2026-12-29]** A explicação sobre Flash-Next base e Swift 1.5 sai também.
- As âncoras antigas (`#flashnext`, `#dense`) deixam de existir. Nenhum link do repositório as usa; dois testes as
  usam (ver "Testes de campanhas fechadas").
- **[usuário, 2026-12-29]** O index abre com uma faixa de lado a lado: um desenho único com uma zona para cada categoria, em cortes
  diagonais. O título e a introdução ficam em uma placa do mesmo vidro fosco. Em uma janela estreita, a faixa usa um segundo desenho, mais curto.
- O index tem a barra do site e a imagem social, e não tem índice.
- As páginas históricas mantêm a etiqueta "historical".

## Migração

| Grupo | Páginas | Trabalho |
|---|---|---|
| Moldura completa | `benchmark-atlas`, `splash192-drivers-2026-12`, `flashnext-ngram-q8-results`, `official-drivers`, `nemochonk-vs-drivers-2026-12`, `nemochonk-omlx-2026-12`, `flashnext-uncensored-lora-2026-12`, `qwen4-kvark-uncensored-2026-12`, `qwen4-rig-card`, `qwen4-less-thinking-2026-12`, `qwen4-specialist-2026-12` | `frame: full`; o CSS repetido sai, e cada seção recebe o nome curto |
| Tracker | `campaigns` | Barra, capa e placa. As abas da página ficam no lugar do índice |
| Index | `index` | Gerado |
| Antigas | As outras 33 páginas de relatório | `frame: bar` |

- `opencode-metrics.template.html` recebe a barra, para a página gerada dela ter a barra também. Ele não entra no index.
- Um gerador antigo de uma campanha fechada não muda. Depois que ele reescreve a página, quem o rodou roda `page.py`, como já faz com `stack.py`.
- O CSS próprio de uma página é permitido depois do bloco comum, só para o que o CSS comum não tem.
- Um componente que duas páginas usam (painel, tabela de números, etiqueta de leitura, legenda, dica) vai para `page.css`.
- O endereço de nenhuma página muda.
- Cada item do index é um único elemento `<a>` com o `href` da página, como hoje.
- Um teste compara o texto visível de cada relatório antes e depois. Só a moldura pode mudar.
- O construtor escreve os `title` e `summary` a partir dos cartões atuais. O usuário revisa a lista no pull request.

### Testes de campanhas fechadas **[proposta]**

Nove testes em `bench/` descrevem o index ou comparam uma página com o seu gerador. As campanhas deles estão fechadas. A regra do
repositório congela essas campanhas, mas o PR do "Full stack", de 2026-12-23, já ajustou três desses testes pelo mesmo motivo. Este
trabalho segue o precedente: muda só a linha do teste que descreve a moldura, e não muda gerador, dado ou resultado.

| Teste | Tratamento |
|---|---|
| `harness-delivery-2026-11`, `swift-uncensored-2026-11`, `splash178-parallel-2026-12`: página igual ao gerador | Ignorar também os blocos de `page.py` |
| `harness-delivery-2026-11`, `swift-uncensored-2026-11`: cartão dentro de uma seção | Verificar só que o index tem o link |
| `splash161-2026-11`: nome do arquivo no cartão | Verificar só que o index tem o link |
| `qwen38-27b-next-steps-2026-10`: "agent turn" | Não muda: o resumo novo mantém o termo |
| `swift15-flashnext-2026-10`: "recommended sampling" | Não muda: o resumo novo mantém a ressalva |
| `qwen38-flashnext-daily-driver-2026-09`: "refuses 256K" | Não muda: o resumo novo mantém a ressalva |

Os três últimos protegem fatos. Um resumo mais curto não pode remover a ressalva que evita uma conclusão errada.

## Checagens

`page.py --check` falha quando:

- uma página de `reports/` não está em `pages.yaml`, ou o contrário;
- um bloco, uma capa, uma imagem social ou o index está desatualizado;
- falta um campo, ou um texto passa do limite;
- uma seção de uma página `full` não tem `id` ou nome curto;
- uma página `full` pede um arquivo a outro domínio para a sua aparência. O tracker mantém os ícones que já usa.

A checagem entra em `.github/workflows/tests.yml` e em `task check`. Os testes ficam em `tools/reports/tests/`. Eles cobrem a repetição sem
mudança, a ordem com `stack.py`, os limites dos textos, a mesma capa para a mesma entrada e o contraste das cinco cores.

O workflow de publicação passa a observar os arquivos da ferramenta que o tracker usa. Os testes de `tools/campaigns/tests/` que descrevem o
index atual mudam com ele.

Antes do pull request, o construtor abre as 11 páginas, o index e o tracker em 390, 820 e 1380 px, nos dois temas. Ele verifica o clique no
índice, a barra fixa e a largura da página. A verificação em um celular real fica com o usuário.

## Documentos

- `AGENTS.md`: a regra de "A dashboard" passa a dizer como criar uma página com `page.py`; o cartão à mão sai.
- `reports/README.md`: como criar uma página, os campos, as categorias e os comandos.
- `tools/README.md`: a ferramenta nova e a checagem. `task check` passa a ter sete checagens.

## Entrega **[proposta]**

Dois pull requests, nesta ordem:

1. A ferramenta, as capas, as imagens sociais, o index e a barra em todas as páginas, com `splash192-drivers-2026-12` como primeira página
   completa.
2. As outras dez páginas e o tracker.

As categorias, os títulos e os resumos das 44 páginas entram no primeiro, para a revisão do usuário.

## O que fica com o construtor

- A divisão interna dos módulos e os nomes dos marcadores.
- O formato do desenho em SVG, dentro do limite de tamanho.
- Os valores exatos de espaço e sombra, a partir do protótipo.
