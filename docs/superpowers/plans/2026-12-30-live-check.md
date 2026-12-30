# Correção ao vivo — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a página ao vivo mostra a correção de cada resposta enquanto ela acontece, o acerto ou o erro, e o motivo.

**Architecture:** o avaliador do `bench2.py` escreve as suas etapas no arquivo do texto ao vivo e grava o motivo no registro.
`reader.py` junta as duas fontes em um campo só, `step.check`. Um script novo, `check.js`, desenha a coluna do avaliador, o mapa de erros
e a etapa Check a partir desse campo.

**Tech Stack:** Python só com a biblioteca padrão; JavaScript sem build; pytest, com node para a página.

**Spec:** [2026-12-30-live-check-design.md](../specs/2026-12-30-live-check-design.md).
[Protótipo aprovado](../specs/2026-12-30-live-check-mockup.html): a aparência vem dele.

## Global Constraints

- `reader.py`, `server.py` e `live_text.py` rodam no `python3` 3.9 do macOS, sem dependência.
- `correct`, `grade_reason` e a ordem dos testes não mudam, com ou sem `LIVE_TEXT`.
- Uma falha ao publicar a correção gera um aviso no `stderr` e nunca encerra o `bench2.py`.
- `grade()` e `grade_livecodebench()` devolvem três valores e ganham no máximo um argumento opcional, no fim. `_run_lcb_functional_test` e
  `_run_lcb_stdin_test` devolvem dois. `_run_lcb_stdin_test` recebe `rule` só quando o problema tem uma.
- Cada texto de um motivo tem no máximo 300 caracteres, com `…` no fim quando foi cortado.
- A página não mostra caminhos de arquivo. Todo texto entra na página como texto, nunca como HTML.
- Sem movimento quando `still()` é verdadeiro (menos movimento, ou o próprio Mac Studio).
- Código, comentários, textos da página e commits em inglês. Os textos exatos estão nas tarefas.
- Nenhum arquivo de `bench/` muda. Nada roda no rig antes da Task 9, que precisa do sim do usuário.
- Cada commit termina com `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

**Antes da Task 1:** crie um worktree no branch `feat/rig-live-check`, a partir de `origin/main` (`967434c5` ou mais novo: ele tem o `pause.js`).
O `main` local está atrasado. O primeiro commit leva a spec, o protótipo e este plano.

Comando dos testes, chamado de `PYTEST` abaixo:

```bash
uv run --no-project --python 3.12 --with pytest --with pyyaml --with numpy pytest -q -p no:cacheprovider
```

## Review Focus

1. **`rig pause --now` no meio de uma correção.** A página não fica presa em "Checking", nem depois que a mesma questão roda de novo (Task 4).
2. **Um programa que escreve muita saída, ou bytes que não são texto.** O motivo tem no máximo 300 caracteres, e o teste continua (Task 2).
3. **Uma linha estragada no arquivo do texto ao vivo.** O serviço a ignora e continua (Task 4).
4. **Entrada ou saída com `<` e `&`.** A coluna mostra os caracteres (Task 5).
5. **A próxima questão começa antes do fim da animação.** O resultado anterior aparece inteiro, e as contagens ficam certas (Task 6).

## Arquivos

| Arquivo | Responsabilidade | Tasks |
|---|---|---|
| `tools/bench/probe/live_text.py` | escrever as linhas `check`, `test` e `verdict` | 1 |
| `tools/local-llm-bench-m4-32gb/scripts/bench2.py` | o motivo, a publicação e o registro | 2, 3 |
| `tools/scripts/rig-live/reader.py` | `step.check` e `check` em `/api/question` | 4 |
| `tools/scripts/rig-live/check.js` (novo) | a coluna, o mapa e a etapa Check | 5, 6, 7 |
| `tools/scripts/rig-live/index.html` | a marcação, o estilo e as chamadas | 5, 6, 7 |
| `tools/scripts/rig-live/server.py`, `install.sh` | servir e instalar o `check.js` | 5 |
| os dois `README.md` e `CLAUDE.md` | o que a página mostra e o formato dos dados | 8 |

---

### Task 1: O avaliador escreve no arquivo do texto ao vivo

**Files:**
- Modify: `tools/bench/probe/live_text.py`
- Test: `tools/bench/tests/test_live_text.py`

**Interfaces:**
- Produces: `class Grading(Writer)`, criada com `Grading(path: Path, question: object)`, e os métodos `begin(of: Optional[int]) -> None`,
  `ran(done: int) -> None` e `verdict(correct: Optional[bool], detail: dict) -> None`. `verdict` escreve a linha e fecha o arquivo.

- [ ] **Step 1: Escreva os testes que falham**

```python
DETAIL = {"done": 3, "of": 3, "reason": None}


def grading(path):
    one = live_text.Grading(path, 7)
    one.begin(3)
    for done in (1, 2, 3):
        one.ran(done)
    one.verdict(True, DETAIL)
    return [(row["question"], row["kind"], row["value"]) for row in rows(path)]


def test_the_grader_writes_its_steps(tmp_path, monkeypatch):
    monkeypatch.setattr(live_text, "EVERY_S", 0)
    assert grading(tmp_path / "text.jsonl") == [(7, "check", 3), (7, "test", 1), (7, "test", 2), (7, "test", 3),
                                                (7, "verdict", {"correct": True, **DETAIL})]


def test_fast_tests_make_one_row(tmp_path, monkeypatch):
    monkeypatch.setattr(live_text, "EVERY_S", 60)
    assert [row[1:] for row in grading(tmp_path / "text.jsonl")] == [("check", 3), ("test", 3), ("verdict", {"correct": True, **DETAIL})]


def test_a_grader_that_cannot_write_goes_on(tmp_path, capsys):
    one = live_text.Grading(tmp_path, 7)  # a folder
    one.begin(None)
    one.verdict(False, DETAIL)
    assert capsys.readouterr().err.count("the live text is not written") == 1
```

- [ ] **Step 2: Rode e veja falhar**

Run: `PYTEST tools/bench/tests/test_live_text.py -k "grader or fast_tests"`
Expected: FAIL com `module 'live_text' has no attribute 'Grading'`

- [ ] **Step 3: Implemente `Grading`**

`ran` escreve quando passaram `EVERY_S` segundos desde a última linha; senão guarda o número. `verdict` escreve antes o número guardado.
Acrescente os três tipos à tabela do texto no início do arquivo.

- [ ] **Step 4: Rode e veja passar**

Run: `PYTEST tools/bench/tests/test_live_text.py`
Expected: PASS

- [ ] **Step 5: Commit** — `feat(bench): let the grader write its steps to the live text`

---

### Task 2: O avaliador diz o motivo

**Files:**
- Modify: `tools/local-llm-bench-m4-32gb/scripts/bench2.py` (`_run_lcb_program`, `grade_livecodebench`, `grade`)
- Create: `tools/local-llm-bench-m4-32gb/tests/test_grade_detail.py`

**Interfaces:**
- Consumes: os métodos `begin` e `ran` de `live_text.Grading` (Task 1).
- Produces:
  - `clip(value: object) -> str`, com `TEXT_MAX = 300`
  - `no_paths(text: str) -> str`
  - `class Check`, criada com `Check(live=None)`: os campos `of`, `done` e `reason`, todos `None` no início; `begin(of)`, `ran(done)`,
    `failed(kind: str, **fields)` e `detail() -> dict` com as chaves `done`, `of` e `reason`. `live` é um `Grading` ou `None`.
  - `grade(benchmark, question, response_text, finish_reason, check=None)` e `grade_livecodebench(question, response_text, check=None)`

- [ ] **Step 1: Escreva os testes que falham**

Os testes que rodam um programa têm `@pytest.mark.mac`, como em `test_lcb_runner.py`.

```python
def told(benchmark, question, answer, finish="stop"):
    check = bench2.Check()
    ok, _, reason = bench2.grade(benchmark, question, answer, finish, check=check)
    assert (ok, reason) == bench2.grade(benchmark, question, answer, finish)[::2] or "lcb_" in reason  # the grade does not change
    return check.detail()


def stdin_question(*tests, number="q"):
    return {"question_id": number, "testtype": "stdin", "test_cases": [{"input": i, "output": o} for i, o in tests]}


ECHO = "```python\nprint(input())\n```"


@pytest.mark.mac
def test_a_right_answer_has_its_number_of_tests():
    assert told("livecodebench", stdin_question(("1", "1"), ("2", "2")), ECHO) == {"done": 2, "of": 2, "reason": None}


@pytest.mark.mac
def test_another_output():
    assert told("livecodebench", stdin_question(("1", "1"), ("2", "9"), ("3", "3")), ECHO) == {
        "done": 2, "of": 3, "reason": {"kind": "output", "test": 2, "input": "2", "expected": "9", "got": "2"}}


@pytest.mark.mac
def test_a_program_that_stops():
    found = told("livecodebench", stdin_question(("1", "1")), "```python\nopen('/private/tmp/no/such.txt')\n```")["reason"]
    assert found["kind"] == "error" and found["error"].startswith(("PermissionError", "FileNotFoundError")) and "'such.txt'" in found["error"]
    assert (found["test"], found["input"], found["expected"]) == (1, "1", "1") and "got" not in found


@pytest.mark.mac
def test_a_program_that_is_too_slow(monkeypatch):
    monkeypatch.setattr(bench2, "LCB_TIMEOUT_S", 1)
    assert told("livecodebench", stdin_question(("1", "1")), "```python\nwhile True: pass\n```")["reason"] == {
        "kind": "timeout", "test": 1, "input": "1", "expected": "1"}


@pytest.mark.mac
def test_a_skipped_test_does_not_count(monkeypatch):
    monkeypatch.setitem(bench2.LCB_INVALID_TESTS, "q", {0})
    found = told("livecodebench", stdin_question(("0", "x"), ("1", "1"), ("2", "9")), ECHO)
    assert (found["done"], found["of"], found["reason"]["test"]) == (2, 2, 2)


@pytest.mark.mac
def test_a_problem_with_more_than_one_right_output():
    number = next(iter(bench2.LCB_RULES))
    assert told("livecodebench", stdin_question(("1", "9"), number=number), "```python\nprint('no')\n```")["reason"]["many"] is True


@pytest.mark.mac
@pytest.mark.parametrize("code", ["print('é' * 1_000_000)", "import sys; sys.stdout.buffer.write(b'\\xff\\xfe')"])
def test_a_strange_output_has_a_short_reason(code):
    found = told("livecodebench", stdin_question(("i" * 1000, "1")), f"```python\n{code}\n```")["reason"]
    texts = [value for value in found.values() if isinstance(value, str)]
    assert max(map(len, texts)) == 300 and found["input"].endswith("…") and json.dumps(found)


@pytest.mark.mac
def test_threads_do_not_mix_their_reasons():
    def one(n):
        return told("livecodebench", stdin_question((str(n), "x")), ECHO)["reason"]["got"]
    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(one, range(16))) == [str(n) for n in range(16)]


def test_a_replaced_runner_gives_a_reason_with_no_output(monkeypatch):
    """Two closed campaigns put a function with no `rule` in the place of this one."""
    monkeypatch.setattr(bench2, "_run_lcb_stdin_test", lambda code, test: (False, "mismatch"))
    assert told("livecodebench", stdin_question(("1", "2")), ECHO)["reason"] == {"kind": "output", "test": 1, "input": "1", "expected": "2"}


@pytest.mark.parametrize("benchmark, question, answer, finish, reason", [
    ("gpqa", {"expected": "D"}, "The answer is B", "stop", {"kind": "choice", "expected": "D", "got": "B"}),
    ("math", {"expected": "4"}, "\\boxed{5}", "stop", {"kind": "value", "expected": "4", "got": "5"}),
    ("drop", {"expected_answers": ["4", "four"]}, "five", "stop", {"kind": "value", "expected": "4 or four", "got": "five"}),
    ("math", {"expected": "4"}, "five", "stop", {"kind": "missing", "what": "result"}),
    ("livecodebench", stdin_question(("1", "1")), "", "stop", {"kind": "missing", "what": "code"}),
    ("math", {"expected": "4"}, "\\boxed{", "length", {"kind": "cut"})])
def test_the_reason_of_the_other_tests(benchmark, question, answer, finish, reason):
    assert told(benchmark, question, answer, finish) == {"done": None, "of": None, "reason": reason}


@pytest.mark.parametrize("text, clean", [
    ('File "/var/folders/td/x/T/lcb_a.py", line 3', 'File "lcb_a.py", line 3'), ("'/Users/name/a/b.txt'", "'b.txt'"),
    ("3/4 of http://127.0.0.1:8591/v1/chat", "3/4 of http://127.0.0.1:8591/v1/chat")])
def test_no_paths(text, clean):
    assert bench2.no_paths(text) == clean


def test_a_page_that_fails_does_not_stop_the_grader(capsys):
    class Broken:
        def begin(self, of):
            raise RuntimeError("no")
    check = bench2.Check(Broken())
    check.begin(2)
    check.ran(1)
    assert check.detail() == {"done": 1, "of": 2, "reason": None} and "the check is not shown" in capsys.readouterr().err
```

Acrescente dois testes de `humaneval` com `@pytest.mark.mac`: uma resposta que falha em um `assert` dá `{"kind": "error", "error": "AssertionError"}`, sem
`test`, `input` e `expected`; uma resposta vazia dá `{"kind": "missing", "what": "code"}`.

- [ ] **Step 2: Rode e veja falhar**

Run: `PYTEST tools/local-llm-bench-m4-32gb/tests/test_grade_detail.py`
Expected: FAIL com `module 'bench2' has no attribute 'Check'`

- [ ] **Step 3: Implemente**

- `no_paths` troca `(?<![\w./:])/(?:[^\s"':,/]+/)+([^\s"':,/]*)` por `\1`.
- `_run_lcb_program` guarda o resultado do processo em um `threading.local()`. `grade_livecodebench` limpa esse valor antes de cada teste.
- O motivo do LiveCodeBench vem do segundo valor do teste: `timeout` dá `timeout`, `mismatch` dá `output`, e qualquer outro dá `error`. O campo
  `error` é a última linha com texto do `stderr`; sem ela, o texto depois de `exec_error: `; sem os dois, `exit code N`. Ele passa por `no_paths`.
- `got` e `error` ficam fora do motivo quando não há processo guardado e nada para dizer. `many` só entra quando é verdadeiro.
- `begin(None)` vale para os testes que não são do LiveCodeBench, e para uma resposta sem código. Um texto sem bloco de código conta como código: o avaliador de hoje já o roda. `no_tests` e `no_fn_name` ficam sem motivo.
- `Check` chama `live` dentro de um `try`. Na primeira falha, imprime `bench2: the check is not shown: <error>` no `stderr` e não chama mais.

- [ ] **Step 4: Rode a suíte do runner e as campanhas que importam o `bench2`**

Run: `python3 tools/ci/run_tests.py tools/local-llm-bench-m4-32gb/tests bench/lcb-regrade-2026-10/tests bench/flashnext-next-steps-2026-10/tests bench/swift15-flashnext-2026-10/tests bench/nemochonk-variants-2026-12/tests`
Expected: todas as suítes passam

- [ ] **Step 5: Commit** — `feat(bench2): keep the reason of each grade`

---

### Task 3: O `bench2.py` publica a correção e grava o motivo

**Files:**
- Modify: `tools/local-llm-bench-m4-32gb/scripts/bench2.py` (`ask_live`, `run_benchmark`)
- Test: `tools/local-llm-bench-m4-32gb/tests/test_grade_detail.py`, `tools/local-llm-bench-m4-32gb/tests/test_resume.py`

**Interfaces:**
- Consumes: `live_text.Grading` (Task 1); `Check` e `grade(..., check=)` (Task 2).
- Produces:
  - `after_answer(benchmark: str, question: dict, r: dict) -> tuple[dict, Optional[bool], Optional[str], str, Optional[dict]]`: o estado do
    sistema, `correct`, `extracted`, `grade_reason` e `grade_detail`. `r` é o que `api_call` devolve.
  - o campo `grade_detail` do registro: `{"done", "of", "reason"}` ou `null`

- [ ] **Step 1: Escreva os testes que falham**

```python
def reply(content="\\boxed{5}", finish="stop", error=None):
    return {"content": content, "finish_reason": finish, "error": error}


@pytest.fixture
def text(tmp_path, monkeypatch):
    path = tmp_path / "text.jsonl"
    monkeypatch.setattr(bench2, "LIVE_TEXT", str(path))
    monkeypatch.setattr(bench2, "get_system_state", lambda: {"gpu_temp_c": 50})
    return lambda: [(row["kind"], row["value"]) for row in map(json.loads, path.read_text().splitlines())] if path.exists() else []


SUM = {"question_num": 3, "expected": "4"}
WRONG = {"done": None, "of": None, "reason": {"kind": "value", "expected": "4", "got": "5"}}


def test_the_check_goes_to_the_live_text(text):
    assert bench2.after_answer("math", SUM, reply()) == ({"gpu_temp_c": 50}, False, "5", "wrong", WRONG)
    assert text() == [("check", None), ("verdict", {"correct": False, **WRONG})]


def test_without_the_live_text_the_reason_stays(text, monkeypatch):
    monkeypatch.setattr(bench2, "LIVE_TEXT", None)
    assert bench2.after_answer("math", SUM, reply())[-1] == WRONG and text() == []


@pytest.mark.parametrize("r", [reply("", "error", "refused"), reply(" \n", "length")])
def test_an_answer_that_did_not_come_has_no_check(text, r):
    _, correct, _, _, detail = bench2.after_answer("math", SUM, r)
    assert correct is False and detail is None and text() == []


def test_the_grader_does_not_wait_for_the_state_of_the_system(text, monkeypatch):
    graded = threading.Event()
    monkeypatch.setattr(bench2, "get_system_state", lambda: {"waited": graded.wait(5)})
    real = bench2.grade
    monkeypatch.setattr(bench2, "grade", lambda *a, **k: (real(*a, **k), graded.set())[0])
    assert bench2.after_answer("math", SUM, reply())[0] == {"waited": True}
```

Em `test_resume.py`, com a `fixture` `bench`:

```python
def test_each_record_has_the_detail_of_its_grade(bench):
    bench.server.text = "\\boxed{5}"
    bench.run()
    assert [(r["correct"], r["grade_reason"], r["grade_detail"]["reason"]["got"]) for r in bench.rows()] == [(False, "wrong", "5")] * 3
```

- [ ] **Step 2: Rode e veja falhar**

Run: `PYTEST tools/local-llm-bench-m4-32gb/tests/test_grade_detail.py tools/local-llm-bench-m4-32gb/tests/test_resume.py`
Expected: FAIL com `no attribute 'after_answer'` e `KeyError: 'grade_detail'`

- [ ] **Step 3: Implemente `after_answer` e use-a em `run_benchmark`**

O estado do sistema roda em outra thread, e a correção na atual. `wall_end` continua a ser lido antes dela. Tire de `ask_live` o carregamento do módulo
`live_text`, para as duas funções usarem o mesmo. Uma falha ao criar o `Grading` tem o mesmo aviso de `Check`. `SandboxUnavailable` continua
a encerrar o teste.

- [ ] **Step 4: Rode e veja passar**

Run: `PYTEST tools/local-llm-bench-m4-32gb/tests`
Expected: PASS

- [ ] **Step 5: Commit** — `feat(bench2): show the check of each answer while it runs`

---

### Task 4: O serviço envia `step.check`

**Files:**
- Modify: `tools/scripts/rig-live/reader.py` (`regraded`, `Step`, `question`)
- Test: `tools/tests/test_rig_live_view.py`

**Interfaces:**
- Consumes: as linhas da Task 1 e o campo `grade_detail` da Task 3.
- Produces:
  - `check_of(row: dict) -> Optional[dict]`: um registro de `bench2.py` como `check`
  - `class Grader`: `add(row: dict)`, e os campos `now: Optional[dict]` e `since: Optional[float]`, a hora do `start` da questão
  - o campo `check` do passo: `null` ou `{question, of, done, state, reason, code}`, com `state` em `checking`, `right`, `wrong`, `open`, `none`, `failed`
  - `check` na resposta de `question()`: o mesmo objeto, ou `null` quando o registro não tem `grade_detail`

- [ ] **Step 1: Escreva os testes que falham**

```python
REASON = {"kind": "output", "test": 2, "input": "1", "expected": "9", "got": "2"}


def answered(campaign, n, correct, **more):
    campaign.add("records", {"benchmark": "livecodebench", "question_num": n, "question_of": 3, "wall_end": time.time(), "elapsed_s": 1,
                             "completion_tokens": 5, "correct": correct, "finish_reason": "stop", "raw_response": "x", **more})


def check(campaign, view=None):
    return ((view.poll(), view)[1] if view else reader.View()).snapshot()["step"]["check"]


def checked(question, state, of=None, done=None, reason=None, code=None):
    return {"question": question, "of": of, "done": done, "state": state, "reason": reason, "code": code}


def test_the_check_while_it_runs(campaign):
    campaign.step(files=TEXTS)
    view = reader.View()
    assert check(campaign, view) is None
    write(campaign, 1, ("start", None), ("answer", "x"), ("end", True))
    assert check(campaign, view) == checked(1, "checking")  # also a bench2.py that does not write its check
    write(campaign, 1, ("check", 3), ("test", 1))
    assert check(campaign, view) == checked(1, "checking", 3, 1)
    write(campaign, 1, ("verdict", {"correct": False, "done": 2, "of": 3, "reason": REASON}))
    assert check(campaign, view) == checked(1, "wrong", 3, 2, REASON)
    answered(campaign, 1, False, grade_reason="fail_test1:mismatch")  # the record of the same question does not take the reason away
    write(campaign, 2, ("start", None), ("think", "x"))
    assert check(campaign, view) == checked(1, "wrong", 3, 2, REASON)
    write(campaign, 2, ("end", True), ("check", 4))
    assert check(campaign, view) == checked(2, "checking", 4, 0)


def test_only_the_change_goes_to_the_page(campaign):
    campaign.step(files=TEXTS)
    view = reader.View()
    data = view.snapshot()
    write(campaign, 1, ("start", None), ("end", True), ("check", 3))
    data = applied(data, *view.poll())
    write(campaign, 1, ("test", 2))
    kind, change = view.poll()
    assert kind == "update" and change["step"]["fields"] == {"check": checked(1, "checking", 3, 2)}
    assert applied(data, kind, change)["step"] == view.snapshot()["step"]


def test_a_check_with_no_verdict_goes_away(campaign):
    campaign.step(files=TEXTS)
    answered(campaign, 1, True, grade_detail={"done": 3, "of": 3, "reason": None})
    write(campaign, 2, ("start", None), ("end", True), ("check", 3))
    view = reader.View()
    assert check(campaign, view)["question"] == 2
    campaign.state.end_step("b1", None)  # rig pause --now
    assert check(campaign, view) == checked(1, "right", 3, 3)
    campaign.step(files=TEXTS, started=1.0)
    write(campaign, 2, ("start", None))  # the same question again
    assert check(campaign, view) == checked(1, "right", 3, 3)


@pytest.mark.parametrize("more, found", [
    ({"correct": False, "grade_detail": {"done": 2, "of": 3, "reason": REASON}}, checked(1, "wrong", 3, 2, REASON)),
    ({"correct": False, "grade_reason": 'fail_test0:rc=1: File "/var/folders/x/T/lcb_a.py", line 3'},
     checked(1, "wrong", code='fail_test0:rc=1: File "lcb_a.py", line 3')),
    ({"correct": False}, checked(1, "wrong")), ({"correct": None}, checked(1, "open")),
    ({"correct": False, "error": "refused"}, checked(1, "failed")),
    ({"correct": False, "finish_reason": "length", "raw_response": ""}, checked(1, "none"))])
def test_the_check_of_a_record(campaign, more, found):
    campaign.step()
    answered(campaign, 1, **more)
    assert check(campaign) == found


@pytest.mark.parametrize("rows", [[("check", "many"), ("test", None)], [("test", 4)], [("check", 3), ("verdict", "yes")],
                                  [("check", 3), ("verdict", {"correct": False, "reason": {"kind": "<b>", "test": []}})]])
def test_a_bad_row_changes_nothing_else(campaign, rows):
    campaign.step(files=TEXTS)
    write(campaign, 1, ("start", None), ("end", True), *rows)
    found = check(campaign)
    assert found["question"] == 1 and found["reason"] is None and found["state"] in ("checking", "wrong")


@pytest.mark.parametrize("again, kept", [({"correct": False, "grade_reason": "fail_test1:mismatch"}, True), ({"correct": True, "grade_reason": "pass"}, False),
                                         ({"correct": False, "grade_reason": "fail_test2:mismatch"}, False), ({"correct": False}, False)])
def test_a_corrected_grade_keeps_the_detail_only_of_the_same_error(campaign, again, kept):
    campaign.step()
    answered(campaign, 1, False, grade_reason="fail_test1:mismatch", grade_detail={"done": 2, "of": 3, "reason": REASON})
    path = campaign.dir / "results/regraded/r.jsonl"
    path.parent.mkdir()
    path.write_text(json.dumps({"question_num": 1, "wall_end": time.time() + 9, **again}) + "\n")
    found = check(campaign)
    assert (found["reason"] == REASON) is kept and found["state"] == ("right" if again["correct"] else "wrong")
    assert found["code"] == (None if kept or again["correct"] else again.get("grade_reason"))
```

Em `test_rig_live_server.py`, ao lado do teste que já usa `/api/question`: um registro com `grade_detail` devolve `check` com o mesmo objeto de `check_of`; um
registro sem ele devolve `"check": null`; e `reason` e `error` não têm mais o caminho.

- [ ] **Step 2: Rode e veja falhar**

Run: `PYTEST tools/tests/test_rig_live_view.py -k "check or corrected or bad_row"`
Expected: FAIL com `KeyError: 'check'`

- [ ] **Step 3: Implemente**

- `Step` guarda o `check_of` do último registro com `question_num`, já com a nota corrigida, e um `Grader` que lê as mesmas linhas que `Talk`.
- O `check` do passo é o de `Grader`, salvo em quatro casos, em que é o do último registro: o passo acabou; `Grader.now` é `None`; o último registro é
  de outra questão e a sua resposta terminou depois de `since`; ou o estado é `checking` e o último registro é da mesma questão e terminou depois de `since`.
- `Grader`: `start` guarda a questão e a hora, e apaga uma correção sem veredito; `end` com `true` abre `checking`; `check` põe `of` e `done = 0`; `test`
  muda `done`; `verdict` fecha. Uma linha de outra questão, ou com um valor de outro tipo, não muda nada.
- Um motivo só passa com um `kind` da tabela da spec. Cada campo de texto é cortado em 300 caracteres, e um campo de outro tipo sai.
- `regraded()` tira `grade_detail` quando a nota corrigida muda `correct` ou o começo de `grade_reason`. O começo é
  `fail_test<N>:<rc|mismatch|timeout|exec_error>`, ou o texto todo quando não há esse formato.
- `code` é o `grade_reason` sem caminhos, só em `wrong` e sem `grade_detail`. Use a mesma expressão de `no_paths` da Task 2: o serviço instalado não importa o `bench2`.

- [ ] **Step 4: Rode e veja passar**

Run: `PYTEST tools/tests/test_rig_live_view.py tools/tests/test_rig_live_reader.py tools/tests/test_rig_live_server.py`
Expected: PASS. Os testes antigos que comparam o passo inteiro ganham o campo `check`.

- [ ] **Step 5: Confira o Python do rig**

Run: `/usr/bin/python3 -c "import sys; sys.path[:0] = ['tools/scripts/rig-live', 'tools/bench', 'tools/bench/probe']; import reader, live_text; print(sys.version_info[:2])"`
Expected: `(3, 9)`, sem erro

- [ ] **Step 6: Commit** — `feat(rig-live): send the check of each answer to the page`

---

### Task 5: A coluna aberta e a etapa Check

**Files:**
- Create: `tools/scripts/rig-live/check.js`
- Modify: `tools/scripts/rig-live/index.html`, `server.py` (`SCRIPTS`, texto do início), `install.sh` (`SOURCES`)
- Test: `tools/tests/test_rig_live_page.py`, `rig_live_page.js`, `rig_live_dom.js`, `test_rig_live_install.py` (`FILES`), `test_rig_live_server.py` (a lista de scripts)

**Interfaces:**
- Consumes: `step.check` (Task 4).
- Produces: o objeto global `verdict`, com `draw(seconds: number)`, `listen()`, `reset()`, `words(check) -> [word, sentence, note]` e
  `facts(check) -> Node | null`. `index.html` carrega `check.js` depois de `pause.js` e antes de `result.js`, e chama `verdict.draw` logo depois de `talk.draw`.

**Origem do código:** o `const verdict = (() => {…})()` e o CSS do protótipo. O protótipo tem restos de versões anteriores. Não traga: `#dock`, o tema
`data-theme`, `scene`, `codeOf`, `found()`, nem o CSS de `.tests`, `.was`, `.count`, `.clean-check`, `#verdict-past`, `#verdict-open`, `#verdict-name`, `#line-score` e
`.clean.last`. Junte as classes `clean` e `map` ao estilo de `#verdict`.

- [ ] **Step 1: Escreva os testes que falham**

Crie em `rig_live_page.js` a função `graded(check, fields)`: a campanha de `speaking(fields)` ao vivo, com `step.check = check`. Crie `column()`, que devolve
`{hidden, title, name, word, sentence, note, facts, bar, checked}`; `checked` diz se `#engine` tem a classe `checked`. O cenário `the_words_of_a_check` desenha cada
`check` de uma lista e devolve `[word, sentence, note, facts]` de cada um. Os textos da tabela são exatos:

```python
def test_the_words_of_a_check(page):
    found = page("the_words_of_a_check")
    assert not found["errors"] and found["words"] == [
        ["Checking", "Test 12 of 44", None, []],
        ["Checking", "The result comes when the check ends.", None, []],                                    # no number of tests
        ["Right", "It passed all 43 tests.", None, []],
        ["Right", None, None, []],                                                                          # no number of tests
        ["Wrong", "Test 33 of 44 gave another output.", None, [["Input", "<b>1 & 2"], ["Expected", "9"], ["The program gave", "10"]]],
        ["Wrong", "Test 33 of 44 gave another output.", None, [["Input", "1"], ["One right output", "9"], ["The program gave", "Nothing"]]],
        ["Wrong", "The program stopped with an error in test 1 of 24.", None, [["Input", "1"], ["Expected", "9"], ["Error", "TypeError: x"]]],
        ["Wrong", "The program stopped with an error.", None, [["Error", "AssertionError"]]],               # HumanEval
        ["Wrong", "Test 7 of 40 took too long.", None, [["Input", "1"], ["Expected", "9"]]],
        ["Wrong", "It chose B, and the right answer is D.", None, []],
        ["Wrong", "It gave another answer.", None, [["Expected", "4"], ["The answer", "5"]]],
        ["Wrong", "The answer has no code.", None, []],
        ["Wrong", "The answer has no result.", None, []],
        ["Wrong", "The answer reached the token limit.", None, []],
        ["Wrong", "Test 33 gave another output.", "This test did not save the input and the output.", []],  # code fail_test32:mismatch
        ["Wrong", "Test 1 took too long.", "This test did not save the input and the output.", []],
        ["Wrong", "The program stopped with an error in test 1.", "This test did not save the input and the output.", []],
        ["Wrong", "It chose B, and the right answer is D.", None, []],                                      # code wrong(exp=D,got=B)
        ["Wrong", "This test did not save the reason.", None, []],
        ["Not graded", "This test gives no grade to this answer.", None, []],
        ["No answer", "The model reached the token limit before the first text of its answer.", None, []],
        ["Failed", "The request to the model failed.", None, []]]


def test_when_the_column_is_there(page):
    found = page("when_the_column_is_there")
    assert not found["errors"]
    assert found["first"]["title"] == "Last result" and found["first"]["sentence"] == "The first result comes when the answer to question 1 is complete."
    assert found["checking"]["title"] == "Now" and found["checking"]["bar"] and found["checking"]["name"] == "4. Problem 4"
    assert found["wrong"]["title"] == "Last result" and not found["wrong"]["bar"] and found["said"] == "4. Problem 4. Wrong: test 33 of 44 gave another output"
    assert [found[k]["hidden"] for k in ("first", "checking", "wrong", "only_failed", "rig_pause")] == [False] * 5
    # records with no grade, records with no grade and a `checking` with no number of tests, tool-eval-bench, a probe, a pause between two tests, a recording
    assert [found[k]["hidden"] for k in ("ungraded", "ungraded_checking", "case", "probe", "pause", "recording", "not_live")] == [True] * 7
    assert found["wrong"]["checked"] and not found["ungraded"]["checked"]


def test_the_check_is_the_fourth_stage(page):
    found = page("the_check_is_the_fourth_stage")
    assert [found[k][3] for k in ("think", "checking", "over")] == [["later", "Check", ""], ["on", "Check", "12 of 44"], ["done", "Check", "33 of 44"]]
    assert found["marks"][3] == "part check" and len(found["ungraded"]) == 3
```

- [ ] **Step 2: Rode e veja falhar**

Run: `PYTEST tools/tests/test_rig_live_page.py -k "check or column"`
Expected: FAIL com `SCENARIOS[scenario] is not a function` ou falta de `check.js`

- [ ] **Step 3: Implemente a coluna**

- **Quando ela aparece:** a campanha está ao vivo, não há replay, e a página mostra um teste (`test` não é `null` em `draw`). O teste tem avaliador quando
  `check.of != null`, ou `check.state` é `right` ou `wrong`, ou um registro `kind: "question"` tem `correct` diferente de `null`. Sem nenhum registro de questão com
  resposta, basta `step.questions.length > 0`.
- **A altura mínima** em tela larga é `404px`. O layout de duas colunas começa em 900 px, com 340 px para a coluna.
- **O resultado** usa `--ok` para "Right" e `--fail` para "Wrong". Os outros acertos da página continuam com `--right`.
- `#verdict-said`, com `aria-live="polite"`, só muda quando chega um resultado.
- A lista de ajuda ganha, depois de Answer: `<dt><i class="part check"></i>Check</dt><dd>A program runs the answer with the tests of the question. It is right only when it passes all of them.</dd>`

- [ ] **Step 4: Rode as suítes da página**

Run: `PYTEST tools/tests -k rig_live`
Expected: PASS. Os testes antigos que comparam as três etapas ganham `["later", "Check", ""]` quando a campanha deles está ao vivo e o teste tem avaliador.

- [ ] **Step 5: Commit** — `feat(rig-live): show the check of the answer in a column`

---

### Task 6: O ritmo do resultado

**Files:**
- Modify: `tools/scripts/rig-live/check.js`, `index.html` (`testAt`, `words`)
- Test: `tools/tests/test_rig_live_page.py`, `rig_live_page.js`

**Interfaces:**
- Produces: `verdict.hides(question: number) -> boolean`, que `testAt` usa para deixar um registro fora das contagens; `verdict.title`, uma frase ou `null`, que
  `words` usa no lugar de `asking(talk.now)`.

- [ ] **Step 1: Escreva os testes que falham**

O cenário `a_result_comes` começa com a questão 4 em resposta e 3 registros. Em um só `update`, ele envia o fim da resposta, `check` com `wrong`, `done` 33 e `of` 44, e o
registro da questão 4. Ele guarda a cada 0,25 s a coluna, `$('score')` e `$('say')`.

```python
def test_a_result_comes_after_its_tests(page):
    found = page("a_result_comes")
    counts = [int(s.split()[1]) for s in found["sentences"] if s.endswith("of 44")]
    assert not found["errors"] and counts == sorted(counts) and len(set(counts)) >= 3 and found["took"] <= 2
    assert found["words"] == ["Checking", "Wrong"]                       # each word one time, in this order
    assert found["titles"] == ["Checking the answer to question 4", "Question 4 is wrong"]
    assert set(found["scores_before"]) == {"3 of 6 questions answered: 1 right, 1 wrong, 1 not graded."}
    assert found["score_after"] == "4 of 6 questions answered: 1 right, 2 wrong, 1 not graded."


def test_a_result_that_was_there_does_not_play(page):
    found = page("a_result_that_was_there")
    assert found["first"] == ["Wrong", "Test 33 of 44 gave another output."]


def test_the_next_question_can_start_at_once(page):
    found = page("the_next_question_starts_at_once")  # its `start` comes in the same update as the result of question 4
    assert found["words"] == ["Checking", "Wrong"] and found["score_after"].startswith("4 of 6") and found["title"] == "Reading question 5"


def test_less_motion_shows_the_result_at_once(page):
    assert page("a_result_with_less_motion")["words"] == ["Wrong"]


def test_a_test_with_no_grade_says_so(page):
    found = page("a_test_with_no_grade")
    assert found["sub"].endswith("3 of 6 questions answered, 3 not graded.") and found["contents"] == "3 not graded"
```

- [ ] **Step 2: Rode e veja falhar**

Run: `PYTEST tools/tests/test_rig_live_page.py -k "result or question_can or no_grade"`
Expected: FAIL

- [ ] **Step 3: Implemente, a partir de `move()` do protótipo**

Os testes de um olhar entram em `EACH_S = 1` segundo, com pelo menos 8 testes por segundo. A contagem só começa depois das últimas palavras da resposta
(`talk.now.at` em `done` ou `failed`), ou quando `talk.now` já é de outra questão. Quando o resultado aparece, `drawn = {}` faz as contagens, a lista e a coluna mudarem no
mesmo quadro. `verdict.reset()` é chamado onde `talk.reset()` é.

- [ ] **Step 4: Rode e veja passar**

Run: `PYTEST tools/tests -k rig_live`
Expected: PASS

- [ ] **Step 5: Commit** — `feat(rig-live): bring the result in after its tests`

---

### Task 7: O mapa de erros, a coluna reduzida e a questão aberta

**Files:**
- Modify: `tools/scripts/rig-live/check.js`, `index.html` (`showTexts`, estilo)
- Test: `tools/tests/test_rig_live_page.py`, `rig_live_page.js`, `rig_live_dom.js`

**Interfaces:**
- Consumes: `check` de `/api/question` (Task 4); `words` e `facts` (Task 5); `hides` (Task 6).
- Produces: `verdict.block(check) -> Node`, que `showTexts` usa no lugar da linha "Grade" quando `data.check` não é `null`.

- [ ] **Step 1: Escreva os testes que falham**

```python
def test_the_map_of_errors(page):
    found = page("the_map_of_errors")  # 6 questions: right, wrong, not graded, no answer, the one of now, waiting
    assert found["marks"] == ["right", "wrong", "open", "none", "now", "wait"] and found["label"] == "1 right, 1 wrong, of 6 questions"
    assert found["tip"] == "2. Problem 2: wrong" and found["opened"] == 2
    assert found["checking"][4] == "now" and found["last"][4] == "wrong last"  # the mark waits for the result
    assert found["of_200"] == 200 and found["of_201"] is None
    assert (found["height_100"], found["height_200"]) == ("404px", "456px")  # 9 px and a gap of 4 px for each row after the fourth


def test_the_column_folds(page):
    found = page("the_column_folds")
    assert found["open"] == {"folded": False, "label": "Hide the details", "expanded": True, "kept": None}
    assert found["folded"] == {"folded": True, "label": "Show the details", "expanded": False, "kept": "folded"}
    assert found["sign"] == ["wrong", "4", "4. Problem 4: Wrong: test 33 of 44 gave another output"] and not found["after_the_sign"]["folded"]
    assert found["new_visit"]["folded"] and found["no_storage"] == [False, True, False] and not found["errors"]


def test_an_open_question_has_its_check(page):
    found = page("an_open_question_has_its_check")
    assert "Wrong: test 33 of 44 gave another output" in found["with"] and "&lt;b>1 &amp; 2" in found["with"] and "Grade" not in found["with"]
    assert "Grade: fail_test32:mismatch" in found["without"]
```

- [ ] **Step 2: Rode e veja falhar**

Run: `PYTEST tools/tests/test_rig_live_page.py -k "map or folds or open_question"`
Expected: FAIL

- [ ] **Step 3: Implemente**

- **O mapa:** 25 quadrados por fila, de 9 px, com 4 px entre eles. Um clique vale para o quadrado mais próximo. Sem mapa acima de 200 questões. A altura mínima da
  coluna é `404 + 13 * max(0, rows - 4)` px, aberta e reduzida.
- **A coluna reduzida:** 72 px a partir de 900 px, com o mapa em quatro colunas; uma linha abaixo de 900 px, sem o mapa. A escolha fica em `localStorage`, chave `check`, com
  `folded` ou `open`. Sem `localStorage`, ela vale para a visita.
- **O botão:** `#fold`, com `title`, `aria-label`, `aria-expanded` e `aria-controls="verdict-body"`. Na coluna reduzida, um clique no sinal também a abre.
- **A questão aberta** corta os textos em 12 linhas, e não em 3.

- [ ] **Step 4: Rode e veja passar**

Run: `PYTEST tools/tests -k rig_live`
Expected: PASS

- [ ] **Step 5: Commit** — `feat(rig-live): map the errors and let the column fold`

---

### Task 8: Os documentos

**Files:**
- Modify: `tools/scripts/rig-live/README.md`, `tools/bench/README.md`, `CLAUDE.md`

- [ ] **Step 1: `tools/scripts/rig-live/README.md`**

  - Na descrição da página, um item "**The check of the answer:**" depois de "**Live text:**": a coluna, o mapa, a forma reduzida, quando ela aparece e o que ela mostra quando faltam dados.
  - "Live text" passa a dizer quatro etapas. A tabela de arquivos e a de endereços ganham `check.js`.
  - O formato dos dados ganha `check` em `step`, a definição de `check` e de `reason`, e o campo de `/api/question`.
  - A seção das notas corrigidas diz quando o detalhe sai.

- [ ] **Step 2: `tools/bench/README.md` e `CLAUDE.md`**

  Em "The live text of the answers": o arquivo também tem a correção, e o registro sempre tem `grade_detail`, com ou sem `--live-text`. Cada braço de uma comparação
  usa a mesma versão do `bench2.py`. Em `CLAUDE.md`, a regra de `--live-text` cita a correção.

- [ ] **Step 3: Confira e faça o commit** — `docs(rig-live): describe the check of the answers`

Run: `python3 tools/ci/run_tests.py tools/tests tools/bench/tests`
Expected: as duas suítes passam

---

### Task 9: A prova, a conferência na tela e a entrega

**Files:** nenhum arquivo do repositório muda, salvo uma correção. Os scripts da prova ficam fora do repositório.

- [ ] **Step 1: Prove que as notas não mudam**

Extraia o runner antigo com `git archive origin/main tools/local-llm-bench-m4-32gb | tar -x -C <pasta temporária>`. Um script fora do repositório corrige as 100 respostas de
`bench/benchmark-standard-2026-12/results/flashnext-lcb-hard-r1.jsonl` três vezes, uma por processo: o `grade` antigo, o `after_answer` novo sem `LIVE_TEXT` e o novo com
`LIVE_TEXT`. As questões vêm de `lcb_regrade.load_questions`. Use `uv run --no-project --python 3.12 --with huggingface_hub` e `HF_HUB_OFFLINE=1`.

Expected: `correct` e `grade_reason` iguais nas 100 respostas das três vezes, depois de trocar `lcb_\w+\.py` por `lcb_X.py`. Repita três vezes um problema que
só difere por tempo limite, e relate as diferenças que sobrarem. No arquivo ao vivo, cada questão tem um `check` e um `verdict` igual ao `grade_detail`.

- [ ] **Step 2: Veja a página**

Sirva a página com uma campanha de teste que escreve o arquivo do texto ao vivo aos poucos, pelas classes `Campaign` e `Grading`. Confira a 390, 1.000 e 1.280 px, clara e escura, aberta e
reduzida, com cada um dos sete tipos de motivo.

Expected: nenhum erro no console, nenhuma rolagem horizontal, e 404 px de altura nas cenas do protótipo a 1.000 e 1.280 px.

- [ ] **Step 3: Rode as verificações**

Run: `task check`
Expected: as sete verificações passam

- [ ] **Step 4: Pergunte ao usuário antes de abrir o pull request**

O texto diz: um merge não muda o rig, e depois dele é preciso rodar `tools/scripts/rig-live/install.sh` no rig.

- [ ] **Step 5: Depois do merge, com o sim do usuário, teste no rig**

Veja `rig status` primeiro. Não use o rig durante a medição de outra campanha. O teste usa 3 questões do LiveCodeBench com `--live-text`, em uma pasta de teste.

Expected: a página mostra a correção do início ao fim. Meça o tempo entre as linhas `end` e `verdict`, e compare com a estimativa de 2 a 4 s.
