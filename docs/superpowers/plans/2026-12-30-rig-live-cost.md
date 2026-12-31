# Custo na página ao vivo — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a página ao vivo mostra quanto custam 100 respostas certas de cada modelo, em eletricidade deste Mac e em preço de API.

**Architecture:** `tools/bench/` grava a potência do Mac inteiro e, no fim de cada teste, a energia de cada resposta. `reader.py` junta a
energia e o preço com data de `stacks.yaml` aos números que `usage()` já calcula. Um script novo, `cost.js`, guarda a tarifa e desenha as
peças de custo; `result.js` só o chama. O medidor é uma classe própria do serviço, `meter.py`, com o mesmo cálculo de energia.

**Tech Stack:** Python só com a biblioteca padrão (PyYAML no build); JavaScript sem build; pytest, com node para a página.

**Spec:** [2026-12-30-rig-live-cost-design.md](../specs/2026-12-30-rig-live-cost-design.md).
[Protótipo](../specs/2026-12-30-rig-live-cost-mockup.html): a aparência vem dele. Quando os dois discordam, vale o desenho.

## Global Constraints

- `with_server.py`, `energy.py`, `reader.py` e `meter.py` rodam no `python3` 3.9 do macOS, sem dependência.
- Nenhum processo novo roda durante um teste. Um erro no cálculo da energia escreve uma linha no log; ele não perde um registro e não muda
  o código de saída.
- Todo custo na página está em US$. Os registros e o serviço têm só Wh e o preço de API. A tarifa entra na conta só no navegador.
- Tarifa padrão: `0.13`. O repositório é público: não escreva a distribuidora, a cidade nem a tarifa com todas as casas.
- O custo é de 100 respostas certas: média por questão × questões ÷ respostas certas × 100.
- Um valor abaixo de US$ 0,10 tem dois algarismos significativos (`$0.068`). Os outros têm duas casas. Zero é `$0`.
- A página não nomeia o mais barato quando um dos lados é `similar` ou "at most".
- Todo texto entra na página como texto, nunca como HTML. Os textos da página estão nas tarefas, em inglês.
- Código, comentários e commits em inglês. Cada commit termina com `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Nada roda no rig sem o sim do usuário. Nenhuma instalação acontece com uma campanha em curso.

Comando dos testes, chamado de `PYTEST` abaixo:

```bash
uv run --no-project --python 3.12 --with pytest --with pyyaml --with numpy pytest -q -p no:cacheprovider
```

## Review Focus

1. **O `macmon` para no meio de um teste.** O medidor diz "Not measured" em 15 s, em vez de mostrar uma soma parada (Task 13).
2. **Dados novos chegam enquanto a pessoa digita a tarifa.** O texto e o foco ficam no campo (Task 9).
3. **Uma linha cortada ou o relógio que volta no arquivo de sensores.** O cálculo ignora a linha e continua (Task 2).
4. **O `campaigns.json` publicado é antigo e não tem `api` nem `energy`.** A página fica como hoje, sem erro (Tasks 5 e 6).
5. **Um modelo sem nenhuma resposta certa.** A página não mostra `Infinity` nem `NaN` em nenhuma das peças (Task 7).

## Decisões deste plano

O desenho deixa estes pontos para quem constrói:

- **A linha da energia aparece em todo teste de qualidade**, também quando nenhum modelo a tem. Ela diz "Not measured". A linha do preço
  aparece quando pelo menos um modelo tem preço, como as outras medidas.
- **Um preço parecido e máximo ao mesmo tempo** mostra as duas marcas: `at most ≈ $1.46`, e a razão diz "At most about".
- **O campo da tarifa aplica o valor com Enter ou quando perde o foco**, para `0.` não mostrar $0 por um instante.
- **Um modelo sem resposta certa** tem "No right answers" nas duas linhas de custo, e não entra nos outros quadros.
- **"without taxes" vem da nota do YAML.** A página recebe só um booleano. A nota tem R$, que não aparece na página.
- **O medidor sabe que é um teste de qualidade** pelas partes do índice: `answers` (bench2) e `scenarios` (tool-eval-bench).
- **A questão em andamento começa** no `start` do texto ao vivo. Sem ele, começa no fim da resposta anterior ou no início da etapa `measure`
  (`stage_since`). O tool-eval-bench conta desde essa etapa, alguns segundos antes do primeiro pedido.

## Arquivos

| Arquivo | Responsabilidade | Tasks |
|---|---|---|
| `tools/bench/energy.py` (novo) | a energia de um intervalo e de uma lista de registros | 2 |
| `tools/bench/with_server.py`, `run_queue.py` | gravar a potência, guardar as linhas e escrever `energy_wh` | 1, 3 |
| `tools/reports/stacks.yaml`, `tools/campaigns/technical.py` | os preços com data e a tarifa padrão, com a validação | 4, 8 |
| `tools/scripts/rig-live/catalog.py`, `reader.py` | o preço e a energia em `usage()`; a potência em `mac` | 5, 8 |
| `tools/scripts/rig-live/cost.js` (novo) | os valores em US$, a tarifa, os quadros de custo e o medidor | 6, 7, 9, 10, 11, 14 |
| `tools/scripts/rig-live/result.js`, `index.html` | as linhas da tabela, o quarto quadro, as chamadas e o estilo | 6, 7, 9, 10, 11, 14 |
| `tools/scripts/rig-live/meter.py` (novo) | a energia do teste que roda | 13 |
| `tools/scripts/rig-live/server.py`, `install.sh` | servir e instalar os arquivos novos | 6, 8, 13 |

As entregas do desenho são os quatro grupos abaixo, um branch e um pull request cada. Crie cada worktree a partir de `origin/main`
(`24f6b71a` ou mais nova; o `main` local está atrasado). O primeiro commit do primeiro grupo que começar leva o desenho, o protótipo e este plano.

---

# Entrega 1: sensores e energia (`feat/rig-energy`)

Antes de começar, leia o estado da sessão "Gráfico de memória fora do topo" e de `origin/main`. Se a guarda dos sensores daquele trabalho já
chegou, a Task 1 não muda `write_text("")`, e a Task 3 lê os arquivos que ele cria, com todas as partes do teste.

### Task 0: O sensor do rig mede o Mac inteiro

Esta tarefa precisa do rig livre e do sim do usuário. As Tasks 1 a 3 podem ser escritas antes dela; o pull request não sai sem ela.

**Files:**
- Modify: `tools/bench/README.md` (seção "Limits")

- [ ] **Step 1:** rode `rig status`. Pare se houver campanha, `hold` ou fila.
- [ ] **Step 2:** peça o sim do usuário para as duas leituras. A segunda precisa de um modelo carregado e de um pedido de 2 min a ele.
- [ ] **Step 3:** leia 2 min parado e 2 min com o modelo que escreve:

```bash
ssh vitor@mac-studio 'macmon pipe --interval 5000 --samples 24' > /tmp/macmon-idle.jsonl
```

- [ ] **Step 4:** compare a mediana de `sys_power − all_power` das duas leituras.

| Resultado | O que fazer |
|---|---|
| ≥ 3 W nas duas | O sensor serve. Vá ao Step 5 |
| < 3 W em uma | Peça ao usuário para atualizar o `macmon` (0.12.1 ou mais nova). Repita. Confira `gpu_power`, `gpu_usage`, `cpu_usage_pct` e `temp` |
| < 3 W na versão nova | Pare as entregas 1, 3 e 4 e avise o usuário. A entrega 2 continua |

- [ ] **Step 5:** escreva no README a versão do `macmon`, as quatro medianas, a data e o resultado. Commit: `docs(bench): record the check of the power sensor`.

### Task 1: A fila grava a potência e não apaga as linhas

**Files:**
- Modify: `tools/bench/with_server.py` (`class Sensors`), `tools/bench/run_queue.py:62`
- Test: `tools/bench/tests/test_with_server.py`, `tools/bench/tests/test_run_queue.py`

**Interfaces:**
- Produces: cada linha dos sensores ganha `sys_power_w: float | None` e `chip_power_w: float | None`. A constante
  `with_server.QUEUE_SENSORS = "logs/queue-sensors.jsonl"`; `run_queue.SENSORS` passa a usar esse valor.

- [ ] **Step 1: Escreva os testes que falham**

Em `test_sensors`, acrescente `"sys_power": 61.5, "all_power": 48.25` ao JSON do `macmon` falso, e a asserção:

```python
    assert (row["sys_power_w"], row["chip_power_w"]) == (61.5, 48.25)
```

Testes novos:

```python
@pytest.mark.parametrize("more, want", [('"sys_power": 61.5, "chip_power": 40.0, "all_power": 48.25', (61.5, 40.0)), ('"other": 1', (None, None))])
def test_the_power_of_the_whole_mac(rig, monkeypatch, more, want):
    rig.command("macmon", f"""echo '{{"temp": {{"gpu_temp_avg": 41.5}}, "gpu_power": 12.25, "gpu_usage": [900, 0.5], {more}}}'""")
    monkeypatch.setenv("MACMON_BIN", str(rig.bin / "macmon"))
    sensors = with_server.Sensors(rig.tmp / "s.jsonl")
    sensors.run()
    (row,) = rows(rig.tmp / "s.jsonl")
    assert (row["sys_power_w"], row["chip_power_w"]) == want and row["gpu_power_w"] == 12.25
```

```python
# test_run_queue.py
def test_a_new_queue_keeps_the_rows_of_the_earlier_one(rig, queue):
    rig.command("macmon", MACMON.format(rig.tmp))
    file = queue.logs / "queue-sensors.jsonl"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text('{"t": 1.0}\n')
    wait = f'for i in $(seq 300); do [ "$(wc -l < "{file}")" -lt 2 ] || exit 0; sleep 0.1; done; exit 1'
    assert queue.run([f"p1 a {wait}"], sensors=True).returncode == 0
    assert json.loads(file.read_text().splitlines()[0]) == {"t": 1.0}
```

- [ ] **Step 2:** rode `PYTEST tools/bench/tests/test_with_server.py tools/bench/tests/test_run_queue.py -k "sensors or power or earlier_one"`.
  Esperado: FAIL com `KeyError: 'sys_power_w'` e com a primeira linha perdida.
- [ ] **Step 3:** em `Sensors.run`, troque `write_text("")` por `touch()` e acrescente os dois campos com `now.get(...)`. `chip_power_w` vem de
  `chip_power`; sem ele, de `all_power`.
- [ ] **Step 4:** rode o mesmo comando. Esperado: PASS.
- [ ] **Step 5:** commit: `feat(bench): record the power of the whole Mac and keep the rows of each queue`.

### Task 2: A energia de um intervalo

**Files:**
- Create: `tools/bench/energy.py`
- Test: `tools/bench/tests/test_energy.py`

**Interfaces:**
- Consumes: as linhas da Task 1.
- Produces:
  - `row_of(row: dict) -> Optional[list]`: `[t, watts]`; `watts` é `None` em uma linha ruim; `None` sem `t`.
  - `read_rows(path: Path) -> list[list]`: em ordem de tempo. Uma linha que não é JSON, ou com `t` menor ou igual ao anterior, fica fora.
  - `energy(rows: list[list], start: float, end: Optional[float] = None) -> Optional[float]`: Wh. Sem `end`, vai até a última linha.
  - `of_records(records: list[dict], rows: list[list]) -> list[Optional[float]]`: um valor por registro, na mesma ordem.
  - `MAX_GAP_S = 15.0`, `HOLD_S = 10.0`, `COVERAGE = 0.9`.

- [ ] **Step 1: Escreva os testes que falham**

```python
def steady(*ranges, watts=60.0):
    return [[float(t), watts] for first, last in ranges for t in range(first, last + 1, 5)]


@pytest.mark.parametrize("rows, start, end, want", [
    (steady((0, 100)), 10, 70, 1.0),
    (steady((0, 100)), 11, 12.8, 0.03),                       # shorter than the time between two rows
    (steady((0, 100), (118, 203)), 0, 200, 60 * 200 / 3600),  # a hole of 18 s: 91%, scaled to all the time
    (steady((0, 100), (122, 207)), 0, 200, None),             # a hole of 22 s: 89%
    (steady((0, 100)), 90, 108, 0.3),                         # the last row holds for 10 s
    (steady((0, 100)), 100, 112, None),
    (steady((0, 100)), 10, None, 1.5),                        # it did not end
    (steady((0, 100)), 100, None, 0.0),
    (steady((0, 100), watts=None), 10, 70, None),
    ([], 10, 70, None), ([], 10, None, None)])
def test_the_energy_of_an_interval(rows, start, end, want):
    assert energy.energy(rows, start, end) == (want if want is None else pytest.approx(want))


@pytest.mark.parametrize("whole, chip, want", [(61.5, 48.0, 61.5), (48.0, 48.0, None), (0, 0, None), (None, 48.0, None), (61.5, None, None), ("61", 48.0, None)])
def test_a_row_that_does_not_measure_the_mac(whole, chip, want):
    assert energy.row_of({"t": 1.0, "sys_power_w": whole, "chip_power_w": chip}) == [1.0, want]


def test_the_rows_of_a_file(tmp_path):
    good, file = '{"t": %s, "sys_power_w": 60, "chip_power_w": 40}\n', tmp_path / "s.jsonl"
    file.write_text(good % 5 + "not json\n[1]\n" + '{"x": 1}\n' + good % 10 + good % 7 + good % 15 + '{"t": 20, "sys')
    assert energy.read_rows(file) == [[5, 60], [10, 60], [15, 60]]
    assert energy.read_rows(tmp_path / "gone.jsonl") == []


def test_records_that_ran_at_the_same_time_have_no_energy():
    at = lambda start, end: {"wall_start": start, "wall_end": end}
    records = [at(0, 60), at(60, 80), at(75, 90), {"note": 1}, at(90, 100)]  # the first two only touch
    assert energy.of_records(records, steady((-5, 100))) == [pytest.approx(1.0), None, None, None, pytest.approx(60 * 10 / 3600)]
```

- [ ] **Step 2:** rode `PYTEST tools/bench/tests/test_energy.py`. Esperado: FAIL com `No module named 'energy'`.
- [ ] **Step 3:** implemente. Uma linha cobre o tempo desde a anterior; um intervalo maior que `MAX_GAP_S` ou uma linha com `None` não cobre nada; a
  última linha, se for boa, cobre mais `HOLD_S` só quando há `end`. O resultado é a energia coberta ÷ a parte coberta. Ache a primeira linha com `bisect`: um arquivo
  tem dias de linhas.
- [ ] **Step 4:** rode o mesmo comando com `--python 3.12` e com `--python 3.9`. Esperado: PASS nos dois.
- [ ] **Step 5:** commit: `feat(bench): calculate the energy of an answer from the sensors`.

### Task 3: Cada registro tem a sua energia

**Files:**
- Modify: `tools/bench/with_server.py` (`attach`, `measure`), `tools/bench/README.md` ("What a run records", "The run index")
- Test: `tools/bench/tests/test_with_server.py`

**Interfaces:**
- Consumes: `energy.read_rows`, `energy.energy`, `energy.of_records`, `QUEUE_SENSORS`.
- Produces: `attach(out: Path, memory: dict, rows: Optional[list] = None) -> None`. `energy_wh: float | None` em cada registro com `wall_start` e
  `wall_end`. `energy_wh` e `power_mean_w` em cada linha de `results/runs.jsonl`.

- [ ] **Step 1: Escreva os testes que falham**

```python
def with_power(rig, port, watts=72.0):
    """A run whose command writes a record of 50 s, with the rows of a queue around it."""
    now, file = time.time(), rig.campaign / "logs/queue-sensors.jsonl"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("".join(json.dumps({"t": now + s, "sys_power_w": watts, "chip_power_w": 50.0}) + "\n" for s in range(-60, 65, 5)))
    record = json.dumps({"question_num": 1, "wall_start": now - 50, "wall_end": now})
    return args(rig, port, f"""printf '%s\\n' '{record}' '{{"note": 1}}' > "$OUT" """)


def test_a_record_has_its_energy(rig, port):
    assert rig.run(*with_power(rig, port)).returncode == 0
    first, second = rows(rig.campaign / "results/a.jsonl")
    assert first["energy_wh"] == pytest.approx(1.0) and "energy_wh" not in second and "ram_peak_gb" in second
    (run,) = rows(rig.campaign / "results/runs.jsonl")
    assert run["power_mean_w"] == pytest.approx(72.0) and run["energy_wh"] == pytest.approx(72 * (run["wall_end"] - run["wall_start"]) / 3600, rel=0.01)


def test_a_sensor_that_repeats_the_chip_gives_no_energy(rig, port):
    assert rig.run(*with_power(rig, port, watts=50.0)).returncode == 0
    (run,) = rows(rig.campaign / "results/runs.jsonl")
    assert rows(rig.campaign / "results/a.jsonl")[0]["energy_wh"] is run["energy_wh"] is run["power_mean_w"] is None


def test_an_error_in_the_energy_changes_nothing_else(rig, port, monkeypatch, capsys):
    command = with_power(rig, port)
    in_this_process(rig, monkeypatch)
    monkeypatch.setattr(with_server.energy, "read_rows", lambda path: 1 / 0)
    assert with_server.main(list(map(str, command))[1:]) == 0
    first, second = rows(rig.campaign / "results/a.jsonl")
    assert first["energy_wh"] is None and second["note"] == 1 and "no energy: " in capsys.readouterr().err
```

Acrescente um teste sem arquivo de sensores (`energy_wh` é `None` no registro e em `runs.jsonl`). Acrescente outro com um registro de uma fila anterior:
`wall_start` = agora − 3600, com linhas próprias no mesmo arquivo. Ele tem energia. Se `log` escreve no `stdout`, leia `.out`.

- [ ] **Step 2:** rode `PYTEST tools/bench/tests/test_with_server.py -k energy`. Esperado: FAIL com `KeyError: 'energy_wh'`.
- [ ] **Step 3:** implemente. As linhas vêm de `logs/<name>-sensors.jsonl` com `--sensors`; sem ele, de `QUEUE_SENSORS`, se existir. Leia o arquivo depois de
  `sensors.stop()`. Um `try/except Exception` envolve o cálculo e escreve `no energy: {error!r}`. Arredonde Wh a 5 casas e W a 1.
- [ ] **Step 4:** rode `PYTEST tools/bench/tests`. Esperado: PASS.
- [ ] **Step 5:** no README, explique os campos novos, que `energy_wh` inclui o Mac parado, que `runs.jsonl` inclui a carga do modelo, e que uma fila nova acrescenta
  linhas ao arquivo de sensores.
- [ ] **Step 6:** commit: `feat(bench): write the energy of each answer`. Rode as verificações de
  [tools/README.md](../../../tools/README.md#checks-before-a-pull-request) e peça o sim do usuário para o pull request.

---

# Entrega 2: preço de API (`feat/rig-live-api-price`)

Não depende da entrega 1 e pode andar ao mesmo tempo.

### Task 4: Os preços com data no catálogo

**Files:**
- Modify: `tools/reports/stacks.yaml` (comentário do topo e `catalog.models`), `tools/campaigns/technical.py`, `AGENTS.md`
- Test: `tools/campaigns/tests/test_build.py`

**Interfaces:**
- Produces: `technical["models"][slot]["api"]: list[dict]`, da linha mais antiga para a mais nova. Cada linha tem
  `as_of: str, provider: str, read: float, cached: float, write: float, similar: bool, name: str | None`. Sem preço, a lista é vazia.

- [ ] **Step 1: Escreva os testes que falham**

```python
def with_prices(tmp_path, *rows):
    make_repo(tmp_path)
    (tmp_path / "tools/reports").mkdir(parents=True)
    (tmp_path / "tools/reports/stacks.yaml").write_text(STACKS.replace("license: MIT", f"license: MIT, api: [{', '.join(rows)}]"))


NEW = '{as_of: "2027-02-01", provider: Lab, via: OpenRouter, id: a/m, read: 0.06, cached: 0.003, write: 0.36}'
OLD = '{as_of: "2026-12-30", provider: Lab, via: OpenRouter, id: a/n, read: 0.15, cached: 0.016, write: 0.47, similar: true, name: Other}'


def test_the_prices_of_a_slot_have_their_dates(tmp_path):
    with_prices(tmp_path, NEW, OLD)
    assert run(tmp_path) == 0
    assert json.loads(outputs(tmp_path)[0])["technical"]["models"]["fn-uncensored-concise"]["api"] == [
        {"as_of": "2026-12-30", "provider": "Lab", "read": 0.15, "cached": 0.016, "write": 0.47, "similar": True, "name": "Other"},
        {"as_of": "2027-02-01", "provider": "Lab", "read": 0.06, "cached": 0.003, "write": 0.36, "similar": False, "name": None}]


@pytest.mark.parametrize("row", [NEW.replace('as_of: "2027-02-01", ', ""), NEW.replace("2027-02-01", "soon"), NEW.replace("write: 0.36", "write: -1"),
                                 NEW.replace(", cached: 0.003", ""), NEW.replace("read: 0.06", "read: cheap"), NEW.replace("provider: Lab, ", ""),
                                 OLD.replace(", name: Other", "")])
def test_a_price_that_is_not_complete_fails_the_check(tmp_path, row):
    with_prices(tmp_path, row)
    with pytest.raises(ValueError, match="api of m"):
        run(tmp_path, "--check")
```

- [ ] **Step 2:** rode `PYTEST tools/campaigns/tests/test_build.py -k price`. Esperado: FAIL com `KeyError: 'api'`.
- [ ] **Step 3:** implemente `_prices(arch: str, model: dict) -> list[dict]` em `technical.py`. Aceite uma data do YAML sem aspas.
- [ ] **Step 4:** acrescente a `stacks.yaml`, todas com `as_of: "2026-12-30"` e `via: OpenRouter`:

| Entrada | `provider` | `id` | `read` | `cached` | `write` | Marca |
|---|---|---|---|---|---|---|
| `flashnext` | Alibaba | `qwen/qwen3.8-flash` | 0.15 | 0.016 | 0.47 | `similar: true, name: Qwen3.8 Flash` |
| `qwen4` | Alibaba | `qwen/qwen4-35b-a3b` | 0.06 | 0.003 | 0.36 | |
| `nemochonk` | Mistral | `mistralai/mistral-5-nano` | 0.042 | 0.005 | 0.12 | |

- [ ] **Step 5:** no comentário do topo e em `AGENTS.md` ("Official drivers", junto do parágrafo sobre `stacks.yaml`), escreva as regras: US$ por milhão de tokens; o provider é o
  fabricante, e sem ele "median of N providers"; um preço novo é uma linha nova, e uma linha publicada não muda; quando usar `similar`.
- [ ] **Step 6:** rode `PYTEST tools/campaigns/tests` e os `--check` de `build.py`, `stack.py` e `drivers.py`. Esperado: PASS e código 0.
- [ ] **Step 7:** commit: `feat(campaigns): publish the API price of each driver with its date`.

### Task 5: O preço de cada resposta no serviço

**Files:**
- Modify: `tools/scripts/rig-live/reader.py` (`used_by`, `RATES`, `usage`, `spent`, `points`, `columns`)
- Test: `tools/tests/test_rig_live_view.py`

**Interfaces:**
- Consumes: `catalog.technical["models"][model]` com `tune` e `api` (Task 4).
- Produces, em cada modelo de `usage[].models`:
  - `api: float | None`: US$ por questão, a média das rodadas nas questões comuns.
  - `price: {provider, as_of, name, mark: "similar" | "base" | None, at_most: bool} | None`.
  - `split: {"api": [right, wrong] | None}`: US$ somados nas questões comuns, com a média das rodadas. A soma dos dois é `api × common`.
  - `total_api: float | None`: US$ de todas as respostas.
  - `ratios["api_right"]`: `None` quando um dos dois lados é `similar` ou `at_most`.
  - cada linha de `points` passa a ser `[tokens, seconds, right, wh, usd]`; `wh` é `None` nesta entrega.
- Produces: `price_at(slot: dict, day: str) -> Optional[dict]`, a linha de `api` que vale em um dia.

- [ ] **Step 1: Escreva os testes que falham**

```python
PRICE = {"as_of": "2026-12-30", "provider": "Lab", "read": 0.1, "cached": 0.01, "write": 0.4, "similar": False, "name": None}


@pytest.fixture
def priced(campaign, monkeypatch):
    slots = {"swift": {"tune": "Base", "api": [PRICE]}, "qwen": {"tune": "Base", "api": [PRICE]}, "tuned": {"tune": "Swift 1.5 fine-tune", "api": [PRICE]},
             "near": {"tune": "Base", "api": [{**PRICE, "similar": True, "name": "Near 2"}]}, "free": {"tune": "Base", "api": []}}
    monkeypatch.setattr(reader.catalog, "technical", {"models": slots})
    return campaign


def test_the_api_price_counts_the_wrong_answers(priced):
    used(priced, "a1", "swift", {n: cost(100) for n in range(1, 11)})
    used(priced, "a2", "swift", {n: {**cost(100), "correct": n > 2} for n in range(1, 11)})
    used(priced, "b1", "qwen", {n: {**cost(100), "correct": n > 5} for n in range(1, 11)})
    swift, qwen = spent(priced)[0]["models"]
    one = (10 * 0.1 + 100 * 0.4) / 1e6
    assert swift["api"] == qwen["api"] == pytest.approx(one) and swift["total_api"] == pytest.approx(20 * one)
    assert swift["price"] == {"provider": "Lab", "as_of": "2026-12-30", "name": None, "mark": None, "at_most": False}
    assert swift["split"]["api"] == pytest.approx([9 * one, one]) and qwen["split"]["api"] == pytest.approx([5 * one, 5 * one])
    assert qwen["ratios"]["api_right"]["ratio"] == pytest.approx(9 / 5) and qwen["points"][0] == [100, 2, False, None, pytest.approx(one)]


def test_the_tokens_from_the_cache_have_their_price(priced):
    used(priced, "a1", "swift", {n: {**cost(100), "prompt_tokens": 1000, "cached_tokens": 900} for n in range(1, 11)})
    assert spent(priced)[0]["models"][0]["api"] == pytest.approx((100 * 0.1 + 900 * 0.01 + 100 * 0.4) / 1e6)


@pytest.mark.parametrize("model, mark", [("tuned", "base"), ("near", "similar")])
def test_a_price_of_other_weights_has_a_mark(priced, model, mark):
    used(priced, "a1", "swift", {n: cost(100) for n in range(1, 11)})
    used(priced, "b1", model, {n: cost(200) for n in range(1, 11)})
    other = spent(priced)[0]["models"][1]
    assert other["price"]["mark"] == mark and (other["ratios"]["api_right"] is None) == (mark == "similar")


def test_a_model_with_no_price(priced):
    used(priced, "a1", "free", {n: cost(100) for n in range(1, 11)})
    used(priced, "b1", "gone", {n: cost(100) for n in range(1, 11)})
    for m in spent(priced)[0]["models"]:
        assert m["api"] is m["price"] is m["split"]["api"] is m["total_api"] is None


@pytest.mark.parametrize("day, want", [("2026-12-01", 1), ("2027-01-10", 1), ("2027-02-01", 2), ("2027-03-01", 2)])
def test_a_new_price_does_not_change_an_old_result(day, want):
    slot = {"tune": "Base", "api": [{**PRICE, "read": 1}, {**PRICE, "as_of": "2027-02-01", "read": 2}]}
    assert reader.price_at(slot, day)["read"] == want
```

Mais três testes:

- registros `case_id` com `turns: 2`: sem `cached_tokens`, `at_most` é `True`, e `api_right` é `None`. Com `cached_tokens`, ou com `turns: 1`, `at_most` é `False`;
- uma nota em `results/regraded/` que troca uma resposta para certa move o custo dela de um lado para o outro em `split`;
- `catalog.technical = {}`: `usage` tem os mesmos números de hoje, com `api` e `price` em `None`.

Atualize as asserções exatas de `points` e de `ratios` nos testes atuais.

- [ ] **Step 2:** rode `PYTEST tools/tests/test_rig_live_view.py -k "price or cache or cost"`. Esperado: FAIL com `KeyError: 'api'`.
- [ ] **Step 3:** implemente. `used_by` ganha `cached`, `energy` (de `energy_wh`) e `bound` (um registro `case` sem `cached_tokens` e com `turns` diferente de 1).
  O preço entra depois do cache de `graded()`, porque o catálogo muda com o tempo. O dia é o do último `ended` ou `started` dos passos da campanha, no horário local.
  `split` casa cada resposta com a nota da mesma rodada; sem nota em uma questão comum, ele é `None`.
- [ ] **Step 4:** rode `PYTEST tools/tests/test_rig_live_view.py tools/tests/test_rig_live_reader.py`. Esperado: PASS.
- [ ] **Step 5:** commit: `feat(rig-live): calculate the API price of the answers`.

### Task 6: O preço na tabela e na análise técnica

**Files:**
- Create: `tools/scripts/rig-live/cost.js`
- Modify: `result.js` (`MEASURES`, `rowOf`, `cell`, `tile`, `totalsTable`, `method`), `index.html:734`, `server.py:14,56`, `install.sh:51`
- Test: `tools/tests/rig_live_page.js`, `test_rig_live_page.py`; as listas de arquivos em `test_rig_live_server.py:117`, `test_rig_live_visitors.py:70` e
  `test_rig_live_install.py:21`

**Interfaces:**
- Consumes: `api`, `price`, `total_api` (Task 5).
- Produces: `const cost = (() => …)()` em `cost.js`, carregado antes de `result.js`, com:
  - `dollars(usd: number) -> string`
  - `marked(usd: number, price: object) -> string`
  - `source(price: object) -> string`
  - `reference(a: price, b: price) -> boolean`
- Produces: `MEASURES.api_right`. `show` e `note` de cada medida recebem o modelo como segundo argumento.

- [ ] **Step 1: Escreva os testes que falham.** Em `rig_live_page.js`, inclua `cost.js` na lista `code`, devolva `cost` em `start()` e dê a `measuredCampaign()`, só no
  LiveCodeBench, `api: 0.0131028` e `api: 0.0148566`, e os preços Alibaba de 2026-12-30: `similar` com `name: 'Qwen3.8 Flash'` no primeiro e nenhuma marca no segundo. Cenário novo `the_words_of_a_cost`:

```js
  async the_words_of_a_cost() {
    const lab = {provider: 'Lab', as_of: '2026-12-30', name: null, mark: null, at_most: false}, near = {...lab, name: 'Near 2', mark: 'similar'};
    return shown({dollars: [0, 1.4e-7, 0.00041, 0.06799, 0.0996, 0.1, 1.464, 1234.5].map(cost.dollars),
      marked: [lab, near, {...lab, mark: 'base'}, {...lab, at_most: true}, {...near, at_most: true}].map(p => cost.marked(1.464, p)),
      source: [lab, near, {...lab, mark: 'base'}].map(cost.source), reference: [[lab, lab], [lab, {...lab, mark: 'base'}], [near, lab], [lab, {...lab, at_most: true}]].map(p => cost.reference(...p))});
  },
```

```python
def test_the_words_of_a_cost(page):
    found = page("the_words_of_a_cost")
    assert found["dollars"] == ["$0", "$0.00000014", "$0.00041", "$0.068", "$0.10", "$0.10", "$1.46", "$1,234.50"]
    assert found["marked"] == ["$1.46", "≈ $1.46", "≈ $1.46", "at most $1.46", "at most ≈ $1.46"]
    assert found["source"] == ["Lab, 2026-12-30", "Near 2, a similar model, Lab, 2026-12-30", "Price of the base model, Lab, 2026-12-30"]
    assert found["reference"] == [False, False, True, True]
```

  Em `HARD`, acrescente a última linha:

```python
        ["API price for 100 right answersalso counts the wrong answers", "≈ $1.46Qwen3.8 Flash, a similar model, Alibaba, 2026-12-30", "", "$2.25Alibaba, 2026-12-30", "Reference price only"],
```

  Teste também: com dois preços sem `similar` e `ratios.api_right` real, a linha diz `35% lesswith Flash-Next`; um modelo sem preço diz `No price`; sem preço nos dois,
  a linha não existe; `Totals` tem a coluna "API price"; `Method` tem "The API price is a reference from one provider and one date. It does not measure this Mac."
- [ ] **Step 2:** rode `PYTEST tools/tests/test_rig_live_page.py -k "cost or result"`. Esperado: FAIL com `cost.js` ausente.
- [ ] **Step 3:** implemente. A medida nova tem a palavra `less`: `leadOf` a escreve sempre em por cento, `1 − 1/most`. Com `reference()`, a coluna diz "Reference price only", sem barra e
  sem "with". `each()` já dá o valor de uma resposta; multiplique por 100. No gráfico dos intervalos, o nome é "API price for 100 right answers".
- [ ] **Step 4:** ponha `cost.js` em `SCRIPTS` e no comentário de `server.py`, na tag de `index.html`, em `SOURCES` de `install.sh` e nas três listas dos testes.
- [ ] **Step 5:** rode `PYTEST tools/tests -k rig_live`. Esperado: PASS.
- [ ] **Step 6:** commit: `feat(rig-live): show the API price of 100 right answers`.

### Task 7: O quarto quadro, a divisão do custo e o orçamento

**Files:**
- Modify: `tools/scripts/rig-live/cost.js`, `result.js` (`TILES`, `glance`, `closer`), `index.html` (`.tiles` na linha 132 e o estilo novo)
- Test: `tools/tests/rig_live_page.js`, `test_rig_live_page.py`

**Interfaces:**
- Consumes: `split`, `points`, `price` (Task 5); `dollars`, `marked`, `reference` (Task 6).
- Produces, em `cost`:
  - `kindOf(t) -> 'energy_right' | 'api_right' | null`: a medida do quarto quadro. Nesta entrega, só `api_right` ou `null`.
  - `split(t, names, pen) -> Node | null` e `budget(t, names, pen) -> Node | null`. `pen` é `{svg, canvas, gridLine, label, figure, legend, tip}`, de `result.js`.
  - Cada custo é `{key: 'energy' | 'api', name, of(m), at(point), show(value, m)}` em uma lista `kinds(t)`. A Task 10 acrescenta a eletricidade a essa lista.

- [ ] **Step 1: Escreva os testes que falham.** No fixture, o LiveCodeBench ganha `split: {api: [0.956504, 0.353776]}` e `split: {api: [0.98, 0.50566]}`, e `points` com o custo:
  `[[1000,10,true,null,.01],[2000,20,true,null,.02],[500,5,false,null,.005]]` e `[[4000,20,true,null,.03],[1500,15,false,null,.02],[800,4,false,null,.01]]`.

```python
def test_the_fourth_tile(page):
    found = page("the_cost_in_the_final_result")
    names = ["Flash-Next ", "Qwen4 "]
    assert found["tiles"][3] == ["API price for 100 right answers", "Reference price only", "", names, ["≈ $1.46", "$2.25"]]
    assert found["same_weights"] == ["API price for 100 right answers", "Flash-Next", "costs 35% less", names, ["$1.46", "$2.25"]]
    assert found["none"] == ["Quality", "Speed", "Time"] * 2  # no price in any test


def test_what_100_right_answers_cost(page):
    found = page("the_cost_in_the_final_result")
    assert found["figures"][0] == "What 100 right answers cost" and found["halves"] == ["The same tokens from a provider"]
    assert found["bills"] == [["≈ $1.46", "27% went to wrong answers"], ["$2.25", "34% went to wrong answers"]]
    assert found["parts"][0] == "$1.07 in right answers and $0.40 in wrong answers"


def test_right_answers_for_a_budget(page):
    found = page("the_cost_in_the_final_result")
    assert found["figures"][2:4] == ["Right answers with a time limit", "Right answers for a budget"] and found["buttons"] == []
    assert found["budget"]["start"] == ["$0.030", "2", "1"]
    assert found["budget"]["at_40"] == ["$0.024", "1", "0"] and found["budget"]["at_100"] == ["$0.060", "2", "1"]
    assert "≈ The price of Flash-Next is the one of a similar model, Qwen3.8 Flash." in found["budget"]["text"] and "This is round 1." in found["budget"]["text"]
```

  Confira que o segundo cenário cobre: um preço "at most" (nenhum dos dois quadros), uma questão com `usd` nulo em um modelo (só o orçamento some), nenhuma resposta certa em um modelo
  (`"NaN" not in text and "Infinity" not in text`, e a tabela diz "No right answers" nesse lado) e uma nova chegada de dados, que mantém o valor do orçamento.
- [ ] **Step 2:** rode `PYTEST tools/tests/test_rig_live_page.py -k "tile or cost or budget"`. Esperado: FAIL.
- [ ] **Step 3:** implemente o quadro do resumo. Ele vem depois de "Time". Quando só outro teste tem custo, o lugar dele fica com "Not measured". `.tiles` tem quatro colunas, duas abaixo de 1100 px e uma
  abaixo de 680 px.
- [ ] **Step 4:** implemente "What 100 right answers cost", com `fig wide`, o primeiro de `figures`. Os valores são os de `split` × 100 ÷ `right`. A parte errada usa a classe `hatch` do protótipo. Cada barra tem
  `tabindex="0"`, `aria-label` e a dica do ponteiro. Legenda: "Right answers", "Wrong answers". Abaixo do título, o provider e a data.
- [ ] **Step 5:** implemente "Right answers for a budget", ao lado de "Right answers with a time limit". A soma segue a ordem de `points`. A linha do orçamento começa em 50% do eixo. Um `input type="range"` de 0 a 100, com
  `aria-label="Budget"` e `aria-valuetext` em US$, e o ponteiro sobre o gráfico movem a mesma linha. O texto acima da soma é "With a budget of". Compare com folga de `1e-9`.
- [ ] **Step 6:** rode `PYTEST tools/tests -k rig_live`. Esperado: PASS. Abra a página com os dados de um `Campaign` de teste em 1240, 1000 e 375 px, no tema claro e no escuro, e compare com o protótipo.
- [ ] **Step 7: Confira com os dados reais.** Rode `reader.usage` sobre uma cópia de `bench/benchmark-standard-2026-12/`, com um índice de duas etapas do LiveCodeBench hard e as notas de `results/regraded/`.
  Esperado: cerca de US$ 1,46 (Flash-Next Swift 1.5) e US$ 2,25 (Qwen4) para 100 respostas certas. Escreva os dois números no pull request.
- [ ] **Step 8:** em `tools/scripts/rig-live/README.md`, atualize "What it shows", "How the result is calculated", "Files" e "Format of the data".
- [ ] **Step 9:** commit: `feat(rig-live): show where the money goes and what a budget buys`. Rode as verificações e peça o sim para o pull request. Ele diz que o rig precisa de `tools/scripts/rig-live/install.sh`.

---

# Entrega 3: energia e comparação na página (`feat/rig-live-energy`)

Precisa das entregas 1 e 2 na `main`.

### Task 8: A energia e a tarifa chegam à página

**Files:**
- Modify: `tools/scripts/rig-live/reader.py` (`graded`, `RATES`, `usage`, `sensors_of`), `catalog.py` (`stack`), `tools/campaigns/technical.py`, `tools/reports/stacks.yaml`,
  `install.sh:51`
- Test: `tools/tests/test_rig_live_view.py`, `test_rig_live_catalog.py`, `test_rig_live_install.py`, `tools/campaigns/tests/test_build.py`

**Interfaces:**
- Consumes: `energy_wh` (Task 3), `energy.row_of` (Task 2), `split` e `points` (Task 5).
- Produces, em cada modelo de `usage`: `energy: float | None` (Wh por questão), `split.energy`, `total_energy` (Wh), `ratios["energy_right"]`, `points[i][3]` em Wh e `waits: bool`, verdadeiro
  quando uma etapa do modelo neste teste ainda não terminou.
- Produces: `technical.energy: {usd_per_kwh: float, without_taxes: bool} | None`, também no `technical` da campanha.
- Produces: `sensors_of(row)` ganha um valor **no fim**, `sys_power_w` confiável ou `None`. A posição 5 vale para a `main` de hoje; se o outro trabalho mudou a lista, use o fim dela. O desenho do quadro de potência é do outro trabalho e não faz parte deste plano.

- [ ] **Step 1: Escreva os testes que falham**

```python
def test_the_energy_comes_at_the_end_of_the_test(campaign):
    answers = {n: {**cost(100), "correct": n > 5, "wall_end": 100.0 + n} for n in range(1, 11)}
    used(campaign, "a1", "swift", answers, ended=False)
    out = campaign.dir / "results/a1.jsonl"
    out.write_text("".join(json.dumps({"question_num": n, "wall_end": 100.0 + n, "energy_wh": 2.0}) + "\n" for n in answers))
    campaign.edit(lambda d: campaign.find(d, "a1")["files"].update(records="results/a1.jsonl"))
    [before] = spent(campaign)[0]["models"]
    assert before["energy"] is None and before["waits"]
    campaign.state.end_step("a1", 0)
    [after] = spent(campaign)[0]["models"]
    assert (after["energy"], after["total_energy"], after["split"]["energy"], after["waits"]) == (2.0, 20.0, [10.0, 10.0], False)
    assert after["points"][0] == [100, 2, False, 2.0, None]


def test_an_answer_of_another_try_does_not_get_the_energy(campaign):
    used(campaign, "a1", "swift", {1: {**cost(100), "wall_end": 101.0}, 2: {**cost(100), "wall_end": 102.0}}, ended=False)
    (campaign.dir / "results/a1.jsonl").write_text('{"question_num": 1, "wall_end": 101.0, "energy_wh": 2.0}\n{"question_num": 2, "wall_end": 99.0, "energy_wh": 2.0}\n')
    campaign.edit(lambda d: campaign.find(d, "a1")["files"].update(records="results/a1.jsonl"))
    campaign.state.end_step("a1", 0)
    [model] = spent(campaign)[0]["models"]
    assert model["energy"] is None and [p[3] for p in model["points"]] == [2.0, None]


def test_the_power_of_the_whole_mac_or_nothing():
    row = {"t": 1, "sys_power_w": 61.52, "chip_power_w": 48.0}
    assert reader.sensors_of(row)[-1] == 61.5 and reader.sensors_of({**row, "chip_power_w": 61.52})[-1] is None and reader.sensors_of({"t": 1})[-1] is None
```

```python
# test_build.py: catalog.energy
@pytest.mark.parametrize("line, want", [('{usd_per_kwh: 0.13, note: "residential, without taxes"}', {"usd_per_kwh": 0.13, "without_taxes": True}),
                                        ("{usd_per_kwh: 0.2}", {"usd_per_kwh": 0.2, "without_taxes": False}), ("{usd_per_kwh: 0}", {"usd_per_kwh": 0, "without_taxes": False})])
def test_the_price_of_the_energy(tmp_path, line, want):
    with_energy(tmp_path, line)  # STACKS with this line in `catalog`
    assert run(tmp_path) == 0 and json.loads(outputs(tmp_path)[0])["technical"]["energy"] == want


@pytest.mark.parametrize("line", ["{usd_per_kwh: -1}", "{usd_per_kwh: cheap}", "{note: x}", "{usd_per_kwh: true}", "{usd_per_kwh: .nan}"])
def test_a_wrong_price_of_the_energy_fails_the_check(tmp_path, line):
    with_energy(tmp_path, line)
    with pytest.raises(ValueError, match="usd_per_kwh"):
        run(tmp_path, "--check")
```

  Teste também: um registro do tool-eval-bench com `energy_wh` direto, sem pasta de respostas; `stack()` com `energy`, e com um `campaigns.json` que não o tem.
- [ ] **Step 2:** rode `PYTEST tools/tests/test_rig_live_view.py tools/tests/test_rig_live_catalog.py tools/campaigns/tests/test_build.py -k "energy or power"`. Esperado: FAIL.
- [ ] **Step 3:** implemente. A junção acontece em `graded()`, só quando a etapa terminou, pela questão (`asked_in`) e por `wall_end` igual. Ela segue a leitura única dos arquivos de uma etapa que terminou.
- [ ] **Step 4:** acrescente a `stacks.yaml`, com o comentário no topo e a frase em `AGENTS.md` que diz onde mudar o padrão:

```yaml
  energy: {usd_per_kwh: 0.13, note: "residential, without taxes, December 2026; R$ 0.74 at 5.68 for each US dollar"}
```

- [ ] **Step 5:** ponha `tools/bench/energy.py` em `SOURCES` e na lista de `test_rig_live_install.py`.
- [ ] **Step 6:** rode `PYTEST tools/tests tools/campaigns/tests`. Esperado: PASS.
- [ ] **Step 7:** commit: `feat(rig-live): read the energy of the answers and the default energy price`.

### Task 9: A tarifa e a linha da energia

**Files:**
- Modify: `tools/scripts/rig-live/cost.js`, `result.js` (`MEASURES`, `tables`, `totalsTable`, `method`, `draw`), `index.html` (estilo de `.rate`)
- Test: `tools/tests/rig_live_page.js`, `test_rig_live_page.py`

**Interfaces:**
- Consumes: `technical.energy`, `energy`, `waits`, `total_energy` (Task 8).
- Produces, em `cost`:
  - `tariff.value(c) -> number | null`: a do navegador; sem ela, a de `c.technical.energy`; sem as duas, `null`.
  - `tariff.field(c, changed: () => void) -> Node`: sempre o mesmo nó.
  - `power(wh, c) -> number | null`: o custo em US$.
- O navegador guarda a tarifa em `localStorage`, na chave `usd-per-kwh`.

- [ ] **Step 1: Escreva os testes que falham.** O fixture ganha `technical.energy = {usd_per_kwh: .13, without_taxes: true}` e, no LiveCodeBench, `energy: 4.68085` e `energy: 5.148` (523 e 780 Wh para 100 certas) com
  `ratios.energy_right` 1.49, `likely real`. Cenário `the_energy_price`, com uma lista `[o que a pessoa faz, a linha da energia, o texto do campo, o aviso]`:

```python
ENERGY = ["Energy for 100 right answersalso counts the wrong answers", "523 Wh$0.068", "", "780 Wh$0.10", "33% lesswith Flash-Next"]


def test_the_energy_price(page):
    found = page("the_energy_price")
    costs = {what: (row[1], row[3], row[4]) for what, row, *_ in found["steps"]}
    less = "33% lesswith Flash-Next"
    assert found["steps"][0][1] == ENERGY and found["steps"][0][2] == "Energy price: $0.13for each kWh, without taxes.Use the default"
    assert costs["0,26"] == ("523 Wh$0.14", "780 Wh$0.20", less) and costs["0"] == ("523 Wh$0", "780 Wh$0", less)
    for wrong in ("", "-1", "abc", "1e3", "Infinity"):
        assert costs[wrong] == costs["0"] and found["warnings"][wrong] == "Write a number, such as 0.13."
    assert costs["default"] == costs["start"] and "without taxes" not in found["other_value"] and found["kept_after_default"] is None
    assert found["opened_again"] == ("523 Wh$0.14") and found["no_storage"] == "523 Wh$0.14"  # a browser that keeps nothing uses it until the page closes
    assert found["while_typing"] == {"text": "0.2", "focus": True}  # new data came
    assert found["no_price"] == "523 Wh" and found["asked"] == []  # the value goes to no address
```

  Acrescente as linhas sem dado: `Not measured` nos dois lados de uma campanha antiga; `At the end of the test` com `waits`; o campo não existe sem energia medida em nenhum modelo.
  Atualize `HARD` com `ENERGY` antes da linha do preço, e as linhas do outro teste com "Energy for 100 right answers", que diz "Not measured".
- [ ] **Step 2:** rode `PYTEST tools/tests/test_rig_live_page.py -k "energy or result"`. Esperado: FAIL.
- [ ] **Step 3:** implemente. O campo aceita `/^(\d+(\.\d*)?|\.\d+)$/` depois de trocar a vírgula por ponto. `changed` limpa `kept.key` e chama `draw()`. `draw()` devolve o foco e a seleção ao campo quando ele os tinha.
  Wh abaixo de 10 tem uma casa; os outros, nenhuma. Nesta tarefa o campo fica abaixo das tabelas; a Task 11 o move para baixo do quadro novo.
- [ ] **Step 4:** acrescente a energia ao gráfico dos intervalos, a coluna "Electricity, kWh" a `Totals`, e ao método, só com energia medida: "The power comes from the sensors of the Mac, not from the wall socket."; "The energy includes what the Mac
  uses when it is idle."; "The cost of the electricity uses the energy price of the field."
- [ ] **Step 5:** rode `PYTEST tools/tests -k rig_live`. Esperado: PASS.
- [ ] **Step 6:** commit: `feat(rig-live): show the energy of 100 right answers and let a person change its price`.

### Task 10: A eletricidade no resumo e em "A closer look"

**Files:**
- Modify: `tools/scripts/rig-live/cost.js` (`kindOf`, `kinds`, `split`, `budget`), `result.js` (`tile`)
- Test: `tools/tests/rig_live_page.js`, `test_rig_live_page.py`

**Interfaces:**
- Consumes: `kindOf`, `kinds` (Task 7), `power` (Task 9), `split.energy`, `points[i][3]` (Task 8).

- [ ] **Step 1: Escreva os testes que falham.** O fixture ganha `split.energy: [337.0212, 131.0638]` e `[339.768, 175.032]`, e Wh em `points`: 1, 2, 1 e 2, 1, 1.

```python
def test_the_electricity_in_the_final_result(page):
    found = page("the_cost_in_the_final_result")
    names = ["Flash-Next ", "Qwen4 "]
    assert found["tiles"][3] == ["Energy for 100 right answers", "Flash-Next", "uses 33% less", names, ["523 Wh, $0.068", "780 Wh, $0.10"]]
    assert found["also"] == "API price: ≈ $1.46 and $2.25. For reference only."
    assert found["halves"] == ["Electricity on this Mac", "The same tokens from a provider"]
    assert found["bills"][0] == ["$0.068523 Wh", "28% went to wrong answers"]
    assert found["buttons"] == [["Electricity", "true"], ["API price", "false"]] and found["budget"]["start"] == ["$0.00026", "1", "1"]
    assert found["budget"]["api"] == ["$0.030", "2", "1"]
```

  Teste também: energia em um só modelo (o quarto quadro volta para o preço); sem tarifa, "Electricity on this Mac" e o orçamento em Wh; uma diferença `within noise` ("Statistical tie"); um preço "at most" com
  energia (uma metade e nenhum botão).
- [ ] **Step 2:** rode `PYTEST tools/tests/test_rig_live_page.py -k "electricity or tile or budget"`. Esperado: FAIL.
- [ ] **Step 3:** implemente. O gráfico abre em "Electricity". A escolha do botão e o orçamento ficam em `kept` enquanto a página está aberta.
- [ ] **Step 4:** rode o comando do Step 2. Esperado: PASS.
- [ ] **Step 5:** commit: `feat(rig-live): add the electricity to the summary and to the charts`.

### Task 11: "This Mac or the API"

**Files:**
- Modify: `tools/scripts/rig-live/cost.js`, `result.js` (`draw`), `index.html` (estilo de `.versus`, `.way`, `.limit`)
- Test: `tools/tests/rig_live_page.js`, `test_rig_live_page.py`

**Interfaces:**
- Produces: `cost.versus(tests, models, c) -> Node | null`, logo abaixo das tabelas, com o campo da tarifa abaixo dele.

- [ ] **Step 1: Escreva os testes que falham.** O cenário `this_mac_or_the_api` devolve, para cada caso, os textos do primeiro modelo: `[razão, lado do Mac, lado da API, número de barras]`.

```python
def test_this_mac_or_the_api(page):
    found = page("this_mac_or_the_api")
    way, back = "API price ÷ electricity of this Mac", "electricity of this Mac ÷ API price"
    mac, near = "This Mac, electricity$0.068523 Wh", "API, price of a similar model≈ $1.46"
    assert found["similar"] == [f"About 22×{way}", mac, near, 2]
    assert found["exact"] == [f"22×{way}", mac, "API, at Alibaba$1.46", 2]
    assert found["base"] == [f"About 22×{way}", mac, "API, price of the base model≈ $1.46", 2]
    assert found["at_most"] == [f"At most 22×{way}", mac, "API, at Alibabaat most $1.46", 2]
    assert found["cheap_api"] == [f"5.0×{back}", "This Mac, electricity$7.32523 Wh", "API, at Alibaba$1.46", 2]
    assert found["cheap_at_most"][0] == f"At least 5.0×{back}"
    assert found["old"] == ["No comparison yet", "This Mac, electricityNot measured", near, 1]
    assert found["runs"][1] == "This Mac, electricityAt the end of the test"
    assert found["no_api"] == ["No comparison yet", mac, "APINo price", 1]
    assert found["no_price"] == ["No comparison yet", "This Mac, electricity523 Wh", near, 0]
    assert found["zero"] == ["The electricity has no price", "This Mac, electricity$0523 Wh", near, 2]
    assert found["neither"] is None
    assert found["limit"] == "This Mac has only the cost of electricity here. The price of the computer is not included."
    assert found["widths"] == [3.0, 65.0, 4.5, 100.0]  # one scale for all the bars of a test
    assert found["order"] == ["duel", "versus", "rate"]
```

  Em `cheap_api` a tarifa é 14, e o preço não tem marca: 523 Wh custam US$ 7,32, e a razão é 5,0. `old` é uma campanha encerrada sem energia, e `no_price` é uma página sem tarifa.
- [ ] **Step 2:** rode `PYTEST tools/tests/test_rig_live_page.py -k this_mac`. Esperado: FAIL.
- [ ] **Step 3:** implemente. O título do quadro é "This Mac or the API", e o de cada grupo é o nome do teste. A razão tem uma casa decimal abaixo de 10 e nenhuma a partir de 10. A barra da API tem a cor do modelo a 42%, com contorno.
- [ ] **Step 4:** rode `PYTEST tools/tests -k rig_live`. Esperado: PASS. Compare com o protótipo em 1240, 1000 e 375 px, nos dois temas.
- [ ] **Step 5:** commit: `feat(rig-live): compare the electricity of this Mac with the price of an API`.

### Task 12: A página pública, os documentos e o pull request

**Files:**
- Modify: `tools/scripts/rig-live/README.md`, `tools/bench/README.md`; o filtro da página pública e o teste dele, se já estiverem na `main`

- [ ] **Step 1:** procure o filtro: `rtk git grep -il "public page" origin/main -- tools`. Se ele existir, acrescente a lista de campos: em `usage[].models`, `energy`, `api`, `price`, `split`, `total_energy`, `total_api`, `waits` e
  os dois `ratios`; em `points`, as posições 3 e 4; em `technical`, `energy`. O teste confirma que `mac`, `meter` e `usd-per-kwh` não saem. Se ele não existir, escreva essa lista no pull request, para o outro trabalho.
- [ ] **Step 2:** atualize o README da página: a linha da energia, "This Mac or the API", o campo da tarifa e onde mudar o padrão, o método, os limites do desenho ("Limites conhecidos") e o formato dos dados.
- [ ] **Step 3:** rode as verificações de `tools/README.md`. Esperado: código 0 nas sete.
- [ ] **Step 4:** commit: `docs(rig-live): explain the cost of 100 right answers`. Peça o sim para o pull request e, depois do merge, para o `install.sh` no rig livre.

---

# Entrega 4: o medidor (`feat/rig-live-meter`)

Precisa das entregas 1 e 3 na `main`.

### Task 13: A energia do teste que roda

**Files:**
- Create: `tools/scripts/rig-live/meter.py`
- Modify: `tools/scripts/rig-live/reader.py` (`Step.read`, `View.poll`), `install.sh:51`
- Test: `tools/tests/test_rig_live_meter.py`, `test_rig_live_view.py`, `test_rig_live_install.py`

**Interfaces:**
- Consumes: `energy.row_of`, `energy.energy`; `reader.Tail`.
- Produces:
  - `class Meter`, criada com `Meter(tail)`, em que `tail.read()` devolve `(again, rows)`.
  - `Meter.read() -> None`: lê só as linhas novas.
  - `Meter.found(done: list[tuple[float, float]], since: Optional[float], of: Optional[int], now: float) -> dict`:
    `{"wh": float | None, "watts": float | None, "expected_wh": float | None, "answered": int}`.
  - `STALE_S = 15.0`, `FIRST = 10`.
- Produces: `Step.spans: list[tuple[float, float]]`, as respostas da etapa com `wall_start` e `wall_end`, também as de antes de uma pausa.
- Produces: `step.meter` na página, `None` fora de um teste de qualidade ao vivo.

- [ ] **Step 1: Escreva os testes que falham**

```python
class Rows:
    def __init__(self, *rows): self.new = list(rows)
    def read(self):
        rows, self.new = self.new, []
        return False, rows


def meter(last, watts=60.0, first=0):
    one = Meter(Rows(*({"t": float(t), "sys_power_w": watts, "chip_power_w": 40.0} for t in range(first, last + 1, 5))))
    one.read()
    return one


def test_the_sum_has_the_answers_and_the_open_question():
    assert meter(120).found([(0, 60)], 60, 100, now=121) == {"wh": pytest.approx(2.0), "watts": 60.0, "expected_wh": None, "answered": 1}
    assert meter(120).found([], 60, None, now=121)["wh"] == pytest.approx(1.0)  # a test that writes its records at the end


def test_the_value_at_the_end_is_the_sum_of_the_records():
    done = [(t, t + 7.5) for t in range(0, 1000, 10)]
    one = meter(1000)
    want = sum(energy.of_records([{"wall_start": a, "wall_end": b} for a, b in done], one.rows))
    assert one.found(done, None, 100, now=1001)["wh"] == pytest.approx(want) == pytest.approx(60 * 750 / 3600)


@pytest.mark.parametrize("answered, want", [(9, None), (10, 60 * 60 * 100 / 3600)])
def test_the_expected_value_comes_after_ten_questions(answered, want):
    found = meter(1000).found([(60 * n, 60 * n + 60) for n in range(answered)], None, 100, now=1001)
    assert found["expected_wh"] == (want and pytest.approx(want))


def test_what_is_not_measured():
    nothing = {"wh": None, "watts": None, "expected_wh": None}
    assert meter(120, watts=40.0).found([(0, 60)], 60, 100, now=121).items() >= nothing.items()  # the sensor repeats the chip
    assert meter(120).found([(0, 60)], 60, 100, now=136).items() >= nothing.items()              # macmon ended
    assert meter(120, first=50).found([(0, 60)], 60, 100, now=121).items() >= nothing.items()    # no rows for the first answer


def test_a_pause_does_not_count():
    rows = [{"t": float(t), "sys_power_w": 60.0, "chip_power_w": 40.0} for t in (*range(0, 65, 5), *range(3600, 3665, 5))]
    one = Meter(Rows(*rows)); one.read()
    assert one.found([(0, 60)], 3600, 100, now=3661)["wh"] == pytest.approx(2.0)
```

  Em `test_rig_live_view.py`, com uma `View` sobre uma campanha viva e `runner.sensors`:

  - uma etapa em `measure` com a parte `answers` tem `meter`, e uma linha nova dos sensores muda só `step.fields.meter` e `mac_add`;
  - uma etapa com a parte `scenarios` e nenhum registro tem `meter`, com `answered` 0 e sem valor esperado;
  - `meter` é `None` sem essas partes (teste de velocidade), sem `runner.sensors`, nas etapas `load` e `ready_check`, depois de `ended` e em `reader.replay`;
  - o início da questão em andamento é o maior entre `stage_since`, o fim da última resposta e o `started` do texto ao vivo; com todas as questões respondidas, ele é `None`;
  - duas leituras seguidas leem do arquivo só os bytes novos (`tail.offset` cresce, e `Meter.rows` não repete linhas).
- [ ] **Step 2:** rode `PYTEST tools/tests/test_rig_live_meter.py`. Esperado: FAIL com `No module named 'meter'`.
- [ ] **Step 3:** implemente. Guarde o valor de uma resposta quando já existe uma linha com `t` maior ou igual ao fim dela. Um intervalo sem energia deixa a soma em `None`. Os navegadores dividem um `Meter` por arquivo, em um dicionário do módulo `reader`.
- [ ] **Step 4:** ponha `meter.py` em `SOURCES` e na lista de `test_rig_live_install.py`.
- [ ] **Step 5:** rode `PYTEST tools/tests -k rig_live`, e `test_rig_live_meter.py` também com `--python 3.9`. Esperado: PASS.
- [ ] **Step 6:** commit: `feat(rig-live): add up the energy of the test that runs`.

### Task 14: A faixa do medidor

**Files:**
- Modify: `tools/scripts/rig-live/cost.js`, `index.html` (uma `<section id="meter">` depois de `#sub`, o estilo e a chamada no desenho da etapa), `README.md`
- Test: `tools/tests/rig_live_page.js`, `test_rig_live_page.py`

**Interfaces:**
- Consumes: `step.meter` (Task 13), `tariff.value`, `power` (Task 9).
- Produces: `cost.meter(meter, c, of) -> Node[]`; a seção fica escondida com `meter` nulo.

- [ ] **Step 1: Escreva os testes que falham**

```python
def test_the_meter_of_a_test(page):
    found = page("the_meter")
    assert found["runs"] == ["$0.03068of electricity in this test so far", "236 Whused", "63 Wthe whole Mac now", "about $0.059expected at the end"]
    assert found["first"][3] == "after 10 questionsexpected at the end" and found["tool_eval"][3:] == []
    assert found["no_price"] == ["236 Whof electricity in this test so far", "63 Wthe whole Mac now", "about 454 Whexpected at the end"]
    assert found["bad"] == ["Not measured"]
    assert found["hidden"] == {"speed": True, "ended": True, "recording": True, "paused": True}
    assert found["other_tariff"][0].startswith("$0.06136")  # the value of this browser, also when the field is not on the page
    assert not found["errors"]
```

  Os dados de `runs`: `{wh: 236, watts: 63, expected_wh: 453.846, answered: 52}` e tarifa 0,13. `other_tariff` usa 0,26.
- [ ] **Step 2:** rode `PYTEST tools/tests/test_rig_live_page.py -k meter`. Esperado: FAIL.
- [ ] **Step 3:** implemente. O custo tem quatro algarismos significativos. Os números mudam só com dados novos, sem animação. A seção tem `aria-label="Electricity of this test"` e nenhuma região `aria-live`.
- [ ] **Step 4:** rode `PYTEST tools/tests -k rig_live`. Esperado: PASS. Compare com o protótipo em 1240 e 375 px.
- [ ] **Step 5:** atualize o README da página: o medidor, "Cost" (nenhum processo novo; leitura só das linhas novas) e o formato de `step.meter`.
- [ ] **Step 6:** commit: `feat(rig-live): show what the test that runs costs`. Rode as verificações e peça o sim para o pull request.
- [ ] **Step 7:** depois do merge e do `install.sh`, no primeiro teste de qualidade real, compare o último valor do medidor com a soma de `energy_wh` de `results/<name>.jsonl`. Esperado: diferença menor que 1%.
