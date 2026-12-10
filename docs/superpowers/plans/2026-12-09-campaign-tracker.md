# Painel de campanhas — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Um `campaign.yaml` por diretório de `bench/`, um backlog, um gerador validado no CI e a página `reports/campaigns.html` com as abas Tabela, Kanban e Linha do tempo.

**Architecture:** Módulos Python em `tools/campaigns/` leem e validam os manifestos, montam um índice JSON e embutem esse índice num template HTML autocontido. As saídas (`reports/campaigns.json`, `reports/campaigns.html`) são geradas localmente e commitadas. Um workflow novo roda `build.py --check` e os testes.

**Tech Stack:** Python 3.11+, PyYAML (só via cabeçalho PEP 723 e `uv run`), pytest, HTML/CSS/JavaScript puro, GitHub Actions com `astral-sh/setup-uv`.

**Spec:** [docs/superpowers/specs/2026-12-09-campaign-tracker-design.md](../specs/2026-12-09-campaign-tracker-design.md)

## Global Constraints

- Worktree: `/Users/vitor/LocalProjects/macstudio-local-llm/.claude/worktrees/campaign-tracker`, branch `worktree-campaign-tracker`. Todos os comandos rodam nesse diretório.
- Dependências: biblioteca padrão mais PyYAML. Nenhuma outra. Scripts executáveis declaram `# /// script` com `requires-python = ">=3.11"` e `dependencies = ["pyyaml>=6"]`.
- Comando de testes: `uv run --with pyyaml --with pytest pytest tools/campaigns/tests -q`.
- Comando de geração: `uv run tools/campaigns/build.py`. Modo de checagem: `uv run tools/campaigns/build.py --check`.
- Status, verbatim: `idea`, `proposed`, `approved`, `running`, `blocked`, `done`, `abandoned`, `superseded`, `unknown`, `standing`. `idea` só vale no backlog.
- Trilhas, verbatim: `flash-next`, `dense-27b`, `harness`, `runtime`, `cross-model`, `model-eval`.
- Máquinas: `rig`, `client`, `both`.
- Datas no formato `AAAA-MM-DD`.
- Campos de texto dos manifestos (`title`, `question`, `verdict`, `notes`) em inglês. Código, comentários, mensagens de erro e commits em inglês. Assunto de commit no formato `<type>(<scope>): <summary>`. Todo commit termina com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- A página carrega recursos externos só de `fonts.googleapis.com`, `fonts.gstatic.com` e `cdn.jsdelivr.net`, com versão fixa. Sem esses recursos, a página continua legível: os ícones somem e a fonte cai para `ui-monospace`. Tokens de cor, fontes e tema copiados do `<style>` de `reports/index.html`. (Revisado em 2026-12-10: a regra original proibia todo recurso externo.)
- As saídas geradas não contêm a data da geração. Assim o `--check` dá o mesmo resultado em qualquer dia. A página calcula "hoje" no navegador. (Isto refina o desenho, que dizia "até a data da geração".)
- `git add` sempre com caminhos explícitos. Nunca `git add -A` nem `git add .`: o diretório `.superpowers/` dos mockups não entra no git.
- Repositório no GitHub: `snagnever/macstudio-local-llm`, branch padrão `main`.

## Review Focus

1. **Coerção de tipos do YAML.** O PyYAML lê `2026-12-08` como `date` e `verdict: no` como `False`. Esperado: datas normalizadas para string ISO; um campo de texto que não é string gera erro com arquivo e campo. Teste na Task 1.
2. **`--check` estável entre dias.** Esperado: duas gerações em dias diferentes produzem bytes iguais. Teste na Task 2.
3. **Entradas de `bench/` que não são campanhas.** O próprio `bench/backlog.yaml`, diretórios ocultos, `__pycache__`. Esperado: só subdiretórios diretos cujo nome não começa com `.` ou `_` precisam de manifesto. Teste na Task 2.
4. **Texto com `</script>` num manifesto.** Esperado: a página continua válida, porque o JSON embutido escapa `</`. Teste na Task 3.
5. **Manifesto mínimo.** Uma campanha `unknown` sem `started`, `metrics`, `links` nem `parts`. Esperado: o índice preenche listas vazias e `null`, e a página mostra a linha sem erro no console. Teste na Task 2 (índice) e verificação na Task 4 (página).

## Execution Models

O orquestrador (a sessão principal) despacha cada task para um subagente com o modelo abaixo, em sequência, porque as tasks commitam no mesmo worktree. Depois de cada task, o orquestrador roda os testes e lê o diff antes de despachar a próxima. A regra de escolha: `haiku` para trabalho mecânico que o plano já determina; `sonnet` para código com várias regras ou para julgamento guiado por regras explícitas; `opus` só para a revisão final da branch inteira.

| Task | Modelo | Motivo |
| --- | --- | --- |
| 1. Esquema e validação | sonnet | Muitas regras por status e casos de tipo do YAML; os testes estão definidos |
| 2. Carga, índice, `build.py` | sonnet | Três módulos com interfaces exatas e o modo `--check` |
| 3. Página: estrutura, filtros, Tabela, card | sonnet | JavaScript de estado, hash e filtros; HTML no padrão do site |
| 4. Página: Kanban e Linha do tempo | sonnet | Cálculo de escala e regras de barra. A verificação no navegador (Step 5) fica com o orquestrador |
| 5. Workflow de CI | haiku | O YAML está pronto no plano |
| 6. Script de backfill | sonnet | Regex, git e mapeamento de status com casos de teste |
| 7. Revisão do backfill | sonnet | A busca de evidência é mecânica; a regra "sem evidência → `unknown`" remove o julgamento difícil, e o usuário revisa a lista. Um subagente por lote, em sequência. O orquestrador confere por amostra cada status inferido |
| 8. Documentação e skill | sonnet | O texto do AGENTS.md e da skill orienta outros agentes; a redação importa |
| 9. Verificação final | orquestrador + revisor opus | O orquestrador roda os Steps 1 a 4; um revisor `opus` novo lê a branch inteira contra o desenho |

---

### Task 1: Esquema e validação de um manifesto

**Model:** sonnet

**Files:**
- Create: `tools/campaigns/schema.py`
- Create: `tools/campaigns/tests/conftest.py`
- Test: `tools/campaigns/tests/test_schema.py`

**Interfaces:**
- Produces:
  - `STATUSES: tuple[str, ...]`, `TRACKS: tuple[str, ...]`, `MACHINES: tuple[str, ...]` com os valores das Global Constraints.
  - `@dataclass(frozen=True) class Issue: level: str  # "error" | "warning"; path: str; message: str`, com `__str__` → `"{level}: {path}: {message}"`.
  - `normalize(raw: dict) -> dict`: converte `date`/`datetime` em string ISO, preenche os padrões (`models`, `runtimes`, `metrics`, `depends_on`, `parts` → `[]`; `links` → dict com `plans`, `reports`, `demos`, `prs`, `references` → `[]` e `summary`, `branch` → `None`; `started`, `finished`, `question`, `verdict`, `superseded_by`, `machine` → `None`; `notes` → `""`). Não altera o dict recebido.
  - `validate_campaign(data: dict, campaign_dir: Path, reports_dir: Path, where: str) -> list[Issue]`: recebe o dict já normalizado. `where` é o caminho exibido nas mensagens (`bench/<id>/campaign.yaml`).
  - `validate_backlog_item(data: dict, where: str) -> list[Issue]`.

- [ ] **Step 1: Escrever `conftest.py`** que insere `tools/campaigns` no `sys.path` e oferece a fixture `make_campaign(tmp_path)`: cria `tmp_path/bench/<id>/` com `plan.md` e `results/summary.md`, e `tmp_path/reports/` com `x.html`. Ela devolve `(campaign_dir, reports_dir)`.

- [ ] **Step 2: Escrever os testes que falham**

```python
VALID_DONE = {"id": "c1", "title": "T", "status": "done", "track": "runtime",
              "created": date(2026, 12, 1), "started": date(2026, 12, 2), "finished": date(2026, 12, 3),
              "verdict": "It passes.", "links": {"plans": ["plan.md"], "summary": "results/summary.md",
              "reports": ["x.html"]}}

def test_valid_done_has_no_errors(make_campaign): ...          # validate(normalize(VALID_DONE)) == []
def test_normalize_turns_dates_into_iso_strings(): ...         # normalize(VALID_DONE)["created"] == "2026-12-01"
def test_normalize_fills_defaults(): ...                       # minimal dict → metrics == [], links["prs"] == [], notes == ""
def test_id_must_match_directory(make_campaign): ...           # id "other" → error mentioning "id"
def test_unknown_status_and_track_are_errors(make_campaign): ...   # status "closed", track "misc" → 2 errors
def test_idea_is_not_a_campaign_status(make_campaign): ...
def test_done_requires_started_finished_verdict_and_plan_or_summary(make_campaign): ...  # 4 errors when all missing
def test_running_requires_started(make_campaign): ...
def test_abandoned_requires_verdict(make_campaign): ...
def test_superseded_requires_superseded_by(make_campaign): ...
def test_unknown_needs_only_base_fields(make_campaign): ...    # {id,title,status:"unknown",track,created} → []
def test_dates_must_be_ordered(make_campaign): ...             # finished < started → error
def test_bad_date_string_is_an_error(make_campaign): ...       # created "Dec 2026" → error
def test_text_field_must_be_string(make_campaign): ...         # verdict False (YAML "no") → error naming "verdict"
def test_missing_link_targets_are_errors(make_campaign): ...   # plans ["nope.md"], reports ["nope.html"] → 2 errors
def test_machine_must_be_known(make_campaign): ...
def test_metric_needs_name_value_unit(make_campaign): ...      # {"name": "TPS"} → error
def test_part_plan_must_exist(make_campaign): ...              # parts [{"plan": "plan-x.md", "title": "X", "status": "done"}] → error
def test_backlog_item_valid_and_invalid(): ...                 # needs id,title,track,created,question; status, if present, must be "idea"
```

Cada teste escreve as asserções com os valores acima: número de issues com `level == "error"` e um trecho da mensagem.

- [ ] **Step 3: Rodar e ver falhar.** `uv run --with pyyaml --with pytest pytest tools/campaigns/tests/test_schema.py -q` → FAIL, `ModuleNotFoundError: schema`.

- [ ] **Step 4: Implementar `schema.py`.** Regras do desenho, seção "Campos obrigatórios por status": sempre `id`, `title`, `status`, `track`, `created`; `running`/`blocked` + `started`; `done` + `started`, `finished`, `verdict` e (`links.summary` ou `links.plans` não vazio); `abandoned` + `verdict`; `superseded` + `superseded_by`. Caminhos de `links.plans`, `links.summary`, `links.demos` e `parts[].plan` relativos a `campaign_dir`; `links.reports` relativos a `reports_dir`. `metrics[]` exige `name` (str), `value` (int, float ou str) e `unit` (str); `context` opcional. `parts[]` exige `plan`, `title`, `status` (de `STATUSES`, sem `idea`); `verdict` opcional. `prs` são inteiros. Datas validadas com `date.fromisoformat`.

- [ ] **Step 5: Rodar e ver passar.** Mesmo comando → todos PASS.

- [ ] **Step 6: Commit.**

```bash
git add tools/campaigns/schema.py tools/campaigns/tests/conftest.py tools/campaigns/tests/test_schema.py
git commit -m "feat(campaigns): manifest schema and per-campaign validation"
```

### Task 2: Carga, checagens cruzadas, índice JSON e CLI `build.py`

**Model:** sonnet

**Files:**
- Create: `tools/campaigns/load.py`
- Create: `tools/campaigns/index.py`
- Create: `tools/campaigns/build.py`
- Create: `tools/campaigns/template.html` (provisório: só `<script type="application/json" id="campaigns-data"><!-- CAMPAIGNS_JSON --></script>`; a Task 3 substitui)
- Test: `tools/campaigns/tests/test_load.py`, `tools/campaigns/tests/test_index.py`, `tools/campaigns/tests/test_build.py`

**Interfaces:**
- Consumes: `normalize`, `validate_campaign`, `validate_backlog_item`, `Issue` (Task 1).
- Produces:
  - `load.campaign_dirs(repo_root: Path) -> list[Path]`: subdiretórios diretos de `bench/`, nome sem `.` ou `_` inicial, ordenados.
  - `load.load_all(repo_root: Path) -> tuple[list[dict], list[dict], list[Issue]]`: campanhas normalizadas, itens do backlog normalizados (com `status = "idea"`), e todos os issues: manifesto ausente, YAML inválido, validação de cada arquivo, e `cross_check`. `bench/backlog.yaml` ausente = backlog vazio. Formato do backlog: `{"ideas": [ ... ]}`.
  - `load.cross_check(campaigns: list[dict], backlog: list[dict]) -> list[Issue]`: ids únicos entre campanhas e backlog; `depends_on` e `superseded_by` apontam para ids de campanha; avisos (`level="warning"`) para valores de `models`/`runtimes` que colidem após `lower()` e remoção de `-`, `_`, espaço e `.`.
  - `index.build_index(campaigns: list[dict], backlog: list[dict]) -> dict` com o formato abaixo.
  - `index.dump_json(index: dict) -> str`: `json.dumps(index, indent=2, ensure_ascii=False) + "\n"`.
  - `index.render_html(index: dict, template: str) -> str`: troca `<!-- CAMPAIGNS_JSON -->` pelo JSON compacto com `</` escapado como `<\/`.
  - `build.main(argv: list[str] | None = None) -> int`: flags `--check` e `--repo-root` (padrão: dois níveis acima de `build.py`). Códigos de saída: `0` ok; `1` há issue `error`; `2` (só com `--check`) saída ausente ou diferente. Avisos vão para stderr e não mudam o código. Sem `--check`, escreve `reports/campaigns.json` e `reports/campaigns.html` e imprime o número de campanhas e de ideias.

Formato do índice (`schema_version` = 1, sem data de geração):

```json
{"schema_version": 1,
 "statuses": ["idea", "proposed", "..."], "tracks": ["flash-next", "..."],
 "campaigns": [{"id": "...", "title": "...", "status": "...", "track": "...",
   "created": "...", "started": null, "finished": null, "question": null, "verdict": null,
   "models": [], "runtimes": [], "machine": null, "metrics": [], "parts": [],
   "depends_on": [], "superseded_by": null, "notes": "",
   "source": "bench/<id>/campaign.yaml",
   "links": [{"kind": "plan|summary|report|demo|pr|branch|reference", "label": "...", "href": "..."}]}],
 "backlog": [{"id": "...", "title": "...", "status": "idea", "track": "...", "created": "...",
   "question": "...", "models": [], "runtimes": [], "notes": "",
   "links": [{"kind": "reference", "label": "...", "href": "..."}]}]}
```

Regras de `links`: arquivo do repositório → `https://github.com/snagnever/macstudio-local-llm/blob/main/bench/<id>/<path>`; demo (diretório) → `.../tree/main/bench/<id>/<path>`; relatório → `<arquivo>.html` (relativo, mesma pasta do site); PR → `.../pull/<n>`, label `#<n>`; branch → `.../tree/<branch>`; referência → a URL, label = host. Ordem das campanhas: `finished or started or created` decrescente, depois `id`.

- [ ] **Step 1: Escrever os testes que falham**

```python
# test_load.py
def test_campaign_dirs_skip_files_hidden_and_underscore(tmp_path): ...   # bench/a/, bench/.x/, bench/_y/, bench/__pycache__/, bench/backlog.yaml → [a]
def test_missing_manifest_is_an_error(tmp_path): ...                      # message contains "missing campaign.yaml"
def test_invalid_yaml_is_an_error_not_a_crash(tmp_path): ...
def test_missing_backlog_means_empty(tmp_path): ...
def test_duplicate_id_between_campaign_and_backlog(tmp_path): ...
def test_dangling_superseded_by_and_depends_on(tmp_path): ...             # 2 errors
def test_near_duplicate_model_names_warn(tmp_path): ...                   # "Qwen3.8-Flash-Next" vs "qwen3.8 flash next" → 1 warning, 0 errors
# test_index.py
def test_minimal_unknown_campaign_gets_all_defaults(): ...                # every key of the format present; lists empty
def test_links_are_resolved(): ...                                        # summary → blob URL, report "x.html" → "x.html", pr 96 → ".../pull/96" label "#96"
def test_campaigns_sorted_newest_first(): ...
def test_render_html_escapes_script_close(): ...                          # notes "</script>" → output has no "</script>" before the template's own closing tag
# test_build.py
def test_build_writes_outputs_and_check_passes(tmp_path): ...             # main(["--repo-root", str(tmp_path)]) == 0, then main([... "--check"]) == 0
def test_check_detects_stale_output(tmp_path): ...                        # edit a manifest title → --check returns 2
def test_check_fails_on_errors(tmp_path): ...                             # remove a manifest → returns 1
def test_output_is_identical_on_different_days(tmp_path, monkeypatch): ... # build, patch date.today / time to +30 days, build again → same bytes
```

Os testes de `build` copiam `tools/campaigns/template.html` para o `tmp_path` ou passam o template pelo caminho real do módulo; o executor escolhe.

- [ ] **Step 2: Rodar e ver falhar.** `uv run --with pyyaml --with pytest pytest tools/campaigns/tests -q` → FAIL nos módulos novos.

- [ ] **Step 3: Implementar `load.py`, `index.py` e `build.py`.** `build.py` começa com o cabeçalho PEP 723 das Global Constraints, insere o próprio diretório no `sys.path` e lê `template.html` ao lado dele. YAML com `yaml.safe_load`.

- [ ] **Step 4: Rodar e ver passar.** Mesmo comando → todos PASS.

- [ ] **Step 5: Commit.**

```bash
git add tools/campaigns/load.py tools/campaigns/index.py tools/campaigns/build.py tools/campaigns/template.html tools/campaigns/tests/test_load.py tools/campaigns/tests/test_index.py tools/campaigns/tests/test_build.py
git commit -m "feat(campaigns): load manifests, cross-check, build the JSON index"
```

### Task 3: Página — estrutura, filtros, Tabela e card no índice do site

**Model:** sonnet

**Files:**
- Modify: `tools/campaigns/template.html` (página completa)
- Create: `tools/campaigns/tests/fixtures/` (um mini-repo: 4 campanhas — `done` com métricas, partes e links; `running`; `superseded`; `unknown` mínima — e um `backlog.yaml` com 1 ideia)
- Modify: `reports/index.html` (seção e link na nav)
- Test: `tools/campaigns/tests/test_page.py`

**Interfaces:**
- Consumes: `render_html`, `build_index`, `load_all` (Task 2); o formato do índice.
- Produces (para a Task 4): no template, o objeto global `window.CT` com `data` (o índice), `state` (`{tab, q, status, track, model, runtime, closed}`), `filtered(): list` (campanhas que passam nos filtros), `render(): void` (redesenha a aba ativa), e o registro `CT.views = {table, kanban, timeline}`, cada um uma função `(rootEl, campaigns, backlog) => void`. IDs do DOM: `#q`, `#f-status`, `#f-track`, `#f-model`, `#f-runtime`, `#f-closed` (checkbox), botões `[data-tab="table|kanban|timeline"]`, painéis `#view-table`, `#view-kanban`, `#view-timeline`.

- [ ] **Step 1: Escrever os testes que falham** em `test_page.py`, gerando a página do fixture com `render_html(build_index(*load_all(fixture)[:2]), template)`:

```python
def test_page_embeds_parsable_json(): ...          # extract #campaigns-data, json.loads, 4 campaigns, 1 backlog item
def test_page_has_controls_tabs_and_panels(): ...  # every DOM id above present; data-tab buttons for the 3 tabs
def test_page_loads_only_allowed_hosts(): ...      # every external src= / href= of <script>/<link> is on an allowed host
def test_page_has_light_and_dark_tokens(): ...     # contains "--plane:#f9f9f7" and "prefers-color-scheme: dark"
def test_site_index_links_the_dashboard(): ...     # reports/index.html has <a href="#campaigns"> first in nav.jump and <section class="block" id="campaigns"> with href="campaigns.html"
```

- [ ] **Step 2: Rodar e ver falhar.** `uv run --with pyyaml --with pytest pytest tools/campaigns/tests/test_page.py -q` → FAIL.

- [ ] **Step 3: Escrever a página em `template.html`.** Cabeçalho no padrão do `index.html`: eyebrow `CAMPAIGNS`, título `Benchmark campaigns`, subtítulo de uma frase, botão de tema. Barra de controles acima das abas. Estado lido do hash e escrito no hash a cada mudança (`#tab=kanban&status=running`); valores desconhecidos no hash são ignorados; sem `tab`, abre `table`. Os selects de modelo, runtime e trilha são preenchidos a partir dos dados. A busca casa título, id, modelos e runtimes, sem diferenciar caixa. **Tabela:** colunas Status, Campaign (título e id em mono), Period (`started or created` → `finished`, em `mmm AAAA`), Verdict, Links. Clique na linha alterna uma linha de detalhe com pergunta, métricas (`valor unidade` em destaque, nome e contexto abaixo), modelos, runtimes, máquina, partes, depende-de, substituída-por, notas e todos os links. Linha vazia com o texto "No campaign matches the filters." quando o filtro zera. As abas Kanban e Linha do tempo mostram um placeholder até a Task 4.

- [ ] **Step 4: Adicionar o card no `reports/index.html`.** Link `<a href="#campaigns">Campaigns</a>` como o primeiro da `nav.jump`. Nova `<section class="block" id="campaigns">` antes de `#flashnext`, com `h2.sec` "Campaigns", uma `s-note` de uma frase e um `<a class="card" style="--c:var(--s3)" href="campaigns.html">` no formato dos cards vizinhos: `c-title` "Campaign tracker", `c-desc` de uma ou duas frases em inglês, `c-meta` com `2026-12-09` e `campaigns.html`.

- [ ] **Step 5: Rodar e ver passar.** Mesmo comando → PASS.

- [ ] **Step 6: Commit.**

```bash
git add tools/campaigns/template.html tools/campaigns/tests/fixtures tools/campaigns/tests/test_page.py reports/index.html
git commit -m "feat(campaigns): dashboard page with filters and table view"
```

### Task 4: Página — Kanban e Linha do tempo, e verificação no navegador

**Model:** sonnet

**Files:**
- Modify: `tools/campaigns/template.html`
- Modify: `tools/campaigns/tests/test_page.py`

**Interfaces:**
- Consumes: `window.CT`, `CT.views`, os IDs do DOM (Task 3).

- [ ] **Step 1: Escrever o teste que falha:** `test_views_registered()` — a página contém `CT.views.kanban =` e `CT.views.timeline =`, e não contém mais o placeholder da Task 3.

- [ ] **Step 2: Implementar o Kanban.** Colunas, nesta ordem: Backlog (itens do backlog), Planned (`proposed`, `approved`), Running (`running`, `blocked`), Done (`done`). Quinta coluna "Closed out" (`abandoned`, `superseded`) só quando `#f-closed` está marcado. `unknown` e `standing` não aparecem no Kanban. Cada cartão: título, veredito ou pergunta (uma linha, cortada com reticências), status e mês em mono, borda esquerda na cor do status. Contagem no cabeçalho de cada coluna. Clique no cartão vai para a aba Tabela com a busca preenchida pelo id.

- [ ] **Step 3: Implementar a Linha do tempo.** SVG ou CSS. Eixo de meses do menor `started or created` até hoje (data do navegador). Grupos por trilha, na ordem de `tracks`. Uma linha por campanha. Início = `started or created`. Fim = `finished`, se existe; senão hoje, se o status é `running`, `blocked` ou `standing`; senão o próprio início (marcador de 4 px). `standing` com opacidade 0.35. Cor por status, igual ao Kanban. Tooltip (`<title>`) com título, status e período. Backlog fora.

- [ ] **Step 4: Rodar os testes.** `uv run --with pyyaml --with pytest pytest tools/campaigns/tests -q` → PASS.

- [ ] **Step 5: Verificar no navegador embutido.** Gerar a página do fixture num arquivo temporário do scratchpad. Abrir com `mcp__Claude_Browser__preview_start` (`url` = `file://` do arquivo). Checar: zero erros em `read_console_messages`; as três abas trocam; um filtro de status muda a URL e sobrevive a um reload; a campanha `unknown` mínima aparece na Tabela e não aparece no Kanban; o Kanban mostra "Closed out" só com `#f-closed`; tema escuro com `resize_window` `colorScheme: "dark"`. Tirar um screenshot de cada aba.

- [ ] **Step 6: Commit.**

```bash
git add tools/campaigns/template.html tools/campaigns/tests/test_page.py
git commit -m "feat(campaigns): kanban and timeline views"
```

### Task 5: Workflow de CI

**Model:** haiku

**Files:**
- Create: `.github/workflows/campaigns.yml`

- [ ] **Step 1: Escrever o workflow.**

```yaml
name: campaigns
on:
  pull_request:
    paths: ['bench/**', 'tools/campaigns/**', 'reports/campaigns.*', '.github/workflows/campaigns.yml']
  push:
    branches: [main]
    paths: ['bench/**', 'tools/campaigns/**', 'reports/campaigns.*', '.github/workflows/campaigns.yml']
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - run: uv run --with pyyaml --with pytest pytest tools/campaigns/tests -q
      - run: uv run tools/campaigns/build.py --check
```

- [ ] **Step 2: Validar a sintaxe localmente.** `uv run --with pyyaml python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/campaigns.yml'))"` → sem erro. O workflow falha no `--check` até a Task 7 terminar: esperado, conforme o desenho ("Ordem de entrega").

- [ ] **Step 3: Commit.**

```bash
git add .github/workflows/campaigns.yml
git commit -m "ci(campaigns): validate manifests and generated dashboard"
```

### Task 6: Script de backfill e rascunhos dos manifestos

**Model:** sonnet

**Files:**
- Create: `tools/campaigns/backfill.py`
- Test: `tools/campaigns/tests/test_backfill.py`
- Create (saída do script): `bench/<id>/campaign.yaml` para cada diretório sem manifesto

**Interfaces:**
- Consumes: `campaign_dirs` (Task 2), `STATUSES`, `TRACKS` (Task 1).
- Produces:
  - `map_status(line: str | None) -> str`: texto da linha de status → status. Ordem de checagem e palavras (sem diferenciar caixa): `superseded`/`substituíd` → `superseded`; `closed`, `concluíd`, `fechad`, `executad`, `done` → `done`; `bloquead`, `blocked` → `blocked`; `em execução`, `aberto`, `aberta`, `running` → `running`; `aguarda aprovação`, `proposto`, `plano escrito`, `espera a revisão` → `proposed`; `aprovad`, `na fila`, `pronto para executar`, `planejado` → `approved`; nada casou ou `None` → `unknown`.
  - `guess_track(campaign_id: str) -> str`: `flashnext`, `flash-next`, `splash`, `swift`, `memcap` → `flash-next`; `27b`, `prefix-cache` → `dense-27b`; `harness`, `agent`, `hermes`, `coding-task`, `claude-code`, `layout-skill` → `harness`; `stack`, `engine`, `strata` → `runtime`; `terminal-bench`, `degeneration`, `lcb`, `phase` → `cross-model`; senão `model-eval`.
  - `draft_manifest(campaign_dir: Path, repo_root: Path) -> dict`: título e primeira data ISO do primeiro `# ` do `plan.md` (o título sem a data e sem `—`/parênteses que sobram); linha de status = a primeira linha das 20 primeiras que contém `**Status`; `status = map_status(...)`; `branch` do padrão `` Branch:? `([^`]+)` `` na linha de status; `created` = data do título, senão a data do commit mais antigo do diretório (`git log --format=%as -- <dir>`, última linha); `started` = `created` quando o status não é `proposed`/`approved`/`unknown`; `finished` = data do commit mais recente quando `done`; `links.plans` = todos os `plan*.md`; `links.summary` = `results/summary.md` se existe; `links.demos` = subdiretórios de `demos/`; `links.reports` = arquivos de `reports/*.html` que contêm `bench/<id>/` ou `bench/<id>"` ou que a linha da tabela de `reports/README.md` associa a `bench/<id>`; `notes` = `"Draft from backfill.py; status line: <linha original>"`. Sem `plan.md` (ex.: `coding-task/`): título do primeiro `# ` do `README.md`, status `standing`. `harness-matrix` → `standing`.
  - `main(argv) -> int`: escreve `campaign.yaml` só onde não existe (`yaml.safe_dump(sort_keys=False, allow_unicode=True)`, chaves na ordem do exemplo do desenho). `--dry-run` imprime sem escrever.

- [ ] **Step 1: Escrever os testes que falham**

```python
@pytest.mark.parametrize("line,expected", [
    ("> **Status:** closed. Source vendored", "done"),
    ("> **Status (2026-10-08): concluída.**", "done"),
    ("> **Status (2026-09-13): CAMPANHA FECHADA.**", "done"),
    ("> **Status (2026-11-12): executado.**", "done"),
    ("> **Status:** aberto. **Executor:** o usuário", "running"),
    ("> **Status (2026-10-29): aprovado e em execução autônoma.**", "running"),
    ("> **Status (2026-11-06): proposto, aguarda aprovação do usuário.**", "proposed"),
    ("> **Status (2026-11-14):** plano escrito; espera a revisão do usuário.", "proposed"),
    ("> **Status (2026-11-07): na fila, aprovada pelo usuário.**", "approved"),
    ("> **Status (2026-10-24): pronto para executar.**", "approved"),
    ("> **Status:** planejado.", "approved"),
    (None, "unknown"),
])
def test_map_status(line, expected): ...
def test_guess_track(): ...            # flashnext-memcap-2026-12 → flash-next; qwen38-27b-next-steps-2026-10 → dense-27b; strata-smoke-2026-11 → runtime; minimax-m2.5 → model-eval
def test_draft_manifest_from_plan(tmp_path): ...   # plan "# 2026-12-08 — Foo bar" + status line with Branch `bench/x` + results/summary.md → title "Foo bar", created "2026-12-08", status, branch, links
def test_draft_title_date_in_parentheses(tmp_path): ...   # "# Foo — runbook (2026-11-06)" → title "Foo — runbook", created "2026-11-06"
def test_main_does_not_overwrite(tmp_path): ...
```

`test_draft_manifest_from_plan` roda num repositório git criado no `tmp_path` (`git init`, um commit).

- [ ] **Step 2: Rodar e ver falhar.** `uv run --with pyyaml --with pytest pytest tools/campaigns/tests/test_backfill.py -q` → FAIL.

- [ ] **Step 3: Implementar `backfill.py`** com o cabeçalho PEP 723.

- [ ] **Step 4: Rodar e ver passar.** Mesmo comando → PASS.

- [ ] **Step 5: Gerar os rascunhos.** `uv run tools/campaigns/backfill.py` → 43 arquivos `bench/*/campaign.yaml`. `uv run tools/campaigns/build.py --check` lista os erros restantes (veredito ausente, títulos em português e outros); a Task 7 resolve.

- [ ] **Step 6: Commit.**

```bash
git add tools/campaigns/backfill.py tools/campaigns/tests/test_backfill.py bench/*/campaign.yaml
git commit -m "feat(campaigns): backfill script and draft manifests for every campaign"
```

### Task 7: Revisão do backfill, ponteiros nos planos e lista de revisão

**Model:** sonnet

**Files:**
- Modify: `bench/*/campaign.yaml` (43)
- Modify: `bench/<id>/plan*.md` só onde o status mudou (uma linha no topo)
- Create: `bench/backlog.yaml` (`ideas: []`)
- Create: `docs/superpowers/plans/2026-12-09-campaign-backfill-review.md`
- Modify (gerados): `reports/campaigns.json`, `reports/campaigns.html`

Trabalhe em quatro lotes, por trilha (`flash-next`; `dense-27b` e `runtime`; `harness`; `cross-model` e `model-eval`), um commit por lote. Para cada manifesto:

- [ ] **Step 1: Conferir o status contra a evidência.** Fontes, nesta ordem: `results/summary.md`; os relatórios que citam a campanha; campanhas posteriores que a citam (`grep -rl "bench/<id>" bench/*/plan*.md bench/*/results/*.md docs/`); PRs (`gh pr list --repo snagnever/macstudio-local-llm --state all --search "<id>" --json number,title,state,mergedAt`); `docs/testing-plan.md` e `docs/models/`. Sem evidência suficiente → `unknown`. Nunca `done` ou `abandoned` sem evidência. Candidatos conhecidos: `hermes-eval`, `qwen3.8-harness-eval`, `qwen38-flash-next`, `qwen3.8-prefix-cache`, `splash-longctx-2026-10`, `splash16-2026-11`, `flashnext-weights-2026-11`, `splash-concurrency-2026-10`, `phase-5-new-arrivals`, `agents-a1-xl`, `gemma-4-phase2`, `lcb-phase1`.

- [ ] **Step 2: Preencher o manifesto.** `title` em inglês. `track` correto. `question` em uma ou duas frases em inglês. Para `done`: `verdict` de uma linha e de 2 a 5 `metrics`, copiadas do summary com unidade e contexto. `models`, `runtimes` e `machine`. `links.prs` com os PRs achados. `depends_on` e `superseded_by`. `parts` nos diretórios com vários runbooks; um `plan-*.md` que não é runbook (ex.: `harness-delivery-2026-11/plan-report.md`) fica só em `links.plans`. `notes`: troque a nota do rascunho por `"Status inferred 2026-12-09: <evidence>"` quando o status difere da linha do `plan.md`; senão deixe `""`.

- [ ] **Step 3: Ponteiro nos planos com status alterado.** Inserir como primeira linha do `plan*.md` cujo status mudou, seguida de uma linha em branco: `> Current status: see [campaign.yaml](campaign.yaml).` O resto do arquivo não muda.

- [ ] **Step 4: Atualizar a lista de revisão** `docs/superpowers/plans/2026-12-09-campaign-backfill-review.md`: uma tabela com `campaign | status in plan.md | status in campaign.yaml | evidence`, uma linha por campanha cujo status mudou ou ficou `unknown`.

- [ ] **Step 5: Gerar e checar.** `uv run tools/campaigns/build.py` e, no último lote, `uv run tools/campaigns/build.py --check` → código 0, sem erros. Avisos de nomes quase iguais: unificar os valores.

- [ ] **Step 6: Commit do lote.**

```bash
git add bench/*/campaign.yaml bench/backlog.yaml bench/*/plan*.md docs/superpowers/plans/2026-12-09-campaign-backfill-review.md reports/campaigns.json reports/campaigns.html
git commit -m "docs(campaigns): backfill <track> manifests"
```

Antes do commit, `git diff --cached --stat` deve mostrar só manifestos, a linha de ponteiro nos planos alterados, a lista de revisão e as saídas geradas.

### Task 8: Documentação e skill de agentes

**Model:** sonnet

**Files:**
- Modify: `AGENTS.md`, `README.md`, `docs/testing-plan.md`, `reports/README.md`
- Create: `.claude/skills/campaign-manifest/SKILL.md`

- [ ] **Step 1: `AGENTS.md`.** (a) Tabela "Top-level map", linha `bench/`: citar `campaign.yaml` e `bench/backlog.yaml`. (b) Regra "A new benchmark run / campaign": o `campaign.yaml` entra no primeiro commit do diretório; uma ideia sem diretório vai para `bench/backlog.yaml`. (c) Seção nova "## Campaign lifecycle", depois de "Where does a new file go?": o status vale no `campaign.yaml`; quem muda o status atualiza o manifesto no mesmo PR; quem fecha preenche `verdict`, `metrics` e `links`; depois roda `uv run tools/campaigns/build.py` e commita `reports/campaigns.json` e `reports/campaigns.html`; o CI (`.github/workflows/campaigns.yml`) falha sem isso; detalhes na skill `campaign-manifest`. (d) Convenção "When a later campaign resolves an item…": atualizar o manifesto e o `superseded_by` da campanha anterior e pôr a linha de ponteiro no `plan.md` dela se ainda não tiver. (e) Convenção "Before proposing a test…": começar por `reports/campaigns.json`.

- [ ] **Step 2: `README.md`.** Na árvore, `campaign.yaml` dentro de `bench/<campaign>/` com o comentário "Index data: status, verdict, links (tracked)", `bench/backlog.yaml` e `tools/campaigns/` com o comentário "Campaign dashboard generator".

- [ ] **Step 3: `docs/testing-plan.md`.** Renomear `## Current status (2026-05-29, Phase 1 + Phase 2 + Steps B/C/G complete)` para `## Phase 1–2 results (snapshot 2026-05-29)` e inserir logo abaixo: `Campaign status lives in the [campaign tracker](../reports/campaigns.html) and in each \`bench/<campaign>/campaign.yaml\`. This section is a frozen snapshot of the Phase 1–2 measurements.` No item 7 de "Deliverables", trocar "Current status" pelo manifesto da campanha. Atualizar os dois links que apontam para a âncora antiga (`grep -rn "current-status" docs bench`).

- [ ] **Step 4: `reports/README.md`.** Linha nova na tabela para `campaigns.html`: o que mostra (as três abas) e "Built by `uv run tools/campaigns/build.py` from `bench/*/campaign.yaml` and `bench/backlog.yaml`; also writes `campaigns.json`". Ajustar a contagem da frase de abertura se ela listar o número de dashboards.

- [ ] **Step 5: Skill `campaign-manifest`.** Front matter `name: campaign-manifest` e `description: Use when creating a bench/ campaign directory, changing a campaign's status, closing a campaign, adding an idea to bench/backlog.yaml, or when the campaigns CI check fails.` Corpo, no formato da `svgbench-eval`: o esquema resumido (campos, status, trilhas, obrigatórios por status); três receitas — abrir (criar diretório, `plan.md` com a linha de status do topo apontando para o `campaign.yaml`, `campaign.yaml` com `proposed`), mudar status, fechar (`done` com veredito, métricas, links, PRs) — e a receita da ideia; o comando de geração e o de checagem; um exemplo preenchido real, copiado de um manifesto `done` revisado na Task 7.

- [ ] **Step 6: Checar links.** `grep -o '](\.\./[^)]*)' docs/testing-plan.md | head` e abrir os alvos novos; `uv run tools/campaigns/build.py --check` → 0.

- [ ] **Step 7: Commit.**

```bash
git add AGENTS.md README.md docs/testing-plan.md reports/README.md .claude/skills/campaign-manifest/SKILL.md
git commit -m "docs(campaigns): agent instructions for the campaign lifecycle"
```

### Task 9: Verificação final

**Model:** orquestrador; revisão final com opus

- [ ] **Step 1:** `uv run --with pyyaml --with pytest pytest tools/campaigns/tests -q` → todos PASS.
- [ ] **Step 2:** `uv run tools/campaigns/build.py --check` → código 0.
- [ ] **Step 3:** Abrir `reports/campaigns.html` real no navegador embutido. Checar: 43 campanhas na Tabela; zero erros no console; filtro `status=unknown` mostra exatamente as linhas da lista de revisão marcadas `unknown`; links de summary e relatório abrem; screenshot das três abas.
- [ ] **Step 4:** `git status --short` → nenhum arquivo rastreado pendente; `.superpowers/` aparece só como não rastreado.
- [ ] **Step 5:** Relatar ao usuário: contagem por status, a lista de revisão e os screenshots. Push e PR só quando o usuário pedir.
