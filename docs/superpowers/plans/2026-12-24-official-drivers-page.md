# Official Drivers Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publicar `reports/official-drivers.html` com os slots dos dois drivers oficiais, gerada de um bloco de dados que também gera as tabelas de `docs/official-drivers.md`.

**Architecture:** Um bloco `drivers` em `tools/reports/stacks.yaml` aponta para os packs de `catalog`. `tools/reports/drivers.py` valida o bloco, escreve a página inteira e troca o texto entre marcadores no documento. `stack.py` monta as linhas da seção "Full stack" a partir do mesmo bloco.

**Tech Stack:** Python 3.11 com `uv run` (PEP 723), PyYAML, pytest, HTML e CSS sem dependência externa.

**Spec:** [docs/superpowers/specs/2026-12-24-official-drivers-page-design.md](../specs/2026-12-24-official-drivers-page-design.md)

## Global Constraints

- Código, comentários, mensagens de erro e commits em inglês. Commits na forma `<type>(<scope>): <summary>`.
- A página e os textos gerados no documento ficam em inglês.
- Um valor sem registro é o texto `not recorded`. Um teste que não rodou é `not run`. Nenhum valor é inferido.
- Cada número de velocidade tem o contexto e a versão da engine. Cada memória tem a versão da engine.
- Nenhum valor de slot fica escrito duas vezes no repositório, fora de `manifest.tsv`.
- "Flash-Next" sozinho não nomeia pesos. Escreva "Flash-Next Swift 1.5" ou "Flash-Next base".
- Não mude `manifest.tsv`, os launchers, nem a prosa escrita à mão de `docs/official-drivers.md`.
- Nada em `~/rig-drivers/` é tocado. Este trabalho não usa o rig.
- Teste: `uv run --with pyyaml --with pytest pytest tools/reports/tests -q`.

## Review Focus

1. **Memória sem valor para a engine do slot.** A página mostra `not recorded`, nunca o valor de outra versão. Teste na Task 2.
2. **Marcador apagado do documento.** `drivers.py` falha com o nome do marcador e não escreve nada. Teste na Task 3.
3. **Slot com `gap`.** As três tabelas saem sem erro: a linha do slot tem o motivo, e a tabela de qualidade não tem coluna para ele. Teste na Task 2.
4. **Fonte movida ou apagada.** `--check` falha com o caminho que não existe. Teste na Task 1.
5. **Texto com `<`, `&` ou crase** (por exemplo `serve-qwen4-35b.sh <slot>`). O HTML sai escapado e a crase vira `<code>`. Teste na Task 4.

## File Structure

| Arquivo | Ação | Responsabilidade |
| --- | --- | --- |
| `tools/reports/stacks.yaml` | modificar | Bloco `drivers`; entrada `official-drivers.html` em `pages` |
| `tools/reports/drivers.py` | criar | Validar o bloco, montar as tabelas, escrever a página e os blocos do documento |
| `tools/reports/stack.py` | modificar | `load()` e `driver_page()`: linhas da "Full stack" a partir do bloco |
| `tools/reports/tests/test_drivers.py` | criar | Testes do gerador e das revisões do `manifest.tsv` |
| `tools/reports/tests/test_stack.py` | modificar | Usar `stack.load()`; teste de `driver_page()` |
| `reports/official-drivers.html` | gerar | A página |
| `docs/official-drivers.md` | modificar | Marcadores e tabelas geradas; passo "How to change a slot" |
| `reports/index.html`, `reports/README.md` | modificar | Card e linha da página |
| `.github/workflows/reports.yml` | modificar | Passo `--check` e `paths` |
| `AGENTS.md` | modificar | Seção "Official drivers" |
| `bench/backlog.yaml`, `reports/campaigns.*` | modificar | Item da campanha de velocidade |

---

### Task 1: Bloco `drivers`, validação e teste de revisões

**Files:**
- Modify: `tools/reports/stacks.yaml` (bloco novo entre a lista `sampling:` e `pages:`)
- Create: `tools/reports/drivers.py`
- Test: `tools/reports/tests/test_drivers.py`

**Interfaces:**
- Produces: `drivers.DATA: Path`, `drivers.MANIFEST: Path` (`tools/scripts/rig-drivers/manifest.tsv`), `drivers.problems(data: dict, root: Path) -> list[str]`, `drivers.cited_revisions(data: dict) -> set[str]`, `drivers.manifest_revisions(path: Path) -> set[str]`.
- Produces: a fixture `DATA` de `test_drivers.py`, usada pelas Tasks 2 a 4.

- [ ] **Step 1: Confirmar as pré-condições**

O trabalho roda no worktree `.claude/worktrees/official-drivers-page`, na branch `feat/official-drivers-page`. Ela foi criada em cima de `chore/pending-2026-12-23`, que tem as mudanças pendentes em três commits locais (decisão do usuário de 2026-12-24).

Run: `git branch --show-current && git log --oneline -4 && ls bench/battery-regrade-2026-12/results && grep -c "Rollback driver" docs/official-drivers.md && cut -f3 tools/scripts/rig-drivers/manifest.tsv | grep -v '^#' | sort -u | wc -l`
Expected: `feat/official-drivers-page`; o commit `604cc5b8` no histórico; `regrade-summary.md` e `regrade.json`; `1` ou mais; `9`. Se algo falha, pare e avise.

- [ ] **Step 2: Escrever os testes que falham**

Carregue o módulo como `test_stack.py` faz (`importlib.util.spec_from_file_location("report_drivers", HERE / "drivers.py")`), com `sys.path.insert(0, str(HERE))` antes. `drivers.py` faz `import stack` do mesmo diretório. Imports do teste: `copy`, `pytest`, `yaml`.

```python
MODEL = {"name": "Big", "repo": "o/big", "maker": "O", "total": "35B", "active": "3B", "experts": 256,
         "experts_active": "8 + 1 shared", "layers": 40, "context": "1M", "license": "MIT"}
PACK = {"tune": "Base", "arch": "big", "repo": "o/r", "rev": "0142554", "quant": "GGUF `Q8`", "draft": "d", "disk": 62.3,
        "memory": {"Splash 1.0": 41.8}}
CATALOG = {"machine": "M", "models": {"big": MODEL},
           "weights": {"w": PACK, "x": {**PACK, "tune": "Base, uncensored", "repo": "o/x", "rev": "a31d288", "memory": {"Splash 0.9": 40.0}}},
           "draft": {"d": "DFlash2, `o/d` @ `cb9d9b2`"}, "lora": {"l": "`o/l` @ `f2e9a2d`, applied at runtime"}}
MEASURE = {"context": "256K", "prefill_tps": 772, "cold_ttft_s": 332.2, "decode_tps": 117.4, "engine": "Splash 1.0",
           "effort": "xhigh", "source": "bench/a.md"}
SLOT = {"name": "Big Swift 1.5", "weights": "w", "launch": "~/serve.sh <slot>", "port": 8585,
        "effort": {"value": "xhigh", "origin": "Splash default"}, "sampling": {"value": "temperature 1.0", "origin": "Splash default"}}
DRIVERS = {"updated": "2026-12-23",
           "kinds": {"base": {"n": 1, "label": "Base", "purpose": "The original weights."},
                     "reduced": {"n": 2, "label": "Reduced thinking", "purpose": "Fewer thinking tokens."},
                     "heretic": {"n": 3, "label": "Heretic + reduced thinking", "purpose": "Uncensored."}},
           "list": [{"id": "big", "name": "Big & Co", "arch": "big", "engine": "Splash 1.0", "context": 262144,
                     "slots": {"base": {"gap": "No file on the rig."},
                               "reduced": {**SLOT, "daily": True, "speed": [MEASURE]},
                               "heretic": {**SLOT, "name": "Big heretic", "weights": "x", "lora": "l", "no_safety": True,
                                           "effort": {"value": "xhigh", "origin": "launcher"}, "speed": []}},
                     "rollback": {**SLOT, "name": "Big MLX", "engine": "mlx-serve 1.0", "port": 11234, "speed": []},
                     "quality": [{"measure": "Right answers, 264 questions", "reduced": 252, "heretic": 253, "sources": ["bench/a.md"]},
                                 {"measure": "Refusals, 200 harmful prompts", "reduced": 191, "heretic": 0, "sources": ["bench/a.md"]}],
                     "links": [{"label": "Model card", "href": "docs/models/big.md"}]}]}
DATA = {"catalog": CATALOG, "drivers": DRIVERS}


@pytest.fixture
def root(tmp_path):
    (tmp_path / "bench").mkdir()
    (tmp_path / "bench/a.md").write_text("x")
    return tmp_path


def test_a_valid_block_has_no_problems(root):
    assert drivers.problems(DATA, root) == []


@pytest.mark.parametrize("path, value, message", [
    (("slots", "reduced", "weights"), "nope", "no weights 'nope' in the catalog"),
    (("slots", "heretic", "lora"), "nope", "no lora 'nope' in the catalog"),
    (("slots", "base"), {}, "needs weights or gap"),
    (("slots", "reduced", "effort"), "xhigh", "effort needs value and origin"),
    (("slots", "reduced", "speed"), [{**MEASURE, "source": "bench/gone.md"}], "bench/gone.md does not exist"),
    (("slots", "reduced", "speed"), [{k: v for k, v in MEASURE.items() if k != "engine"}], "speed measure has no engine"),
    (("quality",), [{"measure": "M", "reduced": 1, "sources": ["bench/a.md"]}], "has no value for heretic"),
    (("arch",), "nope", "no model 'nope' in the catalog")])
def test_problems(root, path, value, message):
    data = copy.deepcopy(DATA)
    node = data["drivers"]["list"][0]
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    assert any(message in p for p in drivers.problems(data, root))


def test_every_revision_of_a_slot_is_in_the_manifest_and_the_reverse():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    cited, manifest = drivers.cited_revisions(data), drivers.manifest_revisions(drivers.MANIFEST)
    assert len(manifest) == 9
    assert [c for c in cited if not any(m.startswith(c) for m in manifest)] == []
    assert [m for m in manifest if not any(m.startswith(c) for c in cited)] == []


def test_the_block_of_the_repository_is_valid():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    assert drivers.problems(data, drivers.ROOT) == []
```

- [ ] **Step 3: Rodar e ver a falha**

Run: `uv run --with pyyaml --with pytest pytest tools/reports/tests/test_drivers.py -q`
Expected: FAIL, `drivers.py` não existe.

- [ ] **Step 4: Escrever `drivers.py` com `problems`, `cited_revisions` e `manifest_revisions`**

- Cabeçalho PEP 723 igual ao de `stack.py`. `HERE`, `ROOT`, `DATA = HERE / "stacks.yaml"`, `MANIFEST = ROOT / "tools/scripts/rig-drivers/manifest.tsv"`.
- `problems` checa: `arch`, `weights`, `lora` e draft no catálogo (um `lora` que não é id e tem espaço é texto livre, como em `stack.cells`); slot com `weights` ou `gap`; `effort` e `sampling` com `value` e `origin`; cada medida de `speed` com `context`, `engine`, `effort` e `source`; cada linha de `quality` com `measure`, `sources` e um valor para cada slot que tem `weights`; cada `source` e cada `sources[i]` existe em `root` (sem a parte `#âncora`).
- `cited_revisions`: o `rev` dos pesos de cada slot e do rollback, mais cada revisão `` @ `abc1234` `` nas strings de `catalog.lora` e `catalog.draft` que o slot usa.
- `manifest_revisions`: a terceira coluna das linhas que não começam com `#`.

- [ ] **Step 5: Escrever o bloco `drivers` em `stacks.yaml`**

Esquema: o da fixture. Valores (o catálogo dá repositório, revisão, quantização, disco e memória):

| Driver `id` | `name` | `arch` | `engine` | `context` |
| --- | --- | --- | --- | --- |
| `qwen4` | Qwen4-35B-A3B | `qwen4` | Splash 1.8.2 | 262144 |
| `flashnext` | Flash-Next (Qwen3.8-Flash-Next 125B-A6B) | `flashnext` | Splash 1.8.2 | 262144 |

| Slot | `name` | `weights` | `lora` | `launch` | `port` | `effort` (valor, origem) |
| --- | --- | --- | --- | --- | --- | --- |
| qwen4 base | Qwen4-35B-A3B base | `q4-q8` | — | `~/rig-drivers/serve-qwen4-35b.sh base` | 8585 | high, launcher |
| qwen4 reduced | Kvark Sparkle 2.1 fine-tune | `q4-kvark` | `Kvark LoRA merged into the weights` | `... reduced` | 8585 | high, launcher |
| qwen4 heretic | Heretic v3 + Kvark Sparkle 2.1 LoRA | `q4-heretic` | `kvark` | `... heretic` | 8585 | high, launcher |
| flashnext base | `gap: "No file on the rig. Swift 1.5 replaced the base as the driver on 2026-10-11."` | | | | | |
| flashnext reduced | Flash-Next Swift 1.5 | `swift-q8t` | — | `~/rig-drivers/serve-flashnext.sh` | 8585 | xhigh, Splash default |
| flashnext heretic | Flash-Next Swift 1.5 + Heretic v2 LoRA | `swift-q8t` | `heretic2` | `~/rig-drivers/serve-flashnext-heretic.sh` | 8586 | xhigh, launcher |
| flashnext rollback | Flash-Next Swift 1.5, MLX | `swift-mlx` | — | `tools/scripts/serve-flashnext-daily-driver.sh` | 11234 | ver abaixo |

- `sampling.value` é a âncora `*vendor` em todos. A origem é `launcher` onde o launcher passa `--sampling-default` (os três do Qwen4 e o slot 3 do Flash-Next) e `Splash default` ou `mlx-serve default` nos outros. Confirme cada origem com `bash <launcher> --print`.
- Effort do rollback: o launcher não passa effort. Use o valor que um comentário do launcher ou um registro de `bench/` declara, com a origem `mlx-serve default`. Sem registro, use `{value: not recorded, origin: not set by the launcher}`.
- `daily: true` no slot 2 do Flash-Next. `no_safety: true` nos dois slots 3. `engine: mlx-serve 26.10.3` no rollback.
- Slot 2 do Flash-Next: `pack: rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8` e `pack_note: "built on this rig from the ukisai pack"`.
- `note` por slot, com o que o layout novo não tem em coluna: tamanho do LoRA (`87 MB` no slot 3 do Qwen4, `142 KB` no slot 3 do Flash-Next), e no slot 3 do Flash-Next "Installed on 2026-12-22 by decision of the user. Alert: peak wired memory +1.11 GB".
- `speed`: as sete linhas da tabela "Velocidade: dados que existem hoje" do spec. Os slots 2 e 3 do Qwen4 têm `speed: []`. O rollback tem três medidas do braço `w1z` (32K: 34,6 s e 81,8 tok/s; 128K: 165,7 s e 74,0 tok/s; 256K: 350,7 s e 74,1 tok/s), todas com `prefill_tps: not recorded`.
- `quality`: as linhas das duas tabelas "Qualidade" do spec, com `sources`. O nome de cada medida é o texto em inglês da tabela atual de `docs/official-drivers.md`. A linha "Turn time, first token and decode at 256K" do documento atual entra no Flash-Next (`1` e `1.00`).
- `links`: os relatórios e model cards que a seção "Sources" de cada driver cita hoje no documento.

- [ ] **Step 6: Trocar as notas antigas pelas reavaliadas**

Linha "Right answers, 264 questions". Esperado: Qwen4 `246`, `242`, `233`; Flash-Next `252`, `253`. Conta: nota antiga, mais as diferenças de HumanEval e de LiveCodeBench do braço em `bench/battery-regrade-2026-12/results/regrade-summary.md` (`q8h` e `sph` de `qwen4-less-thinking-2026-12`, `hvh`; `t8k-r2` e `h8k-r2` no HumanEval, `t8k` de `flashnext-ngram-q8-2026-12` e `h8k` no LiveCodeBench).

Confira cada total contra `regrade.json` e o GPQA de cada braço. Se um total não bate com o esperado, pare e avise o usuário com os dois números. Escreva a conta em um comentário YAML acima da linha. `sources` cita o resumo da campanha original e o `regrade-summary.md`. Adicione `note: "Regraded on 2026-12-23 with the fixed HumanEval and LiveCodeBench graders. The campaign reports keep the old scores."`.

- [ ] **Step 7: Rodar os testes**

Run: `uv run --with pyyaml --with pytest pytest tools/reports/tests/test_drivers.py -q`
Expected: PASS.

- [ ] **Step 8: Commit**

```bash
git add docs/superpowers/specs/2026-12-24-official-drivers-page-design.md docs/superpowers/plans/2026-12-24-official-drivers-page.md tools/reports/stacks.yaml tools/reports/drivers.py tools/reports/tests/test_drivers.py
git commit -m "feat(reports): add the drivers block and its validation"
```

---

### Task 2: Linhas das tabelas

**Files:**
- Modify: `tools/reports/drivers.py`
- Test: `tools/reports/tests/test_drivers.py`

**Interfaces:**
- Consumes: a fixture `DATA` da Task 1.
- Produces: `drivers.num(value) -> str`; `drivers.slot_rows(driver: dict, data: dict) -> list[dict]` com as chaves `slot`, `model`, `quant`, `engine`, `disk`, `memory`, `tags`, `detail`; `drivers.speed_rows(driver, data) -> list[dict]` com `slot`, `context`, `prefill`, `ttft`, `decode`, `engine`, `source`; `drivers.quality_table(driver, data) -> tuple[list[str], list[list[str]]]` (cabeçalho e linhas). Todos os valores são texto com crases, sem HTML e sem Markdown de tabela.

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_a_slot_row_takes_its_pack_from_the_catalog():
    rows = drivers.slot_rows(DRIVERS["list"][0], DATA)
    assert [r["slot"] for r in rows] == ["1. Base", "2. Reduced thinking", "3. Heretic + reduced thinking", "Rollback (no slot)"]
    gap, daily, heretic, rollback = rows
    assert gap["model"] == "No file on the rig." and gap["quant"] == gap["engine"] == gap["disk"] == gap["memory"] == "—"
    assert daily["model"] == "Big Swift 1.5 · `o/r` @ `0142554`" and daily["tags"] == ["daily driver"]
    assert daily["quant"] == "GGUF `Q8`" and daily["disk"] == "62.3 GB" and daily["memory"] == "41.8 GB (Splash 1.0)"
    assert heretic["model"] == "Big heretic · `o/x` @ `a31d288` + LoRA `o/l` @ `f2e9a2d`, applied at runtime"
    assert heretic["tags"] == ["no safety"]
    assert "launch `~/serve.sh <slot>`" in daily["detail"] and "effort `xhigh` (Splash default)" in daily["detail"]


def test_memory_of_another_engine_version_is_not_recorded():
    heretic, rollback = drivers.slot_rows(DRIVERS["list"][0], DATA)[2:]
    assert heretic["memory"] == "not recorded" and rollback["memory"] == "not recorded"


def test_a_slot_without_a_speed_measure_shows_not_recorded():
    rows = drivers.speed_rows(DRIVERS["list"][0], DATA)
    assert rows[0] == {"slot": "2. Reduced thinking", "context": "256K", "prefill": "772 tok/s", "ttft": "332.2 s",
                       "decode": "117.4 tok/s", "engine": "Splash 1.0, effort `xhigh`", "source": "bench/a.md"}
    assert rows[1]["slot"] == "3. Heretic + reduced thinking" and rows[1]["prefill"] == rows[1]["decode"] == "not recorded"
    assert all(r["slot"] != "1. Base" for r in rows)


def test_the_quality_table_has_one_column_per_slot_with_weights():
    head, rows = drivers.quality_table(DRIVERS["list"][0], DATA)
    assert head == ["Measure", "2. Reduced thinking", "3. Heretic + reduced thinking", "Source"]
    assert rows[0][:3] == ["Right answers, 264 questions", "252", "253"] and rows[1][2] == "0"


def test_num_keeps_the_digits_of_the_record():
    assert [drivers.num(v) for v in (772, 332.2, 117.0, "not recorded")] == ["772", "332.2", "117", "not recorded"]
```

- [ ] **Step 2: Rodar e ver a falha**

Run: `uv run --with pyyaml --with pytest pytest tools/reports/tests/test_drivers.py -q`
Expected: FAIL, `slot_rows` não existe.

- [ ] **Step 3: Escrever `num`, `slot_rows`, `speed_rows` e `quality_table`**

- `model`: `name`, depois `` `repo` @ `rev` `` (o campo `pack` troca o repositório, e `pack_note` entra entre parênteses), depois ` + LoRA <texto do catálogo>` quando `lora` é um id.
- `memory`: só o valor de `catalog.weights[id].memory` para a engine exata do slot.
- `detail`: launch, porta, effort com a origem, sampling com a origem, contexto, draft, e `note` no fim.
- `speed_rows`: uma linha por medida; um slot com `weights` e `speed` vazio dá uma linha `not recorded`; o rollback entra no fim.
- A coluna `Source` da qualidade junta `sources` com vírgula.

- [ ] **Step 4: Rodar os testes**

Run: `uv run --with pyyaml --with pytest pytest tools/reports/tests/test_drivers.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tools/reports/drivers.py tools/reports/tests/test_drivers.py
git commit -m "feat(reports): build the slot, speed and quality rows of a driver"
```

---

### Task 3: Tabelas geradas em `docs/official-drivers.md`

**Files:**
- Modify: `tools/reports/drivers.py`, `docs/official-drivers.md`
- Test: `tools/reports/tests/test_drivers.py`

**Interfaces:**
- Consumes: `slot_rows`, `speed_rows`, `quality_table`.
- Produces: `drivers.DOC: Path` (`docs/official-drivers.md`); `drivers.doc_blocks(data: dict) -> dict[str, str]` com as chaves `kinds` e, por driver, `slots-<id>`, `speed-<id>`, `quality-<id>`; `drivers.write_doc(doc: str, blocks: dict[str, str]) -> str`; `drivers.main(argv: list[str] | None = None) -> int` com `--check`.
- Marcador: `<!-- drivers:<nome>:start (tools/reports/drivers.py) -->` e `<!-- drivers:<nome>:end -->`.

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_doc_blocks_are_markdown_tables():
    blocks = drivers.doc_blocks(DATA)
    assert set(blocks) == {"kinds", "slots-big", "speed-big", "quality-big"}
    assert blocks["slots-big"].startswith("| Slot | Model and version | Quantization | Engine | Disk | Memory |\n|---|")
    assert "| 2. Reduced thinking | Big Swift 1.5 · `o/r` @ `0142554` (daily driver) |" in blocks["slots-big"]
    assert "- Slot 2: launch `~/serve.sh <slot>`" in blocks["slots-big"]
    assert "[`bench/a.md`](../bench/a.md)" in blocks["speed-big"]


def test_write_doc_changes_only_the_text_between_the_markers():
    doc = "intro\n<!-- drivers:kinds:start (tools/reports/drivers.py) -->\nold\n<!-- drivers:kinds:end -->\nprose\n"
    out = drivers.write_doc(doc, {"kinds": "new"})
    assert out == doc.replace("old", "new") and drivers.write_doc(out, {"kinds": "new"}) == out


def test_write_doc_fails_when_a_marker_is_missing():
    with pytest.raises(SystemExit, match="drivers:kinds:start"):
        drivers.write_doc("no markers", {"kinds": "new"})


def test_the_document_of_the_repository_is_current():
    data = yaml.safe_load(drivers.DATA.read_text(encoding="utf-8"))
    doc = drivers.DOC.read_text(encoding="utf-8")
    assert drivers.write_doc(doc, drivers.doc_blocks(data)) == doc
```

- [ ] **Step 2: Rodar e ver a falha**

Run: `uv run --with pyyaml --with pytest pytest tools/reports/tests/test_drivers.py -q`
Expected: FAIL, `doc_blocks` não existe.

- [ ] **Step 3: Escrever `doc_blocks`, `write_doc` e `main`**

- A linha do rollback é a última da tabela `slots-<id>`.
- Abaixo da tabela de slots: um item de lista por slot com o `detail`.
- Uma fonte vira link relativo ao documento (`../bench/...`).
- As etiquetas de `tags` saem entre parênteses depois do modelo. A `note` de uma linha de qualidade sai em uma linha abaixo da tabela.
- `main`: roda `problems`; com erro, imprime `error: ...` e retorna 1. Sem `--check`, escreve o documento. Com `--check`, retorna 1 e imprime `error: docs/official-drivers.md is stale; run: uv run tools/reports/drivers.py`.

- [ ] **Step 4: Pôr os marcadores em `docs/official-drivers.md`**

Troque cada tabela atual por um par de marcadores vazio, no mesmo lugar:

| Tabela atual | Marcador |
| --- | --- |
| Os três tipos de slot (linhas 7 a 11) | `kinds` |
| Slots do Qwen4 e a frase "All three slots: ..." acima dela | `slots-qwen4` |
| "Measured from 2026-12-17 to 2026-12-21" | `quality-qwen4` |
| Slots do Flash-Next e a tabela "Rollback driver" | `slots-flashnext` |
| Slot 3 contra slot 2 do Flash-Next | `quality-flashnext` |

Ponha `speed-qwen4` e `speed-flashnext` logo depois da tabela de qualidade de cada driver, com uma linha `Speed:` acima. Mantenha o título "Rollback driver of Flash-Next (no slot)" e a prosa dele; a tabela dele some, porque a linha está em `slots-flashnext`. Não mude nenhuma outra frase.

- [ ] **Step 5: Gerar e conferir que nenhum valor se perdeu**

Run: `uv run tools/reports/drivers.py && git status --short && git diff HEAD -- docs/official-drivers.md`
Expected: só `docs/official-drivers.md` muda.

No diff, compare as tabelas antigas com as novas, célula por célula. Cada valor antigo aparece no documento novo, exceto as cinco notas de "Right answers", que são as reavaliadas. Um valor que sumiu vai para o `note` do slot no bloco.

- [ ] **Step 6: Rodar os testes e o check**

Run: `uv run --with pyyaml --with pytest pytest tools/reports/tests/test_drivers.py -q && uv run tools/reports/drivers.py --check`
Expected: PASS e saída 0. Uma segunda execução de `uv run tools/reports/drivers.py` não muda nada (`git status --short` igual).

- [ ] **Step 7: Listar as frases escritas à mão com a nota antiga**

Run: `grep -nE "fewer right answers|of 264|16 lost|232|237|241|227|238|234" docs/official-drivers.md`
Guarde a lista das frases fora dos marcadores. Não as reescreva. Ela vai no relatório final ao usuário (Task 6).

- [ ] **Step 8: Commit**

```bash
git add tools/reports/drivers.py tools/reports/tests/test_drivers.py docs/official-drivers.md
git commit -m "feat(docs): generate the slot tables of official-drivers.md"
```

---

### Task 4: A página e a seção "Full stack"

**Files:**
- Modify: `tools/reports/drivers.py`, `tools/reports/stack.py`, `tools/reports/stacks.yaml`, `tools/reports/tests/test_stack.py`
- Create: `reports/official-drivers.html` (gerado)
- Test: `tools/reports/tests/test_drivers.py`, `tools/reports/tests/test_stack.py`

**Interfaces:**
- Consumes: `slot_rows`, `speed_rows`, `quality_table`, `write_doc`.
- Produces: `stack.driver_page(drivers: dict) -> dict` com `effort: str` e `rows: list[dict]`; `stack.load(path: Path = DATA) -> dict`, que lê o YAML e troca cada entrada de `pages` com `rows: drivers` por `{**driver_page(data["drivers"]), **entrada sem rows}`.
- Produces: `drivers.PAGE = "official-drivers.html"`; `drivers.html_page(data: dict) -> str`, a página sem os blocos de `stack.py`.

- [ ] **Step 1: Escrever os testes que falham**

Em `test_stack.py`:

```python
def test_a_page_can_take_its_rows_from_the_drivers_block():
    slot = {"name": "S", "weights": "w", "effort": {"value": "xhigh", "origin": "Splash default"},
            "speed": [{"context": "32K", "engine": "Splash 0.9", "effort": "high"}]}
    block = {"kinds": {"base": {"n": 1, "label": "Base"}, "reduced": {"n": 2, "label": "Reduced thinking"}},
             "list": [{"id": "big", "name": "Big", "engine": "Splash 1.0", "slots": {"base": {"gap": "none"}, "reduced": slot},
                       "rollback": {**slot, "engine": "mlx-serve 1.0", "lora": "l", "speed": []}}]}
    page = stack.driver_page(block)
    assert page["rows"] == [
        {"model": "Big, slot 2 (Reduced thinking)", "weights": "w", "engine": "Splash 1.0", "effort": "`xhigh`, Splash default"},
        {"model": "Big, slot 2, speed at 32K", "weights": "w", "engine": "Splash 0.9", "effort": "`high`"},
        {"model": "Big, rollback driver (no slot)", "weights": "w", "lora": "l", "engine": "mlx-serve 1.0", "effort": "`xhigh`, Splash default"}]
    assert "`xhigh`" in page["effort"] and "Big" in page["effort"]
```

Troque também, em `test_every_report_of_the_repository_is_current`, `yaml.safe_load(stack.DATA.read_text(...))` por `stack.load()`.

Em `test_drivers.py` (`stack = drivers.stack`, o módulo que `drivers.py` importa):

```python
def test_the_page_has_the_sections_in_order_and_escapes_its_text():
    out = drivers.html_page(DATA)
    order = [out.index(x) for x in ("<header", "Official drivers of the rig", "</header>", 'id="slots"', 'id="big"', 'id="speed"', 'id="quality"', 'id="links"', "<footer")]
    assert order == sorted(order)
    assert "Big &amp; Co" in out and "<code>~/serve.sh &lt;slot&gt;</code>" in out
    assert ">daily driver<" in out and ">no safety<" in out and "No file on the rig." in out
    assert "not recorded" in out and "41.8 GB (Splash 1.0)" in out and "2026-12-23" in out


def test_the_page_of_the_repository_is_current():
    data = stack.load()
    page = (drivers.ROOT / "reports" / drivers.PAGE).read_text(encoding="utf-8")
    assert stack.strip(page) == drivers.html_page(data)
```

- [ ] **Step 2: Rodar e ver a falha**

Run: `uv run --with pyyaml --with pytest pytest tools/reports/tests -q`
Expected: FAIL, `driver_page` e `html_page` não existem.

- [ ] **Step 3: Escrever `stack.driver_page` e `stack.load`**

- Uma linha por slot com `weights`, na ordem de `kinds`; o slot com `gap` não dá linha. `lora` só quando o slot tem.
- Uma linha extra por grupo de medidas de `speed` cuja engine é diferente da engine do slot, com os contextos unidos por " and ".
- `effort` da página: uma frase por driver, com o valor entre crases e a origem quando ela não é `launcher`.
- `main` de `stack.py` passa a usar `load()`.

- [ ] **Step 4: Escrever `drivers.html_page` e ligar em `main`**

- Um documento HTML completo, em inglês, com `<header>`, `<main>` e `<footer>`. Copie os tokens `:root`, o tema escuro e as classes base (`.wrap`, `.eyebrow`, `.chips`, `.chip`, `button.theme`, tabelas) de `reports/qwen4-rig-card.html` para uma constante `CSS`. O botão de tema usa o mesmo script dessa página.
- Ordem: cabeçalho (título "Official drivers of the rig", máquina de `catalog.machine`, `updated`, uma frase que define o slot); `#slots` com a tabela de `kinds`; uma seção por driver (`id` do driver) com a tabela de slots, as etiquetas e a lista de `detail`; `#speed`; `#quality` com a `note` das notas reavaliadas; `#links`.
- Todo texto passa por `stack.code()`. Um `href` para um arquivo fora de `reports/` aponta para `https://github.com/snagnever/macstudio-local-llm/blob/main/<caminho>`.
- As tabelas rolam na horizontal dentro de um contêiner em telas estreitas.
- `main`: escreve `stack.render(html_page(data), data["pages"][PAGE], data["catalog"])` em `reports/official-drivers.html`. Com `--check`, compara com o arquivo e imprime `error: reports/official-drivers.html is stale; run: uv run tools/reports/drivers.py`.
- `main` usa `stack.load()`.

- [ ] **Step 5: Adicionar a página em `pages`**

```yaml
  official-drivers.html:
    rows: drivers
    sampling: *vendor
```

- [ ] **Step 6: Gerar e rodar tudo**

Run: `uv run tools/reports/drivers.py && uv run --with pyyaml --with pytest pytest tools/reports/tests -q && uv run tools/reports/stack.py --check && uv run tools/reports/drivers.py --check`
Expected: PASS; `stack.py --check` imprime `0 stale`; `drivers.py --check` sai com 0.

- [ ] **Step 7: Ver a página no navegador**

Abra `reports/official-drivers.html`. Confira: as duas tabelas de slots com as sete linhas do spec; "not recorded" nos slots 2 e 3 do Qwen4 em "Speed"; a seção "Full stack" no fim; tema claro e escuro; largura de 375 px sem texto cortado.

- [ ] **Step 8: Commit**

```bash
git add tools/reports/drivers.py tools/reports/stack.py tools/reports/stacks.yaml tools/reports/tests reports/official-drivers.html
git commit -m "feat(reports): add the official drivers page"
```

---

### Task 5: Site, CI e instruções

**Files:**
- Modify: `reports/index.html`, `reports/README.md`, `.github/workflows/reports.yml`, `AGENTS.md`, `docs/official-drivers.md`

**Interfaces:**
- Consumes: `uv run tools/reports/drivers.py --check` (Task 4).

- [ ] **Step 1: Card em `reports/index.html`**

Uma seção nova antes de `<section class="block" id="campaigns">`, com a forma da seção `#campaigns`:

- `id="drivers"`, título `Official drivers`, nota `The models that the rig serves today: two drivers, three slots each.`
- Um card para `official-drivers.html`: `c-title` "Official drivers of the rig"; `c-desc` "Which weights run in each slot of the two official drivers, with revision, quantization, engine, size, prefill and decode speed, and quality scores."; `c-meta` `2026-12-24` e `official-drivers.html`.
- `<a href="#drivers">Official drivers</a>` como primeiro link do `<nav class="jump">`.

- [ ] **Step 2: Linha em `reports/README.md`**

Uma linha na tabela dos relatórios, com a forma das outras: o arquivo, o que ele mostra, e "generated by `tools/reports/drivers.py` from the `drivers` block of `tools/reports/stacks.yaml`".

- [ ] **Step 3: CI**

Em `.github/workflows/reports.yml`: adicione `'docs/official-drivers.md'` e `'tools/scripts/rig-drivers/manifest.tsv'` às duas listas `paths`, e o passo `- run: uv run tools/reports/drivers.py --check` depois do passo de `stack.py`.

- [ ] **Step 4: Instruções**

- `AGENTS.md`, seção "Official drivers: three slots, protected files": depois do primeiro parágrafo, diga que os dados dos slots estão no bloco `drivers` de `tools/reports/stacks.yaml`, que `uv run tools/reports/drivers.py` escreve `reports/official-drivers.html` e as tabelas de `docs/official-drivers.md`, e que o texto entre os marcadores `drivers:` não é editado à mão.
- `docs/official-drivers.md`, "How to change a slot": o passo 2 fica "The user decides. Record the decision in the `drivers` block of `tools/reports/stacks.yaml`, in the prose of this document and in the model card. Run `uv run tools/reports/drivers.py`." O passo 3 ganha "The test of `tools/reports/tests/test_drivers.py` fails until the revisions of `manifest.tsv` and of the block agree."

- [ ] **Step 5: Verificar**

Run: `uv run --with pyyaml --with pytest pytest tools/reports/tests -q && uv run tools/reports/stack.py --check && uv run tools/reports/drivers.py --check && grep -c 'href="official-drivers.html"' reports/index.html`
Expected: PASS, saída 0 nos dois checks, e `1`.

- [ ] **Step 6: Commit**

```bash
git add reports/index.html reports/README.md .github/workflows/reports.yml AGENTS.md docs/official-drivers.md
git commit -m "docs(reports): link the official drivers page and check it in CI"
```

---

### Task 6: Backlog e fechamento

**Files:**
- Modify: `bench/backlog.yaml`, `reports/campaigns.json`, `reports/campaigns.html`

- [ ] **Step 1: Item no backlog**

Invoque a skill `campaign-manifest` e adicione um item:

- `id: official-slots-speed`; `track`: o mesmo de `bench/qwen4-q8-speed-2026-12/campaign.yaml`; `created: '2026-12-24'`.
- `title`: "Prefill and decode speed of every official slot, one protocol".
- `question`: "What are the cold prefill and the decode speed of each official slot at 32K, 128K and 256K, on the engine of the slot?"
- Modelos e runtimes: os packs dos slots 2 e 3 do Qwen4, dos slots 2 e 3 do Flash-Next no Splash 1.8.2, e o rollback no mlx-serve 26.10.3.
- Referências: `docs/official-drivers.md`, `reports/official-drivers.html` e `bench/qwen4-q8-speed-2026-12/`, com a nota de que essa campanha já cobre o slot 1 do Qwen4.

- [ ] **Step 2: Reconstruir o painel**

Run: `uv run tools/campaigns/build.py && git status --short`
Expected: mudam `bench/backlog.yaml`, `reports/campaigns.json` e `reports/campaigns.html`.

- [ ] **Step 3: Verificação final**

Run: `uv run --with pyyaml --with pytest pytest tools/reports/tests -q && uv run tools/reports/stack.py --check && uv run tools/reports/drivers.py --check && git diff origin/main --stat -- tools/scripts/rig-drivers/ 'tools/scripts/serve-*'`
Expected: PASS, saída 0 nos dois checks, e nenhum arquivo no `diff` dos launchers e do `manifest.tsv`.

- [ ] **Step 4: Commit**

```bash
git add bench/backlog.yaml reports/campaigns.json reports/campaigns.html
git commit -m "bench(backlog): add the speed test of the official slots"
```

- [ ] **Step 5: Relatório ao usuário**

Entregue: o caminho da página; os cinco totais reavaliados com a conta; a lista de frases da Task 3, Step 7, que ainda citam a nota antiga; as lacunas "not recorded"; e o que não foi verificado. Não abra PR nem faça push sem o pedido do usuário.
