# Padrão das páginas públicas — Plano de implementação

> **Para agentes:** SUB-SKILL OBRIGATÓRIA: use superpowers:subagent-driven-development (recomendada) ou superpowers:executing-plans para executar este plano tarefa por tarefa. Os passos usam caixas (`- [ ]`) para o acompanhamento.

**Objetivo:** toda página pública de `reports/` sai da mesma moldura, com link para o index, capa, índice e miniatura social, e o CI verifica isso.

**Arquitetura:** `tools/reports/page.py` escreve blocos entre comentários em cada página, com dados de `tools/reports/pages.yaml`, como `tools/reports/stack.py` já faz. `tools/reports/covers.py` desenha as capas em SVG. Os geradores que já existem chamam `page.render` depois de `stack.render`.

**Tecnologia:** Python 3.11+ com `pyyaml` (via `uv run`), HTML, CSS e JavaScript sem dependências, pytest. O Chrome local cria os PNG.

**Spec:** [2026-12-29-report-page-standard-design.md](../specs/2026-12-29-report-page-standard-design.md). O [protótipo](../specs/2026-12-29-report-page-standard-mockup.html) vence nas dúvidas de aparência. Ele contém o desenho das capas (`const Art=`), o CSS (`.p-*`) e o script do índice (`function spy`).

## Restrições globais

- Código, comentários, commits e texto das páginas em inglês. Cada commit termina com `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- O repositório é público: nenhuma chave, senha, e-mail ou nome da tailnet.
- Não mudar número, conclusão, gráfico ou endereço de um relatório. Não mudar gerador, dado ou resultado de uma campanha fechada.
- Limites: `title` até 70 caracteres, `summary` até 200, `data-toc` até 26.
- Capa em SVG: até 40 KB sem compressão. Imagem social: 1200 × 630. Largura de troca do índice: 1040 px.
- Cores das categorias: `speed` `#1f5fbf`, `compare` `#c2451f`, `memory` `#12694f`, `agents` `#6a3391`, `reference` `#a8650a`.
- Uma página `full` não pede nenhum arquivo a outro domínio para a sua aparência. O tracker mantém os ícones e a fonte que já usa.
- Não fazer commit de `reports/campaigns.json` nem de `reports/campaigns.html`.
- Push e pull request só com a aprovação do usuário.
- Prefixo `rtk` nos comandos de `RTK.md`. Apagar com `trash`.
- Teste de um arquivo: `uv run --no-project --python 3.12 --with pytest --with pyyaml pytest -q <arquivo>`.

## Foco da revisão

Entradas que o spec implica e que podem falhar para uma pessoa. O teste de cada uma está na tarefa indicada.

1. Uma página sem as tags `<head>` e `<body>` (existem oito, além do index): a barra aparece antes do conteúdo e nada se perde (Tarefa 3).
2. Rodar `stack.py` depois de `page.py`, ou o contrário: o resultado é o mesmo arquivo (Tarefa 3).
3. Um `title` ou `summary` com aspas, `&` ou `<`: os metadados e o index mostram o texto certo (Tarefas 3 e 6).
4. O navegador sem script, ou com `localStorage` bloqueado: o índice aparece como lista de links, e a página abre (Tarefa 4).
5. Um link externo para uma seção, por exemplo `#model-stack`, em tela estreita: a barra fixa não cobre o título da seção (Tarefa 4).

## Arquivos

| Arquivo | Responsabilidade |
|---|---|
| `tools/reports/covers.py` | Desenha uma capa a partir de categoria, composição e semente |
| `tools/reports/pages.yaml` | Dados de cada página e das demos |
| `tools/reports/page.py` | Valida os dados, escreve a moldura, o index e as imagens; `--check` |
| `tools/reports/page.css` | CSS da moldura completa e dos componentes comuns |
| `tools/reports/page-bar.css` | CSS da barra, usado nos dois tipos de moldura |
| `tools/reports/page-index.css` | CSS só do index |
| `tools/reports/page.js` | Tema e índice das páginas `full` |
| `reports/assets/fonts/` | `schibsted-grotesk.woff2` e `OFL.txt` |
| `reports/assets/covers/`, `reports/assets/cards/` | Capas do index e imagens sociais, geradas |
| `tools/reports/tests/test_covers.py`, `test_page.py`, `fixtures/covers.json` | Testes |

---

# Pull request 1: ferramenta, index, barra e a primeira página completa

### Tarefa 1: capas

**Arquivos:** criar `tools/reports/covers.py`, `tools/reports/tests/test_covers.py`, `tools/reports/tests/fixtures/covers.json`.

**Interfaces — produz:**
- `INK: dict[str, tuple[tuple[str, str, tuple[str, str, str]], ...]]`: por categoria, tema claro e tema escuro; em cada um, fundo, cor principal e três segundas cores.
- `rng(text: str) -> Callable[[], float]`
- `cells(category: str, composition: int, seed: str) -> list[list[tuple[int, bool]]]`: 34 linhas de 128 células; cada célula é a altura de 0 a 88 (centésimos da linha) e se usa a segunda cor.
- `svg(category: str, composition: int, seed: str, mode: str) -> str`: `mode` é `"inline"` (cores com `light-dark()`), `"file"` (cores com `prefers-color-scheme`) ou `"light"`.

- [ ] **Passo 1: criar o fixture a partir do protótipo.** Um script `node` no scratchpad extrai `const Art=` do protótipo e expõe `rng`, `F` e a lista `P`. Para cada uma das 25 capas, grave: categoria, composição (de 1 a 5), semente, os 12 valores de `k`, o índice da segunda cor e 64 células (`i = 2n+1`, `j = (7n) % 34`, para `n` de 0 a 63) como `[i, j, altura, segunda cor]`. A altura é `floor(max(1.6, min(1, a)*ch*.88) / ch * 100 + 0.5)`.

- [ ] **Passo 2: escrever os testes.**

```python
GOLD = json.loads((HERE / "fixtures/covers.json").read_text())

@pytest.mark.parametrize("c", GOLD, ids=lambda c: c["seed"])
def test_cover_is_the_approved_one(c):
    r = covers.rng(c["category"] + c["seed"])
    assert [r() for _ in range(12)] == pytest.approx(c["k"], abs=1e-12)
    grid = covers.cells(c["category"], c["composition"], c["seed"])
    assert [list(grid[j][i]) for i, j, *_ in c["cells"]] == [[h, two] for *_, h, two in c["cells"]]
    accent = covers.INK[c["category"]][0][2][c["accent"]]
    assert accent in covers.svg(c["category"], c["composition"], c["seed"], "light")

@pytest.mark.parametrize("c", GOLD, ids=lambda c: c["seed"])
def test_cover_is_small_and_stable(c):
    args = (c["category"], c["composition"], c["seed"])
    for mode in ("inline", "file", "light"):
        assert covers.svg(*args, mode) == covers.svg(*args, mode)
        assert len(covers.svg(*args, mode).encode()) <= 40_000

def test_two_covers_on_one_page_do_not_share_ids():  # the index and a card can hold more than one
    a, b = (covers.svg("speed", 1, s, "inline") for s in ("a", "b"))
    assert not set(re.findall(r'id="([^"]+)"', a)) & set(re.findall(r'id="([^"]+)"', b))

def test_white_text_is_readable_on_the_five_colours():
    assert all(contrast("#ffffff", light[1]) >= 4.6 for light, _dark in covers.INK.values())
```

- [ ] **Passo 3: rodar e ver a falha** (`No such file` para `covers.py`).

- [ ] **Passo 4: implementar.** Porte as 25 funções de `F`, `INK` e `rng` do protótipo. Pontos que o Python muda:
  - `rng`: mantenha o estado em 32 bits sem sinal; `Math.imul` é o produto `& 0xFFFFFFFF`, e a divisão final é por `4294967296`.
  - A segunda cor é `INK[...][2][(composition - 1 + floor(k[10] * 3)) % 3]`.
  - Para caber em 40 KB: as células vazias (altura 9) são um único `<pattern>`. Só as células mais altas entram em dois `<path>` de traços verticais, um por cor, com movimentos relativos inteiros (`m1-7v52`), em um grupo com `scale(9.375 .18529)` e `stroke-width` 0,62. Um traço alto cobre o traço do padrão, porque os dois têm o mesmo centro.
  - O `id` do padrão leva o hash da semente.

- [ ] **Passo 5: rodar os testes** (passam) **e comparar a imagem.** Gere as 25 capas e a visão `?view=covers` do protótipo com o Chrome sem janela, nos dois temas. Olhe as duas lado a lado: o desenho e as cores são iguais.

- [ ] **Passo 6: commit** `feat(reports): draw the abstract covers from a category and a seed`

### Tarefa 2: dados das páginas

**Arquivos:** criar `tools/reports/pages.yaml`, `tools/reports/page.py`, `tools/reports/tests/test_page.py`.

**Interfaces — produz:**
- `load(path: Path = DATA) -> dict` com as chaves `site`, `pages` e `demos`. `composition` fica de 1 a 5, e `seed` recebe o nome da página quando falta.
- `problems(data: dict, reports: Path) -> list[str]`

Formato de `pages.yaml`:

```yaml
site:
  url: https://snagnever.github.io/macstudio-local-llm/
  note: On this site, "Flash-Next base" is the model with no fine-tune, and "Swift 1.5" is the fine-tune that thinks less.
pages:
  splash192-drivers-2026-12.html:
    frame: full            # full: the whole standard; bar: an older page, with the site bar and the metadata only
    category: speed
    composition: 1
    seed: splash192        # optional, only for the covers of the prototype
    headline: Splash 1.9.2 reads long prompts 16% sooner, and the drivers now run on it
    title: Splash 1.9.2 reads long prompts 16% sooner
    summary: Both drivers start a long session sooner, and no check failed.
    date: 2026-12-27
demos:
  - {href: demos/build-off/opencode-qwen38/, title: "Build-Off: opencode + Qwen3.8", summary: ...}
```

Campos opcionais: `pinned: true` (início do index), `historical: true` (etiqueta), `card: assets/<arquivo>.png` (a página tem imagem própria), `built_by: tools/campaigns/build.py` (só `campaigns.html`, que o git não rastreia), `toc: false` (só o tracker).

- [ ] **Passo 1: escrever os testes de `problems`** com um diretório temporário e um YAML pequeno. Uma asserção por regra, sobre um trecho da mensagem:
  - página no diretório e fora do YAML: `x.html: add it to pages.yaml`;
  - página no YAML e fora do diretório: `x.html: in pages.yaml, not in reports/`, exceto com `built_by`;
  - `title` com 71 caracteres e `summary` com 201: a mensagem tem o campo e o limite;
  - `category` ou `frame` desconhecido; `date` que não é uma data; `card` que não existe;
  - `composition` ausente: a mensagem propõe a próxima da categoria, por exemplo `use composition: 3`. A próxima é a da página mais nova da categoria mais um, e 5 volta para 1;
  - `headline` ausente em `full`; `headline` presente em `bar`.
- [ ] **Passo 2: rodar e ver a falha. Passo 3: implementar. Passo 4: rodar e ver passar.**
- [ ] **Passo 5: escrever `pages.yaml`** com as 44 páginas, o tracker e as nove demos. `index.html` e `opencode-metrics.template.html` ficam fora: o código os conhece.
  - A categoria vem da tabela do spec. Composição, semente e título das 24 páginas do protótipo vêm da lista `P` dele (a composição do protótipo começa em 0: some 1).
  - A data vem do cartão atual de `reports/index.html`. O resumo vem do cartão, com até 200 caracteres.
  - Confira cada número e cada nome de modelo com o cartão e com a página. O título do protótipo é um rascunho.
  - Ressalvas que ficam nos resumos: "agent turn" em `qwen38-27b-stacks`, sem "T_turno"; "recommended sampling" em `qwen38-flashnext-swift15`; "refuses 256K" em `qwen38-flashnext-perf-lines`.
  - `frame: bar` em todas nesta tarefa. `pinned`: `official-drivers` e `campaigns`. `historical`: `overview` e `perf-lines`. `card`: as cinco páginas que já têm `og:image`.
- [ ] **Passo 6: teste do arquivo real:** `assert page.problems(page.load(), REPO / "reports") == []`, e as cinco contagens por categoria: 15, 9, 5, 7 e 9 (com o tracker).
- [ ] **Passo 7: commit** `feat(reports): describe every public page in pages.yaml`

### Tarefa 3: moldura `bar` em todas as páginas

**Arquivos:** modificar `tools/reports/page.py`, `stack.py` (função `render`), `drivers.py` e `atlas.py` (chamada final), `tools/campaigns/build.py`; criar `tools/reports/page-bar.css`; modificar as páginas de `reports/` e os três testes de campanhas fechadas; testes em `test_page.py` e `test_stack.py`.

**Interfaces — produz:**
- `strip(doc: str) -> str`: a página sem os blocos de `page.py`, igual byte a byte ao que o autor escreveu.
- `render(doc: str, name: str, data: dict, stacked: bool) -> str`: `stacked` diz se `stacks.yaml` lista a página.
- Blocos `page-head`, `page-top` e `page-end`, na forma `<!-- page-top:start (tools/reports/page.py) -->\n…\n<!-- page-top:end -->\n`.
- `main(argv) -> int` com `--check` e `--reports`.

Decisões:
- `page-head` entra logo depois de `<meta charset…>`, ou depois de `</title>` quando a página não tem charset. `page-top` entra depois da tag `<body>`, ou antes do primeiro elemento de conteúdo (`div`, `header`, `main`, `nav`, `section`, `h1`, `p`) quando ela falta. A busca ignora scripts, estilos e comentários, como em `stack.py`.
- **Nenhum bloco contém `<header`, `</header>`, `<footer`, `<main` ou `</main>`:** `stack.py` usa essas tags como âncoras. A barra é um `<div class="p-top">`. Em `stack.render`, a máscara passa a cobrir também os blocos `page-*` inteiros.
- Na moldura `bar`, `page-head` tem só os metadados que faltam na página e o CSS da barra. O CSS usa só classes `.p-*` e `currentColor`, porque cada página tem as suas cores.
- `opencode-metrics.template.html` usa os dados de `opencode-metrics.html`.
- `build.py` chama `page.render(…, "campaigns.html", …)` antes de gravar. `page.py` não abre `campaigns.html`.

- [ ] **Passo 1: escrever os testes.**

```python
BAR = '<!doctype html><html><head><meta charset="utf-8"><title>T</title></head><body class="x">\n<main><header><h1>T</h1></header><p>x</p><footer>f</footer></main></body></html>'
BARE = '<!doctype html>\n<meta charset="utf-8">\n<title>T</title>\n<style>p{}</style>\n<div class="wrap"><p>x</p></div>\n'

@pytest.mark.parametrize("doc", [BAR, BARE])
def test_strip_gives_back_the_page(doc):
    out = page.render(doc, "a.html", DATA, True)
    assert page.strip(out) == doc and page.render(out, "a.html", DATA, True) == out

@pytest.mark.parametrize("doc", [BAR, BARE])
def test_the_bar_comes_before_the_content_and_links_to_the_index(doc):
    out = page.render(doc, "a.html", DATA, True)
    assert out.index('<a class="p-home" href="index.html"') < out.index("<p>x</p>")
    assert not re.search(r"</?(header|footer|main)\b", top_block(out))

def test_the_order_of_the_two_tools_does_not_matter():
    a = page.render(stack.render(BAR, PAGE, CATALOG), "a.html", DATA, True)
    b = stack.render(page.render(BAR, "a.html", DATA, True), PAGE, CATALOG)
    assert a == b

def test_a_bar_page_keeps_its_own_metadata():
    doc = BAR.replace("<title>", '<meta name="description" content="mine"><meta property="og:image" content="own.png"><title>')
    out = page.render(doc, "a.html", DATA, True)
    assert out.count('name="description"') == 1 and out.count('property="og:image"') == 1
    assert "og:image:width" not in out and out.count('property="og:title"') == 1

def test_metadata_is_escaped():  # DATA["pages"]["q.html"]: title 'A "B" & <C>'
    assert 'content="A &quot;B&quot; &amp; &lt;C&gt;"' in page.render(BAR, "q.html", DATA, True)
```

  Mais um teste para o endereço absoluto: `og:url` e `og:image` começam com `site.url`, e a imagem é `assets/cards/a.png` ou o valor de `card`.

- [ ] **Passo 2: rodar e ver a falha. Passo 3: implementar. Passo 4: rodar e ver passar.**
- [ ] **Passo 5: ajustar os três testes de página igual ao gerador** (`harness-delivery-2026-11`, `swift-uncensored-2026-11`, `splash178-parallel-2026-12`): a expressão que remove `(stack|effort)` passa a remover `(stack|effort|page-[a-z]+)`. Nada mais muda neles.
- [ ] **Passo 6: escrever as páginas** com `uv run tools/reports/page.py`, `drivers.py`, `atlas.py` e `tools/campaigns/build.py`. Os quatro comandos com `--check` passam em seguida.
- [ ] **Passo 7: provar que só a moldura mudou.** Para cada página, `page.strip(novo)` é igual a `git show origin/main:reports/<página>`.
- [ ] **Passo 8: olhar as 33 páginas antigas** em 390 e 1380 px, nos dois temas, em uma folha de miniaturas. A barra ocupa a largura toda, o texto dela é legível e a página não ganha rolagem horizontal. Quando o `body` tem margem ou largura máxima, corrija em `page-bar.css`, não na página.
- [ ] **Passo 9: commit** `feat(reports): add the site bar and the social metadata to every page`

### Tarefa 4: moldura `full` e a primeira página

**Arquivos:** modificar `page.py`, `pages.yaml`, `reports/splash192-drivers-2026-12.html`; criar `page.css`, `page.js`, `reports/assets/fonts/`; testes em `test_page.py`.

**Interfaces — produz:** `toc(doc: str, stacked: bool) -> list[tuple[str, str]]`: pares (`id`, nome curto) das seções do primeiro nível, com `("model-stack", "Full stack")` no fim quando `stacked`. Ela ignora a seção que `stack.py` escreve, para não depender da ordem.

Contrato de uma página `full`, que o autor escreve: `<head>` só com charset, viewport e o CSS próprio; `<main>` com `<p class="lead">` e as seções `<section id="…" data-toc="…">`; sem título, `<header>`, link para o index, botão de tema ou `<title>`.

Decisões:
- `page-head`: título, metadados, CSS (`page-bar.css` e `page.css`) e um script curto que lê o tema salvo e põe a classe `js` em `<html>`. O CSS próprio da página vem depois e pode mudar o comum.
- `page-top`: barra com botão de tema, capa `inline` com `aria-hidden="true"`, placa com `<h1>`, data e categoria, e o índice. Ele abre o `<div class="p-wrap p-body">`, que `page-end` fecha logo depois de `</main>`. `page-end` leva o `page.js`.
- O CSS vem do protótipo, só com a opção `now`. As consultas de contêiner viram `@media`, e `cqi` vira `vw`. O índice só fica recolhido com a classe `js`.
- `scroll-margin-top` das seções: 62 px abaixo de 1040 px, 28 px acima.
- `page.css` recebe os componentes que a família `splash192` repete: cores, tabelas, `.panel`, `.two`, `.num`, `.scroll`, `.mark`, `.legend`, `.note`, `.small`, `.key`, `#tip` e as classes dos SVG.
- O tema usa a chave `theme` e o atributo `data-theme`, como o index. Todo acesso a `localStorage` fica em `try`.

- [ ] **Passo 1: baixar a fonte** Schibsted Grotesk, só o conjunto latino, pesos 600 a 700 (47 KB, `fonts.gstatic.com`), e a licença `OFL.txt` do repositório da fonte. O usuário aprova o download com este plano.
- [ ] **Passo 2: escrever os testes.**

```python
def test_contents_come_from_the_top_level_sections():
    doc = FULL  # sections: one "One", two "Two" with a nested <section id="in" data-toc="In">
    assert page.toc(doc, True) == [("one", "One"), ("two", "Two"), ("model-stack", "Full stack")]

def test_contents_need_three_entries():  # one section and the full stack
    assert 'class="p-toc"' not in page.render(SHORT, "f.html", DATA, True)

def test_full_page_without_script_has_plain_links():
    out = page.render(FULL, "f.html", DATA, True)
    assert '<a href="#one">One</a>' in out
    assert all(".js" in rule for rule in css_rules(out) if "display:none" in rule and ".p-toc nav" in rule)

def test_full_page_asks_no_other_site_for_its_look():
    assert page.external(page.render(FULL, "f.html", DATA, True)) == []
    assert page.external('<link rel="stylesheet" href="https://x.y/a.css">') == ["https://x.y/a.css"]
```

  Mais: `problems` acusa uma seção `full` sem `id`, sem `data-toc` ou com 27 caracteres, e cita o texto do `h2`; os testes de `strip`, repetição e ordem da Tarefa 3 rodam também com `FULL`; o bloco tem um só `<h1>`, com o `headline`.

- [ ] **Passo 3: rodar e ver a falha. Passo 4: implementar**, com `external(doc: str) -> list[str]` para os endereços `http` em `link`, `script`, `img`, `@import` e `url()`. **Passo 5: rodar e ver passar.**
- [ ] **Passo 6: migrar `splash192-drivers-2026-12`** para `frame: full`, segundo o contrato. Remova o CSS que `page.css` já tem. Nomes curtos: os do protótipo.
- [ ] **Passo 7: comparar o texto visível** com `git show origin/main:reports/splash192-drivers-2026-12.html`, sem scripts, estilos e blocos `page-*`. A diferença é só o título e o link antigo para o index.
- [ ] **Passo 8: verificar no navegador** em 390, 820 e 1380 px, nos dois temas: o clique em cada item leva à seção, e o título dela fica visível; a barra muda de cor quando fica fixa; Escape e o toque fora fecham a lista; abrir a página com `#model-stack` mostra o título da seção; a largura da página não passa da tela; o console não tem erros. Compare as capturas com o protótipo.
- [ ] **Passo 9: commit** `feat(reports): give a page the cover, the plate and the contents`

### Tarefa 5: imagens sociais

**Arquivos:** modificar `page.py`; criar `reports/assets/cards/*.png` e `reports/assets/cards/cards.json`; testes em `test_page.py`.

**Interfaces — produz:** `card_html(name: str, data: dict) -> str`, com 1200 × 630 e o desenho `.o2` do protótipo; `card_key(name: str, data: dict) -> str`, o SHA-256 desse HTML; a opção `--cards`.

- [ ] **Passo 1: escrever os testes.** A chave muda com o título, a categoria ou a semente, e não muda com o `summary` ou a data. `problems` acusa: PNG ausente, PNG que não tem 1200 × 630 (leia o cabeçalho IHDR) e chave antiga, com o comando `uv run tools/reports/page.py --cards`. Uma página com `card` não precisa de PNG gerado.
- [ ] **Passo 2: rodar e ver a falha. Passo 3: implementar.** `--cards` cria só as imagens com chave ausente ou antiga, com o Chrome de `/Applications` sem janela e um perfil temporário. Sem o Chrome, ele para com uma mensagem clara. **Passo 4: rodar e ver passar.**
- [ ] **Passo 5: gerar as imagens** das páginas sem `card`, do tracker e do index. O index usa a categoria `reference`, a composição 1, a semente `index` e o título "Local models on one Mac Studio". Veja todas em uma folha: nenhum título passa de três linhas nem sai da placa. Cada arquivo tem até 200 KB.
- [ ] **Passo 6: commit** `feat(reports): add a social image to every page`

### Tarefa 6: index gerado

**Arquivos:** modificar `page.py`, `reports/index.html`, `tools/campaigns/tests/test_page.py` (`test_site_index_links_the_dashboard`) e os três testes de campanhas fechadas que descrevem o cartão; criar `page-index.css`, `reports/assets/covers/*.svg`; testes em `test_page.py`.

**Interfaces — produz:** `index_html(data: dict) -> str`. Cada item é `<a class="row" data-cat="speed" href="x.html">…</a>`: `href` é o último atributo, porque um teste antigo procura `href="x.html">`.

- [ ] **Passo 1: escrever os testes.** As fixadas vêm primeiro, depois as outras da mais nova para a mais antiga, com o nome do arquivo como desempate; as demos ficam no fim, sem imagem; cada página do YAML aparece uma vez; um título com `&` sai escapado; `site.note` aparece uma vez; `historical` mostra a etiqueta; não há endereço externo de aparência. `problems` acusa uma capa ausente ou diferente de `covers.svg(…, "file")` e um index diferente de `index_html`.
- [ ] **Passo 2: rodar e ver a falha. Passo 3: implementar.** O filtro de texto e os botões de categoria (`aria-pressed`) escondem as linhas e mostram a mensagem "No work matches the filter." quando nada sobra. Sem script, a lista aparece inteira. As imagens têm `alt=""`, `loading="lazy"`, largura e altura. **Passo 4: rodar e ver passar.**
- [ ] **Passo 5: ajustar os testes que descrevem o index antigo.** `harness-delivery-2026-11`, `swift-uncensored-2026-11` e `splash161-2026-11`: a asserção passa a ser só `'href="<página>"' in index`. `test_site_index_links_the_dashboard`: o tracker e os drivers vêm antes das outras páginas. Os outros três testes de campanhas passam sem mudança; se um deles falhar, corrija o resumo.
- [ ] **Passo 6: verificar no navegador** em 390 e 1380 px, nos dois temas: os dois filtros, juntos e separados, e a ordem.
- [ ] **Passo 7: commit** `feat(reports): generate the index from pages.yaml`

### Tarefa 7: CI, publicação e documentos

**Arquivos:** `.github/workflows/tests.yml`, `.github/workflows/publish-pages.yml`, `Taskfile.yml`, `AGENTS.md`, `reports/README.md`, `tools/README.md`, `tools/campaigns/tests/test_publish.py`.

- [ ] **Passo 1: teste do workflow.** Em `test_publish.py`, acrescente à lista de entradas que publicam o site: `tools/reports/pages.yaml`, `tools/reports/page*` e `tools/reports/covers.py`. Rode e veja a falha.
- [ ] **Passo 2: CI.** `uv run tools/reports/page.py --check` entra em `tests.yml` depois de `atlas.py`, com `if: ${{ !cancelled() }}`, e em `task check`, que passa a dizer "seven checks". `task reports` roda também `atlas.py` e `page.py`. Em `publish-pages.yml`: os caminhos do Passo 1 e a verificação de `site/assets/covers/campaigns.svg`, `site/assets/cards/index.png` e `site/assets/fonts/schibsted-grotesk.woff2`.
- [ ] **Passo 3: provar que a checagem falha.** Mude um `title`, rode `--check`, veja a saída 1 com o comando que corrige, e desfaça.
- [ ] **Passo 4: documentos.**
  - `AGENTS.md`: a regra "A dashboard" troca o cartão à mão por: uma entrada em `pages.yaml` com `frame: full`, o contrato da página, `page.py`, `page.py --cards`. Na seção "Reports", cite `page.py` ao lado de `stack.py`.
  - `reports/README.md`: uma seção "Create a page" com um modelo mínimo, os campos, as cinco categorias, os comandos e a regra das capas (nada que pareça um gráfico).
  - `tools/README.md`: as linhas de `page.py` e `covers.py`, a checagem, e o número de checagens nas duas tabelas (uma delas ainda diz "five").
- [ ] **Passo 5: rodar tudo.** `task check` e, porque os testes de campanhas fechadas mudaram, todas as suítes: `python3 tools/ci/run_tests.py --jobs 4 --timeout 900`. Referência de antes da mudança: 40 das 41 suítes passaram com `--jobs 6`. A outra, `tools/tests`, passou do limite de 300 s, e todos os arquivos dela passaram em processos separados. `test_rig_drivers.py` leva quase 5 minutos sozinho.
- [ ] **Passo 6: commit** `ci(reports): check the page standard and document it`
- [ ] **Passo 7: pedir ao usuário** a aprovação para o push e o pull request. O corpo lista as categorias, os títulos e os resumos das 44 páginas para a revisão, e diz que nenhum instalador do rig precisa rodar.

---

# Pull request 2: as outras dez páginas e o tracker

Começa de `main` depois do merge do primeiro, em uma branch nova.

### Tarefa 8: páginas com gerador

**Arquivos:** `tools/reports/drivers.py` (`CSS`, `THEME`, `html_page`), `tools/reports/atlas.py` (`CSS`, `render`), `pages.yaml`, os testes `test_drivers.py` e `test_atlas.py`, e as duas páginas.

- [ ] **Passo 1: mudar os testes que descrevem a moldura antiga** (título, botão de tema, `nav.toc`) para o contrato da Tarefa 4. Rode e veja a falha.
- [ ] **Passo 2: implementar.** `html_page` e `render` passam a escrever só o conteúdo. `THEME` e o `nav.toc` saem. O CSS que fica é o que `page.css` não tem, com as cores comuns. O `<header>` vira `<p class="lead">`; a máquina e a data da linha acima do título ficam no texto. No atlas, as 15 categorias internas não entram no índice.
- [ ] **Passo 3: rodar** as suítes de `tools/reports/tests` e as quatro checagens. **Passo 4:** a comparação de texto do Passo 7 da Tarefa 4 e a verificação do Passo 8, nas duas páginas. No atlas, teste também os filtros e a tabela em 390 px.
- [ ] **Passo 5: commit** `feat(reports): move the drivers page and the atlas to the page standard`

### Tarefa 9: oito páginas editadas à mão

**Arquivos:** `flashnext-ngram-q8-results`, `nemochonk-vs-drivers-2026-12`, `nemochonk-omlx-2026-12`, `flashnext-uncensored-lora-2026-12`, `qwen4-kvark-uncensored-2026-12`, `qwen4-rig-card`, `qwen4-less-thinking-2026-12`, `qwen4-specialist-2026-12`; `page.css`; `pages.yaml`.

- [ ] **Passo 1: migrar uma página por vez**, segundo o contrato da Tarefa 4. Mantenha os `id` que já existem (`use`, `base`, `agent`, `parameters`, `longtail` e os do `qwen4-rig-card`). Um componente que duas páginas usam vai para `page.css`.
- [ ] **Passo 2: em cada página,** a comparação de texto e a verificação no navegador da Tarefa 4. `qwen4-rig-card` usa `<div class="wrap">` e outro conjunto de cores: os chips e o texto abaixo do título ficam no conteúdo.
- [ ] **Passo 3: `problems` fica vazio**, e um teste fixa que as 11 páginas da tabela "Migração" do spec têm `frame: full`.
- [ ] **Passo 4: commit** por página, `docs(reports): move <página> to the page standard`

### Tarefa 10: tracker

**Arquivos:** `tools/campaigns/template.html`, `tools/campaigns/build.py`, `tools/campaigns/tests/test_page.py`, `pages.yaml` (`frame: full`, `toc: false`).

- [ ] **Passo 1: mudar os testes** do cabeçalho: um só `<h1>`, um só botão de tema, o link para o index na barra, nenhuma lista `p-toc`. As asserções sobre a fonte JetBrains Mono, os ícones e as cores ficam. Rode e veja a falha.
- [ ] **Passo 2: implementar.** O `<header>` do modelo sai. O texto de apresentação vira `<p class="lead">`. O script do tema antigo sai. Com `toc: false`, a moldura não tem coluna lateral, e o conteúdo usa a largura toda.
- [ ] **Passo 3: verificar no navegador** as quatro abas, os filtros, os endereços com filtro e a barra de filtros fixa, em 390 e 1380 px, nos dois temas.
- [ ] **Passo 4: commit** `feat(campaigns): move the tracker to the page standard`

### Tarefa 11: verificação final

- [ ] **Passo 1: `task check`** e todas as suítes, como na Tarefa 7.
- [ ] **Passo 2: servir `reports/` localmente** e abrir as 11 páginas, o index e o tracker em 390, 820 e 1380 px, nos dois temas: nenhum erro no console, nenhum arquivo ausente e nenhuma rolagem horizontal.
- [ ] **Passo 3: pedir ao usuário** a aprovação para o push e o pull request, e uma verificação em um celular real depois da publicação. Depois do merge, abrir uma página publicada e conferir o endereço da imagem social.
