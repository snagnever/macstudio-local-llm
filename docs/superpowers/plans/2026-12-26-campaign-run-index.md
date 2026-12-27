# Índice de execução das campanhas — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** toda campanha que usa `tools/bench/` escreve `logs/state.json`, que diz o que roda agora e onde está cada dado.

**Architecture:** um módulo novo, `tools/bench/state.py`, faz toda a escrita, com lock e troca atômica, e nunca lança exceção. O
`run_queue.py` escreve a fila, as fases e a atividade. O `with_server.py` escreve a etapa e os caminhos do passo. As sondas anunciam as
partes. Um ponteiro em `~/.local/state/rig-campaigns/` leva cada leitor ao `state.json`, em qualquer worktree.

**Tech Stack:** Python 3.9 do macOS, só biblioteca padrão; pytest.

**Spec:** [2026-12-26-campaign-live-view-design.md](../specs/2026-12-26-campaign-live-view-design.md), Parte 1. A Parte 2 (a página)
tem um plano próprio, depois deste PR.

## Global Constraints

- `python3` 3.9 e nenhuma dependência em `tools/bench/`. Use `from __future__ import annotations` e `Optional` fora de anotações.
- **Uma falha do índice nunca muda o código de saída, a ordem ou o fim de um passo.** Nenhuma exceção sai de `state.py`.
- O índice aponta e não copia medições. Caminhos relativos à campanha; horários em epoch, em segundos.
- O lock espera no máximo 1 s.
- O índice é escrito nas transições, não a cada amostra. A amostra só tenta de novo o que falhou.
- Os códigos de saída de `run_queue.py`, `with_server.py` e `rig_state.py` não mudam.
- A primeira amostra de memória continua antes do início do servidor: `tools/reports/memory_after_load.py` depende disso.
- Código, comentários, mensagens e commits em inglês.
- Nenhum teste escreve em `~/.local/state`: `BENCH_REGISTRY` aponta para o diretório temporário.
- Não editar scripts de campanhas. Não executar nada no rig.

Comando dos testes, chamado de `PYTEST` abaixo:

```bash
uv run --no-project --python 3.12 --with pytest --with pyyaml pytest -q -p no:cacheprovider
```

## Review Focus

1. **Um passo repetido.** A pessoa apaga `logs/done/<id>` e roda a fila de novo. O passo volta sem as partes, o fim e o código antigos (Task 3).
2. **A mesma campanha em dois worktrees.** O ponteiro leva à que começou por último, e o fim da outra não o troca (Task 1).
3. **Uma fila encerrada com `kill -9`.** O leitor a vê como morta, também quando outro processo reusou o pid (Task 1).
4. **Um locale diferente entre quem escreve e quem lê.** `pid_started` é igual com `LANG=pt_BR.UTF-8` e `LANG=C` (Task 1).
5. **Um `BENCH_STATE` de outra campanha no ambiente.** O `with_server.py` o ignora e se comporta como sem fila (Task 4).

## Arquivos

| Arquivo | Ação | Responsabilidade |
| --- | --- | --- |
| `tools/bench/state.py` | Create | Escrever e ler o índice e o ponteiro; comando `part` e `file` |
| `tools/bench/rig_state.py` | Modify | Dizer por que o guard recusa |
| `tools/bench/run_queue.py` | Modify | Linhas `#:`, fila, fases, atividade, ambiente do passo |
| `tools/bench/with_server.py` | Modify | Etapas, arquivos, `--parts`, `--sensors`, execução sem fila |
| `tools/bench/probe/cache_probe.py`, `tool_loop.py` | Modify | Anunciar as partes |
| `tools/scripts/rig.py` | Modify | Uma linha por campanha viva ou morta no `status` |
| `tools/bench/tests/test_state.py` | Create | Testes do módulo |
| `tools/bench/tests/conftest.py` e os testes atuais | Modify | `BENCH_REGISTRY`, casos novos |
| `tools/bench/README.md`, `AGENTS.md` | Modify | Como usar |

## Preparação

- [ ] Criar um worktree a partir de `origin/main`, ramo `feat/campaign-run-index` (superpowers:using-git-worktrees). O checkout principal
  tem mudanças de outra sessão em `Taskfile.yml`, `docs/rig-operations.md` e `tools/README.md`: não as levar.
- [ ] Mover para o worktree o spec, o mockup e este plano, e fazer o primeiro commit:
  `docs(specs): design the run index and the live page of the campaigns`.
- [ ] Rodar `PYTEST tools/bench/tests tools/tests/test_rig.py`. Esperado: tudo passa.

---

### Task 1: `state.py`, o módulo que escreve o índice

**Files:**
- Create: `tools/bench/state.py`, `tools/bench/tests/test_state.py`
- Modify: `tools/bench/tests/conftest.py` (`Rig.env`), `tools/bench/README.md` (tabela de scripts)

**Interfaces (Produces):**

```python
SCHEMA = 1
LOCK_WAIT_S = 1.0
KEEP = object()                                   # "do not change this field"; None is a value

def process_start(pid: int) -> Optional[str]      # `ps -o lstart= -p PID` com LC_ALL=C; None quando o processo não existe
def alive(state: dict) -> bool                    # activity não é stopped/done, e runner.pid existe com o mesmo pid_started
def registry() -> Path                            # $BENCH_REGISTRY ou ~/.local/state/rig-campaigns
def read_all() -> list[dict]                      # o state.json de cada ponteiro válido; ignora os outros

class State:
    def __init__(self, campaign: Path)            # .path = campaign/logs/state.json, .campaign resolvido; não cria nada
    def apply(self, change: Callable[[dict], None]) -> bool   # junta change às pendentes e tenta gravar todas, na ordem
    def flush(self) -> bool                       # tenta as pendentes; True quando não há nenhuma
    def start_runner(self, kind: str, file: Optional[str]) -> None    # runner novo com o pid atual; grava o ponteiro
    def may_run_alone(self) -> bool               # não há runner, ele terminou ou morreu
    def end_runner(self, kind: str, reason: Optional[str] = None) -> None   # "done" ou "stopped"; runner.ended, current = None
    def activity(self, kind: str, until: Optional[float] = None) -> None
    def step(self, step_id: str, **fields) -> None        # cria o passo quando falta; `files` se junta ao que existe
    def part(self, step_id: str, key: str, plan=KEEP, current=KEEP, done=KEEP) -> None

def from_env() -> Optional[tuple[State, str]]     # de BENCH_STATE e BENCH_STEP; None sem as duas
def announce(key: str, plan=KEEP, current=KEEP, done=KEEP) -> None    # part() do passo do ambiente; sem ambiente não faz nada
```

Um documento novo tem todas as chaves do exemplo do spec: `schema`, `campaign`, `title`, `updated`, `runner`, `activity`, `current`,
`phases`, `steps`. Um passo novo tem `id`, `phase`, `title`, `status: "pending"`, `stage`, `stage_since`, `started`, `ended`, `exit_code`,
`run`, `model_id`, `parts_total` (todos `None`), `parts: {}` e `files: {}`.

- [ ] **Step 1: isolar os testes.** Em `Rig.env()`, acrescentar `"BENCH_REGISTRY": str(self.tmp / "registry")`, e retirar `BENCH_STATE` e
  `BENCH_STEP` do ambiente herdado.

- [ ] **Step 2: escrever os testes que falham**, em `test_state.py`. A fixture `campaign` cria `tmp_path/"camp"` e define `BENCH_REGISTRY`
  com `monkeypatch`.

```python
def read(campaign): return json.loads((campaign / "logs/state.json").read_text())

def test_a_new_state_has_the_title_and_a_pointer(campaign):
    (campaign / "campaign.yaml").write_text("id: camp\ntitle: 'Splash: it''s | 1.9.2'\n")
    s = state.State(campaign); s.start_runner("queue", "scripts/q.txt")
    now = read(campaign)
    assert (now["schema"], now["campaign"], now["title"]) == (1, "camp", "Splash: it's | 1.9.2")
    assert now["runner"]["pid"] == os.getpid() and now["runner"]["ended"] is None and state.alive(now)
    pointer = json.loads((state.registry() / "camp.json").read_text())
    assert pointer["state"] == str((campaign / "logs/state.json").resolve()) and pointer["schema"] == 1

def test_no_manifest_gives_the_id_as_title(campaign):
    state.State(campaign).activity("check")
    assert read(campaign)["title"] == "camp"

def test_two_processes_lose_no_change(campaign):
    code = "import sys, state, pathlib\ns = state.State(pathlib.Path(sys.argv[1]))\nfor i in range(50): s.step(f'{sys.argv[2]}{i}')"
    jobs = [subprocess.Popen([sys.executable, "-c", code, str(campaign), n], cwd=TOOLS) for n in "ab"]
    assert [j.wait(60) for j in jobs] == [0, 0]
    assert len(read(campaign)["steps"]) == 100

def test_a_lock_that_is_held_delays_the_change_and_loses_nothing(campaign, monkeypatch):
    monkeypatch.setattr(state, "LOCK_WAIT_S", 0.1)
    s = state.State(campaign); s.step("a")
    with (campaign / "logs/state.lock").open("w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        started = time.monotonic()
        assert s.apply(lambda d: d.update(current="a")) is False and time.monotonic() - started < 1
    assert s.flush() and read(campaign)["current"] == "a"

def test_a_folder_that_refuses_writes_raises_nothing(campaign, monkeypatch, capsys):
    monkeypatch.setattr(state.os, "replace", lambda *a: (_ for _ in ()).throw(OSError("read-only")))
    assert state.State(campaign).apply(lambda d: None) is False
    assert "read-only" in capsys.readouterr().err

def test_a_change_that_fails_does_not_block_the_next_ones(campaign):
    s = state.State(campaign)
    s.apply(lambda d: d["no such key"]["x"])
    s.step("a")
    assert [x["id"] for x in read(campaign)["steps"]] == ["a"]

def test_a_broken_file_is_kept_aside(campaign):
    s = state.State(campaign); s.start_runner("queue", "q.txt")
    s.path.write_text("{cut")
    s.step("a")
    assert read(campaign)["runner"]["file"] == "q.txt"            # the runner writes its start again
    assert len(list((campaign / "logs").glob("state.json.bad-*"))) == 1

def test_a_dead_runner(campaign):
    s = state.State(campaign); s.start_runner("queue", "q.txt"); now = read(campaign)
    assert not state.alive({**now, "runner": {**now["runner"], "pid_started": "Mon Jan  1 00:00:00 2001"}})  # reused pid
    child = subprocess.Popen(["true"]); child.wait()
    assert not state.alive({**now, "runner": {**now["runner"], "pid": child.pid}})
    s.end_runner("stopped", "disk"); now = read(campaign)
    assert not state.alive(now) and now["activity"]["reason"] == "disk" and now["runner"]["ended"]

def test_the_start_time_does_not_depend_on_the_language(monkeypatch):
    monkeypatch.setenv("LANG", "pt_BR.UTF-8"); monkeypatch.setenv("LC_ALL", "pt_BR.UTF-8"); one = state.process_start(os.getpid())
    monkeypatch.setenv("LC_ALL", "C"); assert one == state.process_start(os.getpid()) != None

def test_the_pointer_goes_to_the_worktree_that_started_last(tmp_path, campaign):
    other = tmp_path / "other/camp"; other.mkdir(parents=True)
    old, new = state.State(campaign), state.State(other)
    old.start_runner("queue", "q.txt"); new.start_runner("queue", "q.txt"); old.end_runner("done")
    assert json.loads((state.registry() / "camp.json").read_text())["state"].startswith(str(other.resolve()))

def test_read_all_skips_what_it_cannot_read(campaign):
    state.State(campaign).start_runner("queue", "q.txt")
    (state.registry() / "gone.json").write_text('{"schema": 1, "campaign": "gone", "state": "/no/such/file"}')
    (state.registry() / "cut.json").write_text("{")
    assert [s["campaign"] for s in state.read_all()] == ["camp"]

def test_the_command(campaign):
    s = state.State(campaign); s.step("p-a")
    env = {**os.environ, "BENCH_STATE": str(s.path), "BENCH_STEP": "p-a"}
    run = lambda *a, env=env: subprocess.run([sys.executable, str(TOOLS / "state.py"), *a], env=env, cwd=campaign).returncode
    assert run("part", "--key", "s1", "--plan", "cold,append", "--current", "append", "--done", "1") == 0
    assert run("file", "--key", "requests", "results/x.jsonl") == 0
    assert run("part", "--key", "s2", "--current", "") == 0        # an empty value ends the current part
    assert read(campaign)["steps"][0]["parts"].pop("s2") == {"plan": [], "done": 0, "current": None}
    step = read(campaign)["steps"][0]
    assert step["parts"]["s1"] == {"plan": ["cold", "append"], "done": 1, "current": "append"}
    assert step["files"] == {"requests": "results/x.jsonl"}
    assert run("file", "--key", "x", "/etc/hosts") == 64           # outside the campaign
    plain = {k: v for k, v in os.environ.items() if not k.startswith("BENCH_")}
    assert run("part", "--key", "s1", env=plain) == 0              # no campaign: nothing to do
```

- [ ] **Step 3: rodar.** `PYTEST tools/bench/tests/test_state.py`. Esperado: falha com `No module named 'state'`.

- [ ] **Step 4: implementar `state.py`.** Decisões que os testes não fixam:
  - Ordem de uma gravação: `mkdir logs`, abrir `logs/state.lock`, `flock(LOCK_EX | LOCK_NB)` a cada 20 ms até `LOCK_WAIT_S`, ler, aplicar as
    pendentes, atualizar `updated`, escrever `state.json.<pid>.part`, `os.replace`. As pendentes só saem da lista depois do `replace`.
  - Uma mudança que lança exceção é descartada, com uma linha em `stderr`. Só um problema de arquivo ou de lock mantém as pendentes.
  - `start_runner` guarda a própria mudança. Quando o arquivo é novo ou ilegível, `apply` a aplica antes das outras.
  - `end_runner`, `activity` e `current` não mudam nada quando `runner.pid` é de outro processo.
  - O título vem de `^title:\s*(.+)$` em `campaign.yaml`. Aspas simples externas: retirar e trocar `''` por `'`. Aspas duplas externas:
    `json.loads`. Um valor que começa com `>` ou `|`, ou um erro, dá o id.
  - O ponteiro usa a mesma escrita atômica e só é gravado em `start_runner`.

- [ ] **Step 5: rodar os testes.** Mesmo comando. Esperado: todos passam. Depois `/usr/bin/python3 tools/bench/state.py --help` no Mac
  (Python 3.9). Esperado: a ajuda, com saída 0.

- [ ] **Step 6: README e commit.** Acrescentar `state.py` à tabela de scripts de `tools/bench/README.md`. Rodar
  `PYTEST tools/tests/test_tools_readme.py`. Commit: `feat(bench): add the module that writes the run index`.

---

### Task 2: o motivo de cada recusa do rig

**Files:** Modify `tools/bench/rig_state.py:123-137`; Test `tools/bench/tests/test_rig_state.py`

**Interfaces (Produces):** `guard_reasons(state: Path, disk_min: float, swap_max: float, wired_max: float) -> list[str]`, com os valores
`"disk"`, `"swap"`, `"wired"`, nessa ordem. Ela imprime as mesmas linhas de hoje. `guard()` a chama e mantém a assinatura e os códigos.

- [ ] **Step 1: teste que falha.**

```python
def test_guard_names_each_reason(rig, tmp_path, monkeypatch):
    for k, v in rig.env().items(): monkeypatch.setenv(k, v)
    logs = tmp_path / "logs"
    assert rig_state.guard_reasons(logs, 0, 2, 118) == []
    rig.set(swap_mb=3000, wired_gb=119)
    assert rig_state.guard_reasons(logs, 10**9, 2, 118) == ["disk", "swap", "wired"]
```

- [ ] **Step 2:** rodar o teste. Esperado: falha com `no attribute 'guard_reasons'`.
- [ ] **Step 3:** mover o corpo de `guard()` para `guard_reasons()`.
- [ ] **Step 4:** `PYTEST tools/bench/tests/test_rig_state.py`. Esperado: todos passam, sem mudar os testes antigos.
- [ ] **Step 5:** commit `refactor(bench): let the guard name its reasons`.

---

### Task 3: a fila escreve fases, passos e atividade

**Files:** Modify `tools/bench/run_queue.py`; Test `tools/bench/tests/test_run_queue.py`

**Interfaces:**
- Consumes: `State`, `rig_state.guard_reasons`.
- Produces: `BENCH_STATE` (caminho absoluto) e `BENCH_STEP` (`<phase>-<id>`) no ambiente de cada linha.

```python
@dataclass
class Queue:
    lines: list[tuple[str, str, str]]     # (phase, step id, command), como hoje
    phase_titles: dict[str, str]
    step_titles: dict[str, str]           # por step id

def read_queue(path: Path) -> Queue
def why_not_start(args, logs: Path, new_phase: bool, state: State) -> Optional[str]   # troca may_start; None = pode começar
```

- [ ] **Step 1: testes que falham.** `index(rig)` lê `campaign/logs/state.json`.

```python
def test_titles(rig, queue):
    queue.run(["#: p1 | One session, 32K", "#: p1 a | First | start", "p1 a true", "p2 b exit 3"])
    now = index(rig)
    assert [(p["id"], p["title"]) for p in now["phases"]] == [("p1", "One session, 32K"), ("p2", None)]
    a, b = now["steps"]
    assert (a["id"], a["phase"], a["title"], a["status"], a["exit_code"]) == ("p1-a", "p1", "First | start", "ok", 0)
    assert (b["status"], b["exit_code"]) == ("failed", 3) and a["started"] <= a["ended"] <= b["started"]
    assert a["files"] == {"line_log": "logs/lines/p1-a.log"}
    assert now["activity"]["kind"] == "done" and now["current"] is None

@pytest.mark.parametrize("bad", ["#: p9 | No such phase", "#: p1 z | No such step", "#: p1 no bar", "#: p1 a b | Too many"])
def test_a_bad_title_is_refused(rig, queue, bad):
    for extra in ([], ["--dry-run"]):
        assert queue.run([bad, "p1 a true"], *extra).returncode == 65
    assert not list(rig.campaign.iterdir())

def test_the_line_knows_its_step(rig, queue):
    queue.run(['p1 a echo "$BENCH_STEP $BENCH_STATE"'])
    assert (queue.logs / "lines/p1-a.log").read_text().split() == ["p1-a", str((queue.logs / "state.json").resolve())]

def test_a_second_queue_keeps_the_steps_of_the_first(rig, queue):
    queue.run(["p1 a true"]); first = index(rig)["steps"][0]
    queue.run(["p2 b true"])
    assert index(rig)["steps"][0] == first and [s["id"] for s in index(rig)["steps"]] == ["p1-a", "p2-b"]

def test_a_finished_line_with_no_index_has_its_status_and_no_times(rig, queue):
    (queue.logs / "done").mkdir(parents=True); (queue.logs / "done/p1-a").write_text("4\n")
    queue.run(["p1 a true", "p1 b true"])
    a = index(rig)["steps"][0]
    assert (a["status"], a["exit_code"], a["started"], a["ended"]) == ("failed", 4, None, None)

def test_a_repeated_step_starts_clean(rig, queue):
    line = f'p1 a python3 "{TOOLS}/state.py" part --key old --done 1; exit 5'
    queue.run([line]); (queue.logs / "done/p1-a").unlink()
    queue.run(["p1 a true"])
    a = index(rig)["steps"][0]
    assert a["parts"] == {} and a["exit_code"] == 0 and a["status"] == "ok"

@pytest.mark.parametrize("rig_is, reason", [({"ports": [8588]}, "server_running"), ({"wired_gb": 119}, "wired")])
def test_the_reason_of_a_stop(rig, queue, rig_is, reason):
    rig.set(**rig_is); queue.run(["p1 a true"])
    now = index(rig)
    assert (now["activity"]["kind"], now["activity"]["reason"]) == ("stopped", reason) and now["steps"][0]["status"] == "pending"
```

  Acrescentar também:
  - a `test_stop_file`: `activity.reason == "stop_file"`;
  - a `test_a_signal_ends_the_line_and_runs_the_end_command`: passo `interrupted`, com `ended` e `exit_code` `None`, e motivo `signal`;
  - `test_a_hot_gpu_stops_the_queue` passa a usar `why_not_start` e espera `"idle_timeout"`; com `guard_reasons` que devolve `[]`, espera `None`;
  - `test_a_broken_index_changes_nothing`: com um **diretório** em `logs/state.json`, a fila termina com `QUEUE: done`, saída 0 e `queue.done()`
    correto;
  - `test_waiting_is_visible`: com `--idle-min 0.05`, ler o índice durante a espera e achar `cooldown`, com `until - since` entre 2 e 4 s.
    Com `--gap-s 2` e duas linhas, achar `gap` da mesma forma.

- [ ] **Step 2:** `PYTEST tools/bench/tests/test_run_queue.py`. Esperado: os testes novos falham.
- [ ] **Step 3: implementar.**
  - `#:` segue `^#:\s*(\S+)(?:\s+(\S+))?\s*\|\s*(\S.*?)\s*$`. Os títulos são conferidos depois da leitura do arquivo inteiro.
  - O `State` nasce depois do `--dry-run` e das conferências de uso. Uma única mudança registra fases e passos da fila: atualiza os que
    existem pelo id, acrescenta os outros e tira o status de `logs/done/`. Sem a marca, um passo `ok` ou `failed` volta a `pending`.
  - `runner.file` é o caminho relativo à campanha; se a fila está fora dela, só o nome do arquivo.
  - Atividades: `check` antes do teste de servidor; `cooldown` com `until = now + idle_min × 60`; `gap` com `until = now + gap_s`; `step`.
  - No início de um passo: recriar o passo com `id`, `phase` e `title`, e `status="running"`, `started`, `files.line_log`; `current` é o id.
  - No fim: `ok` ou `failed`, `exit_code`, `ended`, `stage=None`. Em um sinal: `interrupted`. A marca em `logs/done/` é escrita antes do índice.
  - O motivo de uma exceção inesperada é `error`. A fila encerra o `runner` antes do `--at-end`.
- [ ] **Step 4:** `PYTEST tools/bench/tests`. Esperado: todos passam.
- [ ] **Step 5:** commit `feat(bench): let the queue write the run index and read the titles of its phases`.

---

### Task 4: o `with_server.py` escreve a etapa e os arquivos

**Files:** Modify `tools/bench/with_server.py`; Test `tools/bench/tests/test_with_server.py`, `test_run_queue.py`

**Interfaces:**
- Consumes: `State`, `from_env`, `BENCH_STATE`, `BENCH_STEP`.
- Produces: opções `--parts N` (inteiro ≥ 1) e `--sensors`; `BENCH_STATE` e `BENCH_STEP` no ambiente de `--run` e `--ready-check`;
  `logs/<name>-sensors.jsonl` com `t`, `gpu_temp_c`, `gpu_power_w`, `gpu_use` (0 a 1).

- [ ] **Step 1: testes que falham.**

```python
def test_a_run_without_a_queue_is_its_own_runner(rig, port):
    see = 'python3 -c "import json, os; print(json.dumps(json.load(open(os.environ[\'BENCH_STATE\']))))" > during.json'
    assert rig.run(*args(rig, port, see, "--parts", 5, "--status-path", "/status")).returncode == 0
    during, after = json.loads((rig.campaign / "during.json").read_text()), index(rig)
    step = during["steps"][0]
    assert (step["id"], step["phase"], step["status"], step["stage"]) == ("a", None, "running", "measure")
    assert (step["run"], step["model_id"], step["parts_total"]) == ("a", "one", 5)
    assert step["files"] == {"records": "results/a.jsonl", "memory": "logs/a-mem.jsonl", "server_log": "logs/a-server.log",
                             "engine_status": "logs/a-status.jsonl"}
    assert during["runner"]["kind"] == "server" and during["runner"]["file"] is None and during["activity"]["kind"] == "step"
    done = after["steps"][0]
    assert (done["status"], done["exit_code"], done["stage"]) == ("ok", 0, None) and after["activity"]["kind"] == "done"

def test_a_failed_run_without_a_queue(rig, port):
    rig.run(*args(rig, port, "exit 7"))
    assert (index(rig)["steps"][0]["status"], index(rig)["steps"][0]["exit_code"]) == ("failed", 7)

def test_a_refused_start_writes_no_index(rig, port):
    rig.set(ports=[8586]); rig.run(*args(rig, port, "true"))
    assert not (rig.campaign / "logs").exists()

def test_the_state_of_another_campaign_is_ignored(rig, port, monkeypatch):
    other = rig.tmp / "other/logs/state.json"
    monkeypatch.setattr(rig, "env", lambda env=rig.env(): {**env, "BENCH_STATE": str(other), "BENCH_STEP": "x"})
    assert rig.run(*args(rig, port, "true")).returncode == 0
    assert not other.exists() and index(rig)["steps"][0]["id"] == "a"

def test_a_broken_index_does_not_change_the_run(rig, port):
    (rig.campaign / "logs/state.json").mkdir(parents=True)
    assert rig.run(*args(rig, port, WRITE)).returncode == 0
    assert rows(rig.campaign / "results/runs.jsonl")[0]["exit_code"] == 0

def test_sensors(rig, port):
    rig.command("macmon", 'echo \'{"temp": {"gpu_temp_avg": 41.5}, "gpu_power": 12.25, "gpu_usage": [900, 0.5]}\'; exec sleep 300')
    assert rig.run(*args(rig, port, "sleep 1", "--sensors")).returncode == 0
    (row,) = rows(rig.campaign / "logs/a-sensors.jsonl")
    assert (row["gpu_temp_c"], row["gpu_power_w"], row["gpu_use"]) == (41.5, 12.25, 0.5) and row["t"] > 1e9
    assert index(rig)["steps"][0]["files"]["sensors"] == "logs/a-sensors.jsonl"

def test_no_macmon_does_not_change_the_run(rig, port):
    rig.command("macmon", "exit 1")
    assert rig.run(*args(rig, port, "true", "--sensors")).returncode == 0
```

  Acrescentar também:
  - a `test_a_signal_stops_the_server_and_keeps_the_record`: passo `interrupted` e `activity` `stopped` com `signal`;
  - em `test_run_queue.py`, uma linha real de `with_server.py` dentro da fila: um só passo, `p1-a`, com `run == "a"` e o `runner` da fila;
  - no mesmo arquivo, um sinal só para o `with_server.py`: passo `failed` com 143, e a segunda linha da fila roda;
  - `with_server.py` sem fila quando o índice tem uma fila viva (o pid do teste): o `runner` não muda. Com a fila morta: ele assume.

- [ ] **Step 2:** `PYTEST tools/bench/tests/test_with_server.py`. Esperado: os testes novos falham.
- [ ] **Step 3: implementar.**
  - O índice começa depois de `check_version` e do teste de servidor em uso, antes de `wait_for_memory`. Uma recusa por memória (saída 75)
    acontece antes do `try` atual, mas também encerra o passo: `failed`, com o código, quando não há fila.
  - Dentro de uma fila quando `BENCH_STATE` é igual a `campaign/logs/state.json`, resolvido. Então ele escreve só `stage`, `stage_since`, `run`,
    `model_id`, `parts_total` e `files`. Sem fila, escreve também `status`, `started`, `ended`, `exit_code` e, se `may_run_alone()`, o `runner`.
  - Etapas, nesta ordem: `wait_memory`, `load`, `ready_check` (só com a opção), `measure`, `stop_server`, `None`.
  - A chamada do índice em `stop_server` fica depois da linha que ignora os sinais, e nunca antes de `stop_tree` poder rodar.
  - O `Sampler` chama `state.flush()` a cada amostra.
  - `--sensors` inicia `macmon pipe --interval 5000` (`MACMON_BIN` ou o `PATH`, como `gpu_temperature`) em sessão própria. Uma thread converte
    cada linha. O processo termina no `finally`. Uma falha gera uma linha no log e nada mais.
  - A docstring ganha as duas opções. Ela diz que `--sensors` fica desligado até o teste de interferência do spec.
- [ ] **Step 4:** `PYTEST tools/bench/tests`. Esperado: todos passam, também `test_usage_and_print`.
- [ ] **Step 5:** commit `feat(bench): let with_server write its stage and its files in the run index`.

---

### Task 5: as sondas anunciam as partes

**Files:** Modify `tools/bench/probe/cache_probe.py` (`main`), `tools/bench/probe/tool_loop.py` (`main`); Test `test_cache_probe.py`,
`test_tool_loop.py`

**Interfaces:** Consumes `state.announce`. A chave é `args.session_id`.

- [ ] **Step 1: testes que falham.** Nos dois arquivos, trocar `announce` por uma função que guarda as chamadas e rodar `main()` com as
  respostas falsas que os testes já usam.
  - `cache_probe`, com `--scenarios cold,append --repeat 1 --scenario-repeats append=2`: `plan == ["cold", "append", "append"]`; as chamadas
    seguintes são `current="cold", done=0`; `"append", 1`; `"append", 2`; e no fim `current=None, done=3`.
  - Uma conexão perdida no primeiro cenário termina com `current=None, done=1`.
  - `tool_loop`, com `--turns 2`: `plan == ["turn 1", "turn 2", "final"]`, com `done` de 0 a 3. Um turno errado termina com `current=None`.
  - `announce` sem ambiente: a sonda grava os mesmos registros de hoje e não cria `logs/state.json`.
- [ ] **Step 2:** `PYTEST tools/bench/tests/test_cache_probe.py tools/bench/tests/test_tool_loop.py`. Esperado: falham.
- [ ] **Step 3: implementar.**
  - As sondas estão em `probe/`, então acrescentam `tools/bench` ao fim de `sys.path` antes de importar `announce`.
  - O plano é anunciado **antes** da preparação dos prompts, para que ela apareça na página.
  - Para isso, `selected_scenarios` e `scenario_repeat_overrides` passam para antes de `build_fixture`.
  - Nenhuma chamada fica entre `wall_start` e `wall_end` de um registro.
- [ ] **Step 4:** `PYTEST tools/bench/tests`. Esperado: todos passam.
- [ ] **Step 5:** commit `feat(bench): let the probes announce their parts`.

---

### Task 6: documentação

**Files:** Modify `tools/bench/README.md`, `AGENTS.md`

- [ ] **Step 1: README.** Em "Write a campaign", item 3, o exemplo da fila ganha `#: e1 | Splash 1.8.2 against 1.9.2, 128K`. Uma frase diz
  que `#: <phase> <id> | <title>` dá título a um passo. O item 2 ganha `--parts`: o total de partes do passo, por exemplo 20 para 20 sessões.
- [ ] **Step 2: README.** "What a run records" ganha `logs/state.json`: o que é, que ele aponta e não copia medições, o ponteiro em
  `~/.local/state/rig-campaigns/`, os comandos `state.py part` e `state.py file`, e que uma falha dele não para nada.
- [ ] **Step 3: `AGENTS.md`** (`CLAUDE.md` é um link para ele). Em "Campaigns are self-contained", depois da regra de `tools/bench/`:

  > - **Give each phase of the queue a title** (`#: <phase> | <title>`), and keep the output paths of `with_server.py`. The run index,
  >   `logs/state.json`, then shows what the campaign does and where its data is, with no code of the campaign.

- [ ] **Step 4:** `PYTEST tools/bench/tests tools/tests/test_tools_readme.py`. Esperado: passam, inclusive o exemplo do README.
- [ ] **Step 5:** commit `docs(bench): describe the run index and the titles of the phases`.

---

### Task 7: `rig.py status` mostra as campanhas do índice

**Files:** Modify `tools/scripts/rig.py` (`status`); Test `tools/tests/test_rig.py`

O ramo `feat/rig-hold` muda a mesma função. Antes desta tarefa, trazer `origin/main`. Se ele ainda não entrou na `main`, fazer a tarefa
assim mesmo e resolver o conflito depois; as duas linhas são independentes.

**Interfaces:** Consumes `state.read_all()` e `state.alive()`.

- [ ] **Step 1: testes que falham.** A fixture define `BENCH_REGISTRY`. Com `state.read_all` trocado, conferir as linhas exatas:

```text
index       splash192-quick-2026-12: a128-s182-1, measure, 12 min
index       splash192-quick-2026-12: cooldown, 3 min
index       splash192-quick-2026-12: ended without closing, last change 23:10
```

  O tempo vem de `stage_since` em um passo e de `activity.since` nas outras atividades. Uma campanha `done` ou `stopped` não aparece. Um
  índice ilegível não muda o código de saída. `load` e `unload` continuam a recusar pelo `campaigns()` (`pgrep`), sem usar o índice.
- [ ] **Step 2:** `PYTEST tools/tests/test_rig.py`. Esperado: os novos falham.
- [ ] **Step 3:** implementar em `status()`, depois das linhas `campaign`.
- [ ] **Step 4:** mesmo comando. Esperado: todos passam.
- [ ] **Step 5:** commit `feat(rig): show the step and the stage of each campaign in status`.

---

### Task 8: conferência final

- [ ] **Step 1: uma campanha falsa de ponta a ponta no MacBook, com o Python 3.9.** Em um diretório temporário, com `BENCH_REGISTRY`
  temporário e os comandos falsos de `conftest.py`: uma fila com título, duas linhas de `with_server.py` e uma pausa de 5 s. Ler o
  `state.json` a cada segundo e mostrar a sequência de atividade e etapa. Esperado: `check`, `step` com cada etapa, `gap`, `step`, `done`.
- [ ] **Step 2: as cinco checagens de `tools/README.md`.** `python3 tools/ci/run_tests.py --changed origin/main`,
  `python3 tools/ci/self_contained.py`, `uv run tools/campaigns/build.py --check`, `uv run tools/reports/stack.py --check`,
  `uv run tools/reports/drivers.py --check`. Esperado: saída 0 em todas. O `build.py` não pode deixar arquivos para commit.
- [ ] **Step 3: PR**, só com o sim do usuário. A descrição diz que o merge não muda o rig, que campanhas em execução continuam com as
  ferramentas do próprio worktree, e que nenhum modelo real rodou com o índice: a primeira campanha nova confirma.
