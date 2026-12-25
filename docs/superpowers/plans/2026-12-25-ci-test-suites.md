# CI Test Suites Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rodar as 33 suítes de teste do repo em cada PR e corrigir a regressão `test_effort_rejects_high`.

**Architecture:** `tools/ci/run_tests.py` acha as suítes pelo `git ls-files` e roda cada uma em um processo próprio, porque os `conftest.py` das campanhas têm nomes de módulo iguais. O marcador `rig` separa os testes que exigem pesos ou programas do rig. `.github/workflows/tests.yml` chama o script em `macos-latest`.

**Tech Stack:** Python 3.12 com `uv run`, pytest, GitHub Actions.

**Spec:** [docs/superpowers/specs/2026-12-25-repo-health-design.md](../specs/2026-12-25-repo-health-design.md), etapa 1.

## Global Constraints

- Código, comentários, mensagens de erro e commits em inglês. Commits na forma `<type>(<scope>): <summary>`.
- Python **3.12** nos testes. No 3.14, `test_strict_grade_fails_without_typing_import` falha, porque as anotações deixam de ser avaliadas (PEP 649).
- Dependências dos testes: `pytest`, `pyyaml`, `numpy`, `jinja2`.
- Nenhum teste do CI usa o rig, os pesos ou os arquivos `*_live.py`.
- `run-candidate.sh` não muda. Ele é usado por 25 campanhas, e o NemoChonk precisa do esforço `high`.
- O workflow não tem filtro de caminho, porque será um check obrigatório.
- O trabalho parte de `origin/main`, em um worktree próprio **dentro da pasta do usuário**. Em `/tmp`, três testes de sandbox falham: o perfil só bloqueia caminhos em `/Users`.

## Review Focus

1. **Campanha nova com `tests/`.** A suíte entra no CI sem editar nenhuma lista. Teste na Task 3.
2. **Suíte que falha no meio da fila.** As outras rodam até o fim, a saída da que falhou aparece e o código de saída é 1. Teste na Task 3.
3. **Suíte travada.** O limite de tempo encerra a suíte e conta como falha, com o nome dela. Teste na Task 3.
4. **Suíte só com testes `rig`.** O pytest sai com 5, e isso conta como sucesso. Uma suíte que não coleta teste nenhum também sai com 5, e isso conta como falha. Teste na Task 3.
5. **Saída gravada em outra máquina.** Os arquivos esperados funcionam com qualquer pasta de usuário e qualquer local do clone. Teste na Task 2.

## Arquivos

| Arquivo | Papel |
|---|---|
| `bench/qwen38-27b-next-steps-2026-10/scripts/run-arm.sh` | Recusa `high`, que a campanha do 27B não aceita |
| 8 arquivos `tests/fixtures/print-*.txt` | Trocam caminhos fixos por `<REPO>` e `<HOME>` |
| `pytest.ini` (novo, na raiz) | Registra o marcador `rig` e o exclui por padrão |
| `tools/ci/run_tests.py` (novo) | Acha e roda as suítes |
| `tools/ci/tests/test_run_tests.py` (novo) | Testes do script |
| `.github/workflows/tests.yml` (novo) | Roda o script em cada PR |
| `README.md` | Seção "Running the tests" |

---

### Task 1: Recusar o esforço `high` na campanha do 27B

**Files:**
- Modify: `bench/qwen38-27b-next-steps-2026-10/scripts/run-arm.sh:4-5`
- Test: `bench/qwen38-27b-next-steps-2026-10/tests/test_harness_fixes.py` (já existe, não muda)

**Interfaces:**
- Consumes: nada.
- Produces: `run-arm.sh` sai com 64 e cita `FLASHNEXT_EFFORT` no stderr quando o valor não é `xhigh`, `medium` ou `low`.

- [ ] **Step 1: Confirmar que o teste existente falha**

```bash
uv run --no-project --python 3.12 --with pytest pytest bench/qwen38-27b-next-steps-2026-10/tests/test_harness_fixes.py -q
```

Expected: FAIL em `test_effort_rejects_high` com `assert 0 == 64`.

- [ ] **Step 2: Acrescentar a checagem em `run-arm.sh`, antes do `export`**

```bash
# run-candidate.sh also accepts `high` (NemoChonk); no arm of this campaign has that level.
case "${FLASHNEXT_EFFORT:-xhigh}" in
  xhigh|medium|low) ;;
  *) echo "run-arm: FLASHNEXT_EFFORT must be xhigh, medium or low: $FLASHNEXT_EFFORT" >&2; exit 64 ;;
esac
```

- [ ] **Step 3: Rodar a suíte inteira da campanha**

Run: `uv run --no-project --python 3.12 --with pytest --with pyyaml --with numpy --with jinja2 pytest bench/qwen38-27b-next-steps-2026-10/tests -q`
Expected: 123 passed, 1 skipped (o ignorado exige um programa do rig).

- [ ] **Step 4: Commit**

```bash
git add bench/qwen38-27b-next-steps-2026-10/scripts/run-arm.sh
git commit -m "fix(qwen38-27b): refuse the high effort that the shared driver now accepts"
```

### Task 2: Testes independentes da máquina

**Files:**
- Create: `pytest.ini`
- Modify: `bench/splash161-2026-11/tests/fixtures/print-*.txt` (4), `bench/swift-uncensored-2026-11/tests/fixtures/print-*.txt` (3), `bench/stack-updates-2026-12/tests/fixtures/print-before.txt`
- Modify: `bench/splash161-2026-11/tests/test_arms.py`, `bench/swift-uncensored-2026-11/tests/test_arms.py:8-10`, `bench/stack-updates-2026-12/tests/su_helpers.py`
- Modify: `bench/splash16-2026-11/tests/test_soak.py`
- Modify: `bench/engine-updates-2026-10/tests/test_arms.py`, `bench/engine-updates-2026-10/tests/test_band.py`, `bench/swift15-flashnext-2026-10/tests/test_arm_w1.py`, `bench/swift15-flashnext-2026-10/tests/test_tbench_script.py`

**Interfaces:**
- Consumes: nada.
- Produces: marcador `rig`. `pytest <suite>` exclui os testes `rig`; `pytest <suite> -m rig` roda só eles.

- [ ] **Step 1: Mostrar a dependência da máquina**

Run: `HOME="$(mktemp -d)" UV_CACHE_DIR="$(uv cache dir)" uv run --no-project --python 3.12 --with pytest pytest bench/splash161-2026-11/tests bench/swift-uncensored-2026-11/tests -q --import-mode=importlib`

Se os dois `conftest.py` colidirem, rode uma suíte por vez. Expected: 4 falhas em cada suíte, com `/Users/vitor` na diferença. Se o `uv` for um atalho do mise, use o binário real (`mise which uv`).

- [ ] **Step 2: Trocar os caminhos das 8 fixtures**

```bash
git grep -lz '/Users/vitor' -- 'bench/*/tests/fixtures/print-*.txt' | xargs -0 perl -pi -e \
  's#/Users/vitor/LocalProjects/macstudio-local-llm#<REPO>#g; s#/Users/vitor#<HOME>#g'
```

- [ ] **Step 3: Preencher `<REPO>` e `<HOME>` nos três leitores**

Cada leitor troca `<REPO>` pela raiz deste checkout e `<HOME>` por `str(Path.home())`:
- `splash161`: na leitura de `want`, em `test_old_k2c_commands_stay_the_same`.
- `swift-uncensored`: em `fixture(name)`, que já troca `<REPO>`.
- `stack-updates`: em `print_sections(path)`. A troca de `/Users/vitor/...` sai, e o texto da docstring acompanha.

- [ ] **Step 4: Dar folga ao teste de tempo do `splash16`**

Com a máquina ocupada, só um par cabe nos 3 s atuais. Nos dois testes de `test_soak.py`, usar `"0.002"` horas (7 s). No primeiro, aceitar `in range(2, 9)` pares.

- [ ] **Step 5: Criar `pytest.ini` na raiz**

```ini
[pytest]
markers =
    rig: needs the weights or the engines of the rig (run on the rig with -m rig)
addopts = -m "not rig"
```

- [ ] **Step 6: Marcar 30 testes com `@pytest.mark.rig`**

- `engine-updates-2026-10/tests/test_arms.py` (26; importar `pytest`): `test_etapa_f_diagnostic_arms_keep_one_token_prime`, `test_g_knobs_do_not_leak`, `test_inherited_fix_knobs_do_not_leak_into_original_arms`, `test_inherited_mtplx_limit_does_not_leak_into_default_arms`, `test_inherited_qsa_prefill_does_not_leak`, `test_m1_is_mtplx_2122_flashnext_pack`, `test_m1b_sets_memory_limit`, `test_m1h_probe_sends_mtplx_session_header`, `test_m1hp_combines_header_and_prime64`, `test_m1p_primes_with_64_tokens_only`, `test_m1q_sets_paged_kv_q8`, `test_m1s_arms_sparse_qsa_prefill_only`, `test_m1t_disables_session_pin_ttl`, `test_m1th_combines_both_knobs`, `test_m1v_runs_vendor_default_command`, `test_m1x_sets_memory_limit_max`, `test_m1xq_combines_memory_max_and_kv_q8`, `test_m27_uses_new_pack_and_mtplx_2122`, `test_m27f_takes_knob_from_env`, `test_mtplx_runtime_arms_prime_with_64_tokens`, `test_non_mtplx_arms_keep_default_prime`, `test_old_candidates_unchanged`, `test_s27_ignores_inherited_rungs`, `test_s27_is_dspark_0203_dflash2`, `test_s27g_disables_memory_guard`, `test_s27r_snapshots_recurrent_state_every_1024_tokens`
- `engine-updates-2026-10/tests/test_band.py` (1): `test_run_arm_names_by_tag`
- `swift15-flashnext-2026-10/tests/test_arm_w1.py` (1): `test_early_exit_on_busy_port_spares_foreign_server`
- `swift15-flashnext-2026-10/tests/test_tbench_script.py` (2): `test_busy_port_refuses_before_starting_anything`, `test_free_port_and_weights_pass_preflight`

Os outros 18 testes de `test_arms.py` continuam no CI. Eles passam sem o rig.

- [ ] **Step 7: Rodar as seis suítes, uma por processo**

```bash
printf 'bench/%s/tests\n' splash161-2026-11 swift-uncensored-2026-11 stack-updates-2026-12 splash16-2026-11 \
  engine-updates-2026-10 swift15-flashnext-2026-10 | xargs -P 3 -n 1 \
  uv run --no-project --python 3.12 --with pytest --with pyyaml --with numpy --with jinja2 pytest -q
```

Expected: 25, 62, 51, 63, 41 (27 deselected) e 78 (3 deselected) passed. A suíte `engine-updates` exige o submódulo carregado: `git submodule update --init`.

- [ ] **Step 8: Commit**

```bash
git add pytest.ini bench
git commit -m "test(bench): mark the rig-only tests and drop machine paths from the fixtures"
```

### Task 3: `tools/ci/run_tests.py`

**Files:**
- Create: `tools/ci/run_tests.py`
- Test: `tools/ci/tests/test_run_tests.py`

**Interfaces:**
- Consumes: o `pytest.ini` da Task 2.
- Produces:
  - `discover(repo: Path) -> list[str]`: pastas `tests/` com `test_*.py` versionado, em ordem, relativas a `repo`. Exclui caminhos que contêm `/fixtures/` ou `/claude-tasks/`: são repositórios de exemplo com testes que falham de propósito.
  - `is_success(code: int, output: str) -> bool`
  - `run_suite(repo: Path, suite: str, timeout: float, base: list[str] = PYTEST) -> Result`, com `Result(suite: str, ok: bool, seconds: float, output: str)`. `base` permite trocar o comando nos testes.
  - CLI: `run_tests.py [--jobs N] [--timeout S] [--list] [suite ...]`. Padrões: 3 processos e 300 s por suíte. Sai com 0 ou 1.
- `PYTEST` é `uv run --no-project --python 3.12` com as quatro dependências e `pytest -q -rs -p no:cacheprovider --ignore-glob=*_live.py`.

- [ ] **Step 1: Escrever os testes**

```python
def git_repo(tmp_path, files):
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    return tmp_path


def test_discover_takes_new_suites_and_skips_sample_repos(tmp_path):
    repo = git_repo(tmp_path, {
        "bench/new-2027-01/tests/test_a.py": "",
        "tools/x/tests/test_b.py": "",
        "tools/x/tests/fixtures/repo/tests/test_c.py": "",
        "bench/c/scripts/claude-tasks/repo-a/tests/test_d.py": "",
        "bench/no-tests/tests/helper.py": ""})
    assert run_tests.discover(repo) == ["bench/new-2027-01/tests", "tools/x/tests"]


def test_exit_code_5_is_ok_only_when_tests_were_deselected():
    assert run_tests.is_success(0, "3 passed in 0.1s")
    assert run_tests.is_success(5, "2 deselected in 0.01s")
    assert not run_tests.is_success(5, "no tests ran in 0.01s")
    assert not run_tests.is_success(1, "1 failed, 2 passed in 0.1s")


def test_timeout_is_a_failure_with_the_suite_name(tmp_path):
    result = run_tests.run_suite(tmp_path, "slow/tests", 0.5, base=[sys.executable, "-c", "import time; time.sleep(30)"])
    assert not result.ok and result.seconds < 5
    assert "slow/tests" in result.output and "timed out" in result.output


def test_main_runs_every_suite_and_reports_the_failure(monkeypatch, capsys):
    ran = []
    def fake(repo, suite, timeout, base=None):
        ran.append(suite)
        return run_tests.Result(suite, suite != "b/tests", 0.1, f"output of {suite}")
    monkeypatch.setattr(run_tests, "run_suite", fake)
    assert run_tests.main(["--jobs", "1", "a/tests", "b/tests", "c/tests"]) == 1
    out = capsys.readouterr().out
    assert ran == ["a/tests", "b/tests", "c/tests"]
    assert "output of b/tests" in out and "output of a/tests" not in out
    assert run_tests.main(["--jobs", "1", "a/tests"]) == 0
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `uv run --no-project --python 3.12 --with pytest pytest tools/ci/tests -q`
Expected: erro de importação de `run_tests`.

- [ ] **Step 3: Implementar `tools/ci/run_tests.py`**

`subprocess.run(timeout=...)` só encerra o processo direto. Abrir a suíte com `start_new_session=True` e encerrar o grupo com `os.killpg`, porque `uv` cria processos filhos. Por suíte, imprimir uma linha com estado, segundos, nome e o resumo do pytest. A saída completa aparece só nas falhas.

- [ ] **Step 4: Rodar os testes**

Run: `uv run --no-project --python 3.12 --with pytest pytest tools/ci/tests -q`
Expected: 4 passed.

- [ ] **Step 5: Rodar todas as suítes**

Run: `python3 tools/ci/run_tests.py --jobs 4`
Expected: 34 suítes, nenhuma falha, saída 0. A mais lenta (`qwen4-vs-flashnext-2026-12`) leva cerca de 100 s neste Mac.

- [ ] **Step 6: Commit**

```bash
git add tools/ci
git commit -m "feat(ci): add a runner that finds and runs every test suite"
```

### Task 4: Workflow e documentação

**Files:**
- Create: `.github/workflows/tests.yml`
- Modify: `README.md` (seção nova depois de "Secret scanning")

**Interfaces:**
- Consumes: `python3 tools/ci/run_tests.py --jobs 3`.
- Produces: check chamado `tests`.

- [ ] **Step 1: Criar `.github/workflows/tests.yml`**

```yaml
name: tests
on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:
permissions:
  contents: read
concurrency:
  group: tests-${{ github.ref }}
  cancel-in-progress: true
jobs:
  tests:
    # The scripts under test use sandbox-exec and the BSD tools of macOS.
    runs-on: macos-latest
    timeout-minutes: 30
    env:
      # The sandbox tests let a session read only these directories of the user's home.
      UV_PYTHON_PREFERENCE: only-managed
      UV_PYTHON_INSTALL_DIR: /Users/runner/.local/share/uv/python
    steps:
      - uses: actions/checkout@v4
        with:
          submodules: true  # four test files import the graders; remove when the submodule is absorbed
      - uses: astral-sh/setup-uv@v6
        with:
          cache-local-path: /Users/runner/.cache/uv
      - run: python3 tools/ci/run_tests.py --jobs 3
```

- [ ] **Step 2: Acrescentar "Running the tests" ao `README.md`, em inglês**

Três fatos: `python3 tools/ci/run_tests.py` roda tudo; um caminho de suíte como argumento roda só ela; no rig, `pytest <suite> -m rig` roda os testes que o CI não roda.

- [ ] **Step 3: Commit, push e PR**

```bash
git add .github/workflows/tests.yml README.md
git commit -m "ci: run every test suite on each pull request"
git push -u origin ci/test-suites
gh pr create --base main --title "ci: run every test suite on each pull request"
```

O corpo do PR lista a regressão corrigida, os 30 testes `rig` e as causas que cada mudança remove.

- [ ] **Step 4: Conferir o check `tests` no PR**

Expected: verde. Confirmar no log que `bench/harness-delivery-2026-11/tests` **rodou** os testes de sandbox, sem ignorar. Uma falha que só aparece no CI é investigada pela causa. Não marcar o teste como `rig` só para o check passar.

### Task 5: Depois do merge

**Cada passo muda algo no GitHub. O dono aprova antes.**

- [ ] **Step 1: Provar que o CI pega a regressão**

Em um ramo `ci/probe-red`, reverter o commit da Task 1, fazer push e rodar `gh workflow run tests.yml --ref ci/probe-red`.
Expected: falha com `test_effort_rejects_high`. Depois, apagar o ramo.

- [ ] **Step 2: Proteger a `main`**

Criar um ruleset para a `main` que exige os checks `tests` e `gitleaks`. Não exigir revisão, porque o dono trabalha sozinho. Não exigir `campaigns` nem `reports`: eles têm filtro de caminho e travariam os outros PRs.

- [ ] **Step 3: Conferir**

Run: `gh api repos/snagnever/macstudio-local-llm/rules/branches/main --jq '.[].type'`
Expected: `required_status_checks`.
