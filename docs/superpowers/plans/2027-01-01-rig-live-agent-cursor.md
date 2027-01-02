# O cursor do agente: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** com `rig note --at <alvo> "<texto>"`, um cursor do agente vai até um lugar da página ao vivo, marca-o e abre a nota ao lado.

**Architecture:** `rig.py` grava o alvo na linha da nota, e `reader.py` o valida e repassa. Um script novo, `guide.js`, acha o alvo na página e
move o cursor, a marca e o balão. `agent.js` continua a decidir qual nota abre e onde, e volta à pílula quando o alvo não está na página.

**Tech Stack:** Python 3.9 com a biblioteca padrão; JavaScript sem build; pytest, com node para a página.

**Spec:** [2027-01-01-rig-live-agent-cursor-design.md](../specs/2027-01-01-rig-live-agent-cursor-design.md).
[Protótipo aprovado](../specs/2027-01-01-rig-live-agent-cursor-mockup.html): a aparência e o movimento vêm dele. O arquivo tem fontes
embutidas: leia-o com `cut -c1-600`.

## Global Constraints

- `rig.py`, `reader.py` e `server.py` rodam no `python3` 3.9 do macOS, sem dependência.
- Uma nota sem `--at` funciona como hoje. Os testes atuais das notas passam, com uma só mudança: a nota que o leitor devolve ganha `"at": None`.
- A página nunca rola, abre uma parte ou move o foco do teclado sem um clique.
- Todo texto entra como texto. `at` nunca entra em um seletor CSS nem em HTML: ele só é chave de um `Map` ou é comparado com uma lista fixa.
- Guarde o nome do alvo, nunca o nó. O lugar é medido de novo em cada quadro, e só enquanto o cursor está na tela.
- Um `@keyframes` de `index.html` muda só `opacity` e `transform`, e uma `transition` não muda `width`, `height`, `margin`, `top` nem `left`. Um
  teste já confere isso. O traço à mão usa `transition` de `stroke-dashoffset`.
- Com `still()` verdadeiro não há voo nem animação: a marca, o cursor e o balão aparecem prontos, e a rolagem é imediata.
- Código, comentários, textos da página e commits em inglês. Os textos da página são os do protótipo.
- Cada commit termina com `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Nada roda no rig. A instalação vem depois do merge e precisa do sim do usuário.

**Antes da Task 1:**

1. Leia "O rosto do agente" abaixo. As Tasks 1 a 3 podem começar já. As Tasks 4 a 6 esperam o merge de `feat/rig-live-agent-face`.
2. Crie um worktree no branch `feat/rig-live-agent-cursor`, a partir de `origin/main` (`0d730c10` ou mais novo). O `main` local está atrasado.
3. O primeiro commit leva a spec, o protótipo e este plano, que estão sem commit no checkout principal.

### O rosto do agente

O branch `feat/rig-live-agent-face`, de outra sessão, troca a pílula por um rosto no canto da tela. Em 2027-01-01 ele muda `agent.js`,
`index.html` e os testes da página, sem commit. Antes da Task 4, junte `origin/main` com ele e leia o `agent.js` que entrou. As Tasks 4 a 6 usam
as palavras da spec. Troque-as assim **[proposta]**:

| Na spec e neste plano | Com o rosto |
|---|---|
| a pílula, `dock().view == "pill"`, `pill()` | o rosto, `"face"`, `rest()` |
| a nota na pílula, `"note"` | o balão ao lado do rosto, `"note"` |
| o histórico, `"history"` | a conversa, `"chat"` |
| a pílula chama e o cursor sai do logo | o rosto chama e o cursor sai dele. O rosto some até o cursor voltar |
| o estilo do balão do protótipo | o estilo de `.agent-balloon`, com o lugar, "Show me" e o fechamento deste plano |
| "History: N notes" | o botão que já abre a conversa, "All N notes" |
| um clique na pílula aponta de novo | o rosto abre a conversa, como nesse branch. A última nota da conversa ganha o botão "Show on the page", se o alvo está na página |

O último item muda o teste `again` da Task 5: o clique é no botão novo, e a conversa fecha antes de o cursor sair.
Se os nomes que entraram no `main` são outros, use os do `main` e corrija esta tabela no mesmo commit.

`PYTEST` abaixo é este comando, e vale só para o arquivo que você muda. Uma suíte inteira roda só com `tools/ci/run_tests.py`:

```bash
uv run --no-project --python 3.12 --with pytest --with pyyaml --with numpy pytest -q -p no:cacheprovider
```

## Review Focus

1. **A nota chega em uma pausa entre dois testes.** O alvo é do teste que terminou, e a página mostra a pausa. A nota abre na pílula (Task 5).
2. **Duas notas chegam no mesmo segundo.** Só a última aponta, e não sobram dois balões (Task 5).
3. **A conexão volta com as mesmas notas.** O cursor fica onde está, e a nota não entra de novo (Task 5).
4. **A questão do alvo recebe a resposta e muda de lista.** O cursor continua nela (Task 3).
5. **A pessoa troca a vista das fases com o cursor em uma fase.** O cursor vai ao novo lugar da fase, ou espera na borda (Task 3).

## Arquivos

| Arquivo | Responsabilidade | Tasks |
|---|---|---|
| `tools/scripts/rig.py` | ler, conferir e gravar o alvo | 1 |
| `tools/scripts/rig-live/reader.py` | validar e repassar `at` | 2 |
| `tools/scripts/rig-live/guide.js` (novo) | achar o alvo; mover o cursor, a marca e o balão | 3, 4 |
| `tools/scripts/rig-live/index.html` | a marcação, o estilo, `route.nodes` e as chamadas | 3, 4 |
| `tools/scripts/rig-live/agent.js` | qual nota abre, onde, e o conteúdo do balão | 5 |
| `tools/scripts/rig-live/server.py`, `install.sh` | servir e instalar `guide.js` | 3 |
| `tools/tests/rig_live_dom.js`, `rig_live_page.js` | medidas e `Range` no DOM de teste | 3 |
| `README.md` da página, `docs/rig-operations.md`, o brief de `campaign-start` | o uso e as regras | 1, 2, 6 |

---

### Task 1: `rig note --at`

**Files:**
- Modify: `tools/scripts/rig.py` (docstring, constantes, `note()`, `main()`), `docs/rig-operations.md` ("The notes of the agent")
- Test: `tools/tests/test_rig.py` (seção `# rig note`)

**Interfaces:**
- Produces: a linha de `logs/notes.jsonl` com `at`:
  - `{"kind": "question", "id": 12, "step": str, "started": float}`
  - `{"kind": "chart", "id": "reading" | "writing" | "memory", "t": float, "step": str, "started": float}`
  - `{"kind": "phase", "id": str}` e `{"kind": "part", "id": "mac" | "track" | "result" | "test" | "measured"}`
- Produces: `target_of(text: str) -> dict`, com a forma lida; `placed(at: dict, document: dict, step: dict, now: float) -> dict`, com o alvo completo;
  `note(campaign, agent, text, at=None)`.

- [ ] **Step 1: escreva os testes que falham**

```python
def aimed(noted, **fields):
    noted.index.apply(lambda d: (d.update(current="s1", phases=[{"id": "p1", "title": "Speed"}]),
                                 d["steps"][0].update({"id": "s1", "phase": "p1", "started": time.time() - 600, "ended": None, **fields})))


@pytest.mark.parametrize("target, at", [("question:12", {"kind": "question", "id": 12}), ("phase:p1", {"kind": "phase", "id": "p1"}),
                                        ("part:result", {"kind": "part", "id": "result"})])
def test_a_note_points_at_a_place(rig, noted, target, at):
    aimed(noted)
    assert rig.main(["note", "--agent", "claude", "--at", target, "Look."]) == 0
    found = noted.rows()[0]["at"]
    if at["kind"] == "question":
        assert found.pop("step") == "s1" and abs(found.pop("started") - (time.time() - 600)) < 5
    assert found == at


@pytest.mark.parametrize("target, ago", [("chart:writing", 0), ("chart:writing@4", 360), ("chart:memory@9.5", 30)])
def test_a_chart_target_has_a_time(rig, noted, target, ago):
    aimed(noted)
    assert rig.main(["note", "--agent", "claude", "--at", target, "Look."]) == 0
    at = noted.rows()[0]["at"]
    assert at["step"] == "s1" and abs(time.time() - ago - at["t"]) < 5


def test_a_chart_target_with_no_minute_in_a_test_that_ended_is_its_end(rig, noted):
    aimed(noted, ended=(end := time.time() - 60))
    noted.index.apply(lambda d: d.update(current=None))
    assert rig.main(["note", "--agent", "claude", "--at", "chart:reading", "Look."]) == 0
    assert noted.rows()[0]["at"]["t"] == end


@pytest.mark.parametrize("target", ["", "question", "question:0", "question:x", "question:12@3", "chart:power", "chart:writing@", "chart:writing@-1",
                                    "chart:writing@nan", "chart:writing@11", "phase:gone", "phase:", "part:charts", "part:engine", "word:x"])
def test_a_target_that_the_page_cannot_find_is_refused(rig, noted, capsys, target):
    aimed(noted)
    assert rig.main(["note", "--agent", "claude", "--at", target, "Look."]) == 64
    assert not noted.file.exists() and capsys.readouterr().err


def test_a_question_target_needs_a_test_that_started(rig, noted):
    aimed(noted, started=None)
    assert rig.main(["note", "--agent", "claude", "--at", "question:1", "Look."]) == 64 and not noted.file.exists()


def test_a_note_with_no_target_has_no_field_for_it(rig, noted):
    assert rig.main(["note", "--agent", "claude", "Look."]) == 0 and "at" not in noted.rows()[0]
```

Em `test_from_another_machine_the_note_keeps_its_agent`, acrescente: `["note", "--at", "question:12", "Ready."]` vai ao rig com
`--at question:12`, e `["note", "--at", "word:x", "Ready."]` sai com 64 e não abre o SSH.

- [ ] **Step 2: rode e veja falhar.** `PYTEST tools/tests/test_rig.py -k "note or target"`. Esperado: FAIL, `unrecognized arguments: --at`.
- [ ] **Step 3: implemente.** `target_of` roda em `main()` junto de `note_text`, antes do SSH. `placed` roda em `note()`, com o `step` que essa função já
  escolhe, e antes de abrir o arquivo. Regras:
  - o número da questão vai de 1 a 99999; o minuto é decimal, sem sinal e finito;
  - `chart` com minuto depois de agora, ou depois do fim do teste, sai com 64 e diz quantos minutos o teste tem;
  - uma fase vale quando está em `document["phases"]` **e** algum passo a usa: a página só desenha essas. O erro lista as fases que valem;
  - o erro de forma lista as quatro formas. `Stop` não pode cair no `except` que vira 69.
- [ ] **Step 4: rode de novo.** O mesmo comando. Esperado: PASS.
- [ ] **Step 5: escreva o uso** na docstring de `rig.py` e em `docs/rig-operations.md`: a tabela de alvos da spec e as três regras de "As regras
  para o agente".
- [ ] **Step 6: commit.** `feat(rig): let a note point at a place of the live page`

### Task 2: o leitor repassa o alvo

**Files:**
- Modify: `tools/scripts/rig-live/reader.py` (`Notes.note`), `tools/scripts/rig-live/README.md` (a linha `notes` do formato)
- Test: `tools/tests/test_rig_live_view.py`

**Interfaces:**
- Consumes: o campo `at` da Task 1.
- Produces: cada nota tem a chave `at`, com o objeto da Task 1 ou `None`. `aim(value: object) -> Optional[dict]` em `reader.py`.

- [ ] **Step 1: escreva os testes que falham**

```python
GOOD = [{"kind": "question", "id": 12, "step": "b1", "started": 5.0}, {"kind": "chart", "id": "writing", "t": 9.0, "step": "b1", "started": 5.0},
        {"kind": "phase", "id": "a"}, {"kind": "part", "id": "result"}]
BAD = [7, [], {}, {"kind": "word", "id": "x"}, {**GOOD[0], "id": "12"}, {**GOOD[0], "id": True}, {**GOOD[0], "started": None}, {**GOOD[0], "step": 3},
       {**GOOD[1], "id": "power"}, {**GOOD[1], "t": "9"}, {"kind": "phase", "id": 7}, {"kind": "part", "id": "charts"}]


@pytest.mark.parametrize("at", GOOD)
def test_a_note_keeps_its_target(campaign, at):
    campaign.step()
    note(campaign, "Look.", at={**at, "more": "x"})
    assert reader.View().snapshot()["notes"][0]["at"] == at  # and no other field


@pytest.mark.parametrize("at", BAD)
def test_a_wrong_target_does_not_lose_the_note(campaign, at):
    campaign.step()
    note(campaign, "Look.", at=at)
    [found] = reader.View().snapshot()["notes"]
    assert (found["text"], found["at"]) == ("Look.", None)
```

Em `test_a_note_comes_in_the_next_look_and_only_then`, acrescente `"at": None` ao dicionário esperado.

- [ ] **Step 2: rode e veja falhar.** `PYTEST tools/tests/test_rig_live_view.py -k "note or target"`. Esperado: FAIL, `KeyError: 'at'`.
- [ ] **Step 3: implemente `aim()`** com `number()` e as duas listas fixas de nomes. Os textos `id` e `step` passam por `cut()`.
- [ ] **Step 4: rode de novo.** Esperado: PASS.
- [ ] **Step 5: atualize o formato** no README: `notes = [{t, agent, text, phase, at: null | {kind, id, …}}]`.
- [ ] **Step 6: commit.** `feat(rig-live): give the page the target of a note`

### Task 3: achar o alvo na página

**Files:**
- Create: `tools/scripts/rig-live/guide.js`
- Modify: `index.html` (`<script src="/guide.js">` antes de `agent.js`; `drawPhases`, `groupsOf`), `server.py:14` e `SCRIPTS`, `install.sh` (`SOURCES`)
- Modify: `tools/tests/test_rig_live_install.py:21`, `test_rig_live_server.py:117`, `test_rig_live_visitors.py:70` (as listas de arquivos)
- Modify: `tools/tests/rig_live_dom.js`, `tools/tests/rig_live_page.js`
- Test: `tools/tests/test_rig_live_page.py`

**Interfaces:**
- Consumes: `note.at` da Task 2; `rows`, `charts`, `route`, `valueAt`, `draw`, `store`, `clock` e `still` de `index.html`.
- Produces: `guide.find(at) -> null | {hidden: true, reveal} | {hidden: false, box: {x, y, w, h}, tip: [x, y], reveal}`, em px da janela. `null` é um alvo
  ausente. `reveal()` abre o que esconde o alvo e rola até ele.
- Produces: `route.nodes: Map<id da fase, nó>`, refeito em cada `drawPhases`.

- [ ] **Step 1: prepare o DOM de teste.** Em `rig_live_dom.js`, `getBoundingClientRect()` devolve `width` e `height` a partir de `left/right` e
  `top/bottom`, e `x` e `y`. Em `rig_live_page.js`: `guide.js` entra na lista de `code` antes de `agent.js`; `start()` devolve também `guide`;
  `document.createRange()` devolve um objeto cujo `getBoundingClientRect()` é o do nó de `selectNodeContents(nó)`; `screen.phone` responde a
  `(max-width:759px)`, a consulta que `guide.js` usa para "tela menor que 760 px".
  Rode `PYTEST tools/tests/test_rig_live_page.py`. Esperado: PASS, sem teste novo, com um `guide.js` que só tem `find: () => null`.
- [ ] **Step 2: escreva os testes que falham.** Cada cenário de `rig_live_page.js` devolve um mapa de nome para `'absent'`, `'hidden'` ou `'shown'`.

```python
def test_the_guide_finds_a_question(page):
    found = page("the_guide_finds_a_question")  # 14 questions: 12 answers, question 2 and 5 wrong, the newest first
    assert not found["errors"]
    assert found["states"] == {"newest": "shown", "eleventh": "hidden", "waits": "hidden", "no_such": "absent", "other_step": "absent", "other_try": "absent"}
    assert found["filter"] == ["hidden", "shown"]       # question 12 with the filter "wrong", and after reveal()
    assert found["reveal"] == ["shown", "shown"]        # the eleventh and the one that waits, after reveal()
    assert found["moves"] == ["shown", "shown"]         # a question whose answer comes while it is the target
    assert found["scrolled"] == 3                       # only reveal() scrolls


def test_the_guide_finds_a_point_of_a_chart(page):
    found = page("the_guide_finds_a_point_of_a_chart")
    assert not found["errors"] and found["box"] == [34, 34]
    assert found["center_is_the_value"] and found["after_a_new_scale"]  # c.X and c.Y of now
    assert found["states"] == {"gap": "absent", "other_step": "absent", "in_a_pause": "absent", "no_engine": "absent"}


def test_the_guide_finds_a_phase_in_each_view(page):
    found = page("the_guide_finds_a_phase_in_each_view")  # 12 phases, the 7th runs
    assert not found["errors"]
    for view in ("scroll", "groups", "small", "cards", "row", "list"):
        assert found[view]["now"] == "shown" and found[view]["no_such"] == "absent", view
        assert set(found[view]["all"]) <= {"shown", "hidden"} and set(found[view]["after_reveal"]) == {"shown"}, view
    assert "hidden" in found["groups"]["all"] and "hidden" in found["list"]["all"] and "hidden" in found["scroll"]["all"]


def test_the_guide_finds_the_title_of_a_part(page):
    found = page("the_guide_finds_the_title_of_a_part")
    assert not found["errors"] and found["states"] == {"test": "shown", "track": "shown", "measured": "absent"}  # a quality test has no measurements


def test_a_question_has_its_words_marked_and_not_its_row(page):
    found = page("a_question_has_its_words_marked")
    assert found["wide"]["right"] < found["cost_left"] and found["phone"]["right"] > found["cost_left"] and found["phone"]["right"] <= 1000 - 11
```

- [ ] **Step 3: rode e veja falhar.** `PYTEST tools/tests/test_rig_live_page.py -k guide`. Esperado: FAIL, todos os estados `absent`.
- [ ] **Step 4: implemente `find`.** Decida o estado pelos dados e pelo estado da página, e não pelo tamanho do nó:
  - **Questão e gráfico:** `store.data.step` tem o mesmo `id`, e `started` difere menos de 1 s. Se não, `null`.
  - **Questão:** o nó vem de `rows.nodes.get(id)`, com `$('test')` na tela. Ela está escondida quando não está em `$('questions')` nem em `$('waiting')`,
    quando é a 11ª ou mais com a classe `few`, ou quando está em `$('waiting')` com `$('rest')` fechado. `reveal()` faz `rows.wrong = false`,
    `rows.every = <chave do teste>`, abre `$('rest')` só se preciso, e chama `draw(true)`.
  - **Gráfico:** ausente com `$('charts').hidden` ou `clientWidth` 0. O valor é `valueAt(points até clock.t, at.t, max(15, c.x(4) - c.x(0)))`. A caixa tem
    34 px com o centro no ponto, e a ponta fica 9 px abaixo e à direita do centro. Os três gráficos, na ordem de `charts`, são `reading`, `writing` e `memory`.
  - **Fase:** ausente quando `phasesOf(campaign)` não tem o id. Escondida quando `route.nodes` não a tem, ou quando a vista é `scroll` e o meio dela
    está fora de `$('route')`, com a conta de `drawEdges`. `reveal()` abre `route.past` ou `route.rest`, conforme a fase vem antes ou depois de
    `currentOf`; se ela ainda não tem nó, abre o outro.
  - **Parte:** ausente com a seção escondida. A caixa é a do texto do `h2`.
  - A caixa de texto vem de um `Range`. As folgas e a ponta são as do protótipo (`place()`), e a caixa fica entre 9 px e `innerWidth - 11`.
  - `reveal()` termina com `scrollIntoView({block: 'center', inline: 'center', behavior: still() ? 'auto' : 'smooth'})`.
- [ ] **Step 5: preencha `route.nodes`** em `drawPhases`: o `keep` de hoje grava o nó com o id sem o prefixo `now `, e o nó `now <id>` vence o outro. Em
  `groupsOf`, as fases de "Next" passam por uma função que só grava em `route.nodes`, para o foco e `data-step` não mudarem.
- [ ] **Step 6: ligue o arquivo novo** em `server.py`, `install.sh` e nas três listas de testes.
- [ ] **Step 7: rode.** `PYTEST tools/tests/test_rig_live_page.py tools/tests/test_rig_live_server.py tools/tests/test_rig_live_install.py tools/tests/test_rig_live_visitors.py`.
  Esperado: PASS.
- [ ] **Step 8: commit.** `feat(rig-live): find the target of a note on the page`

### Task 4: o cursor, a marca e o balão

**Files:**
- Modify: `guide.js`; `index.html` (marcação depois de `#dock`, estilo, `frame()`, um ouvinte de `scroll`)
- Test: `tools/tests/test_rig_live_page.py`, `tools/tests/rig_live_page.js`

**Interfaces:**
- Consumes: `guide.find` da Task 3.
- Produces:
  - `guide.spot(tip, {w, h, foot}) -> {side: 'here' | 'up' | 'down', at: [x, y]}` e
    `guide.beside([x, y], side, {w, h}, {w, h, phone}) -> {x, y, corner: 'tl' | 'tr' | 'bl' | 'br' | ''}`, funções sem DOM. Em `spot`, `foot` é a
    altura do balão no celular, ou 0;
  - `guide.point(at, {from, logo, name, arrives, lost}) -> boolean`: `false` quando o alvo está ausente, e nada muda. `from` é `[x, y]` do logo.
    `arrives()` roda quando o cursor chega e devolve o nó do balão. `lost()` roda quando o alvo some;
  - `guide.leave(home: [x, y], done)`: fecha o balão, e o cursor volta. `guide.drop()`: tira tudo agora. `guide.draw()`: um quadro. `guide.on`: se há cursor;
  - o balão recebe as classes `far` e `up`. O botão de `agent.js` com a classe `guide-show` só aparece com `far`, e chama `guide.reveal()`.

- [ ] **Step 1: escreva os testes que falham**

```python
def test_the_places_of_the_cursor_and_of_the_balloon(page):
    found = page("the_places_of_the_guide")  # a window of 1000 x 800, a balloon of 370 x 150
    assert found["spot"] == {"middle": ["here", [500, 400]], "below": ["down", [500, 786]], "above": ["up", [500, 14]], "left": ["down", [30, 786]],
                             "right": ["up", [940, 14]], "foot": ["down", [500, 606]]}  # foot 150: 800 - 150 - 30 - 14
    assert found["beside"] == {"room": [520, 426, "tl"], "right_edge": [524, 426, "tr"], "low": [520, 530, "bl"], "down": [520, 602, "bl"],
                               "up": [520, 48, "tl"], "phone": [315, 636, ""]}


def test_the_cursor_goes_to_its_target(page):
    found = page("the_cursor_goes_to_its_target")
    assert not found["errors"] and found["start"] == found["from"] and found["arrived_after"] <= 1.1
    assert found["half"] not in (found["from"], found["tip"]) and found["end"] == found["tip"]
    assert found["before"] == [False, 0] and found["after"] == [True, 1]  # the mark and the calls of arrives()


def test_the_cursor_follows_a_scroll_at_once_and_waits_at_the_edge(page):
    found = page("the_cursor_follows_a_scroll")
    assert not found["errors"] and found["moved"] == 100 and found["edge"] == ["far", False] and found["back"] == ["", True]


def test_a_target_that_goes_away_says_so_one_time(page):
    found = page("a_target_goes_away")
    assert not found["errors"] and found["lost"] == 1 and found["on"] is False and found["absent"] is False


def test_the_guide_with_no_motion(page):
    found = page("the_guide_with_no_motion")
    assert found["at_once"] == [True, 1] and found["after_a_scroll"] == found["tip"] and found["home"] is False  # all in the same call, with no frame
```

Os valores de `beside` usam as entradas `room` (500, 400, here), `right_edge` (900, 400, here), `low` (500, 700, here), `down` (500, 786), `up` (500, 14) e
`phone` (500, 300, here).

- [ ] **Step 2: rode e veja falhar.** `PYTEST tools/tests/test_rig_live_page.py -k "guide or cursor or balloon or target"`. Esperado: FAIL.
- [ ] **Step 3: implemente as duas funções sem DOM.** `spot`: a margem é 14 px; o chão é `h - 14`, ou `h - foot - 30 - 14` no celular; "here" quando
  `margem + 6 <= y <= chão - 30`; fora disso, `x` fica entre 30 e `w - 60`. `beside`:
  - `right = x + 24 + bw < w - 12`; `below = up, ou here com y + 30 + bh < h - 12`;
  - `X = clamp(right ? x + 20 : x - bw - 6, 12, w - bw - 12)`;
  - `Y = below ? y + (up ? 34 : 26) : y - bh - (down ? 34 : 20)`;
  - no celular, `X = (w - bw) / 2`, `Y = h - bh - 14` e `corner` vazio;
  - `Y` nunca é menor que 14. Com `side` "up", a seta gira 45°; com "down", -135°; com "here", 0°.
- [ ] **Step 4: implemente o movimento** com o `glider` do protótipo. Ele guarda a diferença entre o lugar antigo e o novo e a leva a zero, então uma
  rolagem move o cursor no mesmo quadro. O lugar novo só começa um voo quando `side` ou o alvo muda. O tempo é `380 + 0,9 × distância`, entre 380 e
  1050 ms; a curva é 0,16 no cursor e 0 no balão. `point()` com o cursor já na tela parte do lugar atual, e não de `from`.
- [ ] **Step 5: implemente a marca e o estilo.** Traga `hand(w, h)` do protótipo, com o laço para caixas menores que 60 px. Ela só
  aparece quando o cursor chegou e `side` é "here". A marcação é `<div id="guide" role="region" aria-label="What the AI agent points at">` com a marca, o balão e o cursor. Ela fica fixa, com `z-index` 7 e sem receber o
  ponteiro; só o balão recebe. O CSS é o de "THE NEW PART" do protótipo, com os ids novos e com as Global Constraints.
- [ ] **Step 6: ligue na página.** `frame()` chama `guide.draw()` depois de `draw()`. Com `still()`, um ouvinte de `scroll` com `capture` chama
  `guide.draw()`, porque a página só desenha uma vez por segundo.
- [ ] **Step 7: rode** o arquivo inteiro. Esperado: PASS, com o teste dos `@keyframes`.
- [ ] **Step 8: commit.** `feat(rig-live): move a cursor to the target of a note`

### Task 5: o agente usa o cursor

**Files:**
- Modify: `agent.js`, `index.html` (só o que `agent.reset` e `agent.close` já tocam)
- Test: `tools/tests/test_rig_live_page.py`, `tools/tests/rig_live_page.js`

**Interfaces:**
- Consumes: `guide.point`, `guide.leave`, `guide.drop`, `guide.reveal` e `guide.on` da Task 4.
- Produces: o estado `points` em `$('dock').dataset.view`, com `$('dock')` invisível (classe `away`) e ainda no lugar, para `from` e `home`.

- [ ] **Step 1: escreva os testes que falham.** `state()` no cenário devolve `[dock().view, guide.on, texto do balão ou null]`.

```python
def test_a_note_with_a_target_points_at_it(page):
    found = page("a_note_points")
    assert not found["errors"] and found["calls"][:2] == ["pill", False]           # the pill calls first, as today
    assert found["points"][:2] == ["points", True] and "In question 2" in found["points"][2]
    assert found["heard"] == "Note from Claude, an AI agent: In question 2, no answer." and found["buttons"] == ["Close", "Show me", "History: 3 notes"]
    assert found["words"][0] == found["words"][1] and found["held"] == "points"     # the pointer on the balloon stops the time
    assert found["closes"][:2] == ["pill", False] and found["again"][:2] == ["points", True]  # after 20 s; a click on the pill points again
    assert found["escape"][:2] == ["pill", False] and found["history"][:2] == ["history", False]
    assert found["focus_moved"] is False and found["scrolled"] == 0


@pytest.mark.parametrize("why", ["absent", "other_try", "in_a_pause", "no_target"])
def test_a_note_opens_in_the_pill_when_it_cannot_point(page, why):
    found = page("a_note_cannot_point")
    assert not found["errors"] and found[why][:2] == ["note", False]


def test_a_target_that_goes_away_opens_the_note(page):
    found = page("the_target_of_a_note_goes_away")
    assert not found["errors"] and found["after"][:2] == ["note", False]


def test_two_notes(page):
    found = page("two_notes")
    assert not found["errors"] and found["together"][1:] == [True, "The second."]   # both in one second: only the last one points
    assert found["next"] == ["points", True, "The third."] and found["from_the_cursor"]  # from target to target, not by the pill
    assert found["no_target"][:2] == ["note", False]                              # the cursor goes back, and the pill has the note
    assert found["in_history"][:2] == ["history", False]


def test_a_note_that_points_and_the_page_around_it(page):
    found = page("a_note_points_and_the_page_changes")
    assert not found["errors"] and found["new_connection"] == found["before"]       # the same notes again: nothing starts again
    assert found["resized"][:2] == ["points", True]
    assert found["old"][:2] == ["pill", False] and found["first_view"][:2] == ["pill", False]  # older than 10 min, or there when the page opened
    for gone in ("replay", "index", "closed"):
        assert found[gone][:2] == [None, False], gone


def test_a_note_points_with_no_motion(page):
    found = page("a_note_points_with_no_motion")
    assert found["open"][:2] == ["points", True] and found["words"][0] == found["words"][1] and found["closes"][:2] == ["pill", False]
```

- [ ] **Step 2: rode e veja falhar.** `PYTEST tools/tests/test_rig_live_page.py -k "note or notes"`. Esperado: os novos FAIL, os antigos PASS.
- [ ] **Step 3: separe o que a nota da pílula e o balão dividem:** as palavras que entram, o tempo de 20 s e `inUse()`. `inUse()` passa a olhar também
  `#guide`, e `listen()` põe `held` nos dois. Rode os testes antigos. Esperado: PASS.
- [ ] **Step 4: implemente `points()`.** `comes()` e o clique na pílula tentam `guide.point(last().at, …)` e, com `false`, chamam `note()` como hoje.
  `arrives()` monta o balão do protótipo: o logo, `<nome>, an AI agent`, "Live" com a regra de 60 s, as palavras, "Show me", "History: N notes" e o
  botão de fechar. `lost()` chama `note()`. Fechar chama `guide.leave(lugar do logo, pill)`.
- [ ] **Step 5: trate as outras entradas.** `hide()` e `reset()` chamam `guide.drop()`. Em `draw()`, uma largura nova não redesenha o estado `points`, e
  uma nota igual não reinicia. Uma nota nova sem alvo no estado `points` espera `guide.leave` e depois abre.
- [ ] **Step 6: rode** `PYTEST tools/tests/test_rig_live_page.py`. Esperado: PASS.
- [ ] **Step 7: commit.** `feat(rig-live): point at the place that a note is about`

### Task 6: documentos e verificação

**Files:**
- Modify: `tools/scripts/rig-live/README.md` (a seção da pílula e a tabela de arquivos), `.claude/skills/campaign-start/brief.md` ("NOTES FOR THE LIVE
  PAGE"), `tools/README.md` (a linha de `rig.py`), `CLAUDE.md` (o item de `rig note`), se o texto ficar incompleto

- [ ] **Step 1: escreva os documentos.** No README: o que a pessoa vê, o alvo escondido, o alvo ausente e o que não aponta (gravações, notas antigas). No brief,
  uma frase: `--at question:12`, `chart:writing@23`, `phase:<id>` ou `part:result` quando a nota fala de um lugar da página, e o texto faz sentido sem o cursor.
- [ ] **Step 2: veja no navegador** com uma campanha falsa servida neste Mac em `127.0.0.1`. Use `rig_live_campaign.py` para os dados e acrescente linhas a
  `notes.jsonl`. Confira: os quatro tipos de alvo; "Show me" em uma questão e em uma fase escondidas; as seis vistas; 390 px e 1280 px; claro e escuro;
  teclado e Esc; movimento reduzido. Meça os quadros por segundo durante um voo, com a janela visível. Esperado: 50 ou mais. Menos que isso é um
  problema para corrigir, e não para anotar. Este Mac pode contar como "local" e ficar sem movimento: abra por outro endereço, se preciso.
- [ ] **Step 3: rode as verificações** em série com o trabalho já em commit: `task check`. Esperado: sete verificações sem falha. Um aviso de arquivo
  desatualizado manda rodar o gerador daquele arquivo.
- [ ] **Step 4: commit.** `docs(rig-live): tell how a note points at a place`
- [ ] **Step 5: pare e mostre ao usuário.** O pull request, o merge e a instalação esperam o sim dele. O texto do pull request diz que, depois do merge, o rig
  precisa do checkout novo e de `bash tools/scripts/rig-live/install.sh`. A ordem segura é os dois juntos: uma página antiga ignora o alvo, e um
  `rig.py` antigo recusa `--at`.
