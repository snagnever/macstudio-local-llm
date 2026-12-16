# Painel de campanhas: manifesto por campanha, gerador e página publicada — desenho

Data: 2026-12-09. Estado: rascunho para aprovação do usuário. Worktree: `.claude/worktrees/campaign-tracker`, branch `worktree-campaign-tracker`, a partir da `main` (`7429429`).

## Por quê

O repositório tem 43 diretórios de campanha em `bench/` e 38 relatórios em `reports/`. Nenhum índice legível por máquina liga esses itens:

- O status de cada campanha fica em texto livre, na linha 3 do `plan.md`, em português ou inglês. Os valores variam: "closed", "concluída", "CAMPANHA FECHADA", "aberto", "proposto, aguarda aprovação", "na fila", "pronto para executar", "executado". Cerca de 10 campanhas não têm linha de status.
- Vários status estão desatualizados. Exemplos: `hermes-eval` e `qwen3.8-harness-eval` estão "aberto" desde setembro. `splash16-2026-11` ficou "proposto", mas a `splash161-2026-11` a substituiu. O AGENTS.md já registra o efeito: um status desatualizado leva agentes a propor testes que já rodaram.
- A tabela "Current status" de [docs/testing-plan.md](../../testing-plan.md) parou em 2026-05-29.
- Nada liga uma campanha aos seus relatórios, PRs, branch e demos. A única ligação está em texto livre, na tabela de [reports/README.md](../../../reports/README.md).

O usuário quer um painel com as campanhas que já rodaram, as planejadas e as ideias, com resultados, referências e links para artefatos e relatórios.

## Objetivos

1. Um manifesto `campaign.yaml` por diretório de campanha. Ele é a fonte de verdade dos dados do índice.
2. Um backlog de ideias sem diretório em `bench/backlog.yaml`.
3. Um gerador que valida os manifestos e escreve `reports/campaigns.json` e `reports/campaigns.html`.
4. Uma página publicada no site, com três abas: Tabela (padrão), Kanban e Linha do tempo.
5. Uma checagem no CI que falha quando um diretório de `bench/` não tem manifesto, quando um manifesto é inválido ou quando a página gerada está desatualizada.
6. Os 43 manifestos preenchidos (backfill), com status corrigidos e revisados pelo usuário.
7. Instruções para agentes atualizadas, para que os manifestos continuem corretos depois deste trabalho.

## Não objetivos

- Não substituir o `plan.md`. O runbook continua no `plan.md`. O manifesto guarda só os dados do índice.
- Não reescrever os `plan.md` antigos. A cronologia deles fica como está. A única mudança é uma linha de ponteiro nos planos cujo status mudou no backfill (ver "Backfill").
- Não comparar métricas entre campanhas. Cada campanha tem de 2 a 5 métricas-chave livres. Um esquema fixo de métricas comparáveis fica fora deste trabalho.
- Não mexer no placar canônico dos submódulos (`tools/*/results/`).
- Não editar campanhas pela página. A página só lê.

## Antiobjetivos

- Um painel que mostra status errado. Um status inventado é pior do que "desconhecido". No backfill, todo status inferido tem a evidência registrada e passa pela revisão do usuário.
- Uma página que quebra o padrão do site: dependência externa, build com Node ou visual diferente do `index.html`.
- Um processo que depende de alguém lembrar. A atualização do manifesto tem que estar nas instruções de agentes e no CI.

## Decisões do usuário

| Tema | Decisão |
| --- | --- |
| Onde fica | Site público: `reports/campaigns.html`, com card no `index.html` |
| Fonte de verdade | Um `campaign.yaml` por campanha, ao lado do `plan.md` |
| Resultados | Veredito de uma linha e de 2 a 5 métricas-chave, mais links |
| Planejadas | Campanhas com `plan.md` ainda não executado e um backlog de ideias sem diretório |
| Visões | As três visões como abas. A tabela abre por padrão |
| Documentação | Atualizar o AGENTS.md e as outras instruções e documentos de agentes |
| `docs/testing-plan.md` | Trocar a tabela "Current status" por um link para o painel |
| Status sem evidência | Valor novo `unknown`, com a evidência em `notes`, até o usuário decidir |
| `plan.md` antigos | Uma linha de ponteiro no topo, só nos planos cujo status mudou no backfill |

## O manifesto: `bench/<campanha>/campaign.yaml`

Exemplo, com os dados reais da `flashnext-memcap-2026-12` (as métricas, o número do PR e o `depends_on` são ilustrativos):

```yaml
id: flashnext-memcap-2026-12          # igual ao nome do diretório
title: Flash-Next with --max-memory 64G in one 256K session
status: done
track: flash-next
created: 2026-12-08
started: 2026-12-08
finished: 2026-12-08
question: Can the Flash-Next server stay inside a 64 GB memory cap during one 256K session?
verdict: The 64G cap does not pass.
models: [qwen3.8-flash-next]
runtimes: [splash-1.7.7]
machine: rig                          # rig | client | both
metrics:
  - {name: T_turn, value: 8.3, unit: s, context: "256K, capped"}
  - {name: wired memory, value: 71, unit: GB, context: peak}
links:
  plans: [plan.md]                    # relativo ao diretório da campanha
  summary: results/summary.md         # relativo ao diretório da campanha
  reports: [qwen38-flashnext-splash-versions.html]   # nomes de arquivo em reports/
  demos: []                           # relativo ao diretório da campanha
  prs: [96]                           # números de PR em snagnever/macstudio-local-llm
  branch: bench/flashnext-memcap-2026-12
  references: []                      # URLs externas
depends_on: [stack-updates-2026-12]   # ids de campanha
superseded_by: null                   # id de campanha
parts: []                             # ver "Diretórios com vários planos"
notes: ""
```

### Status

| Valor | Significado | Coluna no Kanban |
| --- | --- | --- |
| `idea` | Só no backlog. Não tem diretório | Backlog |
| `proposed` | Tem `plan.md`, espera aprovação do usuário | Planejada |
| `approved` | Aprovado, ainda não começou | Planejada |
| `running` | Em execução | Em execução |
| `blocked` | Começou e parou por um bloqueio registrado em `notes` | Em execução |
| `done` | Concluída, com veredito | Concluída |
| `abandoned` | Parou sem veredito. O motivo vai em `verdict` | oculta por padrão |
| `superseded` | Outra campanha fez o trabalho. Exige `superseded_by` | oculta por padrão |
| `unknown` | O backfill não achou evidência para decidir. A evidência que existe vai em `notes`. O filtro "to review" mostra estes itens | fora do Kanban |
| `standing` | Diretório permanente, sem fim previsto: `harness-matrix/` (depósito de artefatos de todo harness) e `coding-task/` (uma pasta por modelo). Decisão do construtor | fora do Kanban |

Na linha do tempo, uma campanha `standing` aparece como barra clara, de `created` até a data da geração.

### Campos obrigatórios por status

- Sempre: `id`, `title`, `status`, `track`, `created`.
- `running` e `blocked`: mais `started`.
- `done`: mais `started`, `finished`, `verdict` e pelo menos um de `links.summary` ou `links.plans`.
- `abandoned`: mais `verdict`.
- `superseded`: mais `superseded_by`, que aponta para um id existente.
- `metrics` é opcional. Para `done`, a recomendação é de 2 a 5 itens.

### Trilhas (`track`)

Valores iniciais: `flash-next`, `dense-27b`, `harness` (harnesses e agentes), `runtime` (runtimes e stack), `cross-model` (estudos com vários modelos), `model-eval` (avaliação de um modelo novo). A linha do tempo agrupa por trilha. O validador aceita só os valores da lista. Uma trilha nova entra na lista no mesmo PR.

### Diretórios com vários planos

Cerca de 10 diretórios têm vários arquivos `plan*.md`. Exemplos: `deepseek-v4-flash/` (5), `minimax-m2.5/` (4), `terminal-bench/`, `degeneration/`, `qwen3.8-prefix-cache/`, `flashnext-next-steps-2026-10/`, `minicpm5-2b-support-2026-09/`. Um arquivo `plan-*.md` que não é runbook (por exemplo, `harness-delivery-2026-11/plan-report.md`, o plano de um relatório) entra em `links.plans`, não em `parts`. Esses diretórios têm um manifesto só. O status de topo é o da campanha como um todo. O campo opcional `parts` lista cada plano: `{plan, title, status, verdict}`. O painel de detalhe da tabela mostra as partes. O Kanban e a linha do tempo usam só o topo.

### Idioma

Os campos de texto (`title`, `question`, `verdict`, `notes`) ficam em inglês, porque o site publicado é em inglês (AGENTS.md, "Language of the conversation"). O backfill traduz os títulos e vereditos dos `plan.md` em português.

## O backlog: `bench/backlog.yaml`

Uma lista de ideias. Cada item tem `id`, `title`, `track`, `created`, `question`, e os opcionais `models`, `runtimes`, `references` e `notes`. O status é sempre `idea`. Quando uma ideia vira campanha, o item sai do backlog e o diretório novo ganha um manifesto no mesmo PR.

## O gerador: `tools/campaigns/`

- `build.py` lê `bench/*/campaign.yaml` e `bench/backlog.yaml`, valida, e escreve `reports/campaigns.json` e `reports/campaigns.html`.
- `build.py --check` só valida e compara as saídas com o que está no disco. Ele sai com código diferente de zero se houver erro ou se as saídas estiverem desatualizadas. O CI usa este modo.
- `template.html` é o modelo da página. O gerador embute o JSON numa tag `<script type="application/json">`. Assim a página continua autocontida e abre direto do disco.
- O YAML exige PyYAML. Os scripts de `tools/` usam só a biblioteca padrão, então `build.py` declara a dependência no cabeçalho PEP 723 e roda com `uv run tools/campaigns/build.py`.
- Testes com pytest em `tools/campaigns/tests/`, com manifestos de exemplo válidos e inválidos.

### O que o validador checa

1. Todo diretório direto de `bench/` tem `campaign.yaml`.
2. `id` é igual ao nome do diretório e é único. Os ids do backlog também são únicos e não colidem com campanhas.
3. `status` e `track` estão nas listas. Os campos obrigatórios do status existem.
4. Datas no formato `AAAA-MM-DD`, com `created <= started <= finished`.
5. Todo caminho em `links.plans`, `links.summary`, `links.demos` e `parts[].plan` existe no diretório da campanha. Todo nome em `links.reports` existe em `reports/`.
6. `depends_on` e `superseded_by` apontam para ids existentes.
7. Aviso, sem falha: valores de `models` e `runtimes` que diferem de outro valor só por caixa, hífen ou espaço. O objetivo é pegar erros de digitação que quebram os filtros.

## A página: `reports/campaigns.html`

- Visual do `index.html`: os mesmos tokens de cor, as fontes, o tema claro e escuro, o eyebrow, o título e o subtítulo. Sem Chart.js e sem dependência externa. JavaScript puro, e SVG ou CSS na linha do tempo.
- Busca e filtros acima das abas: texto livre (título, id, modelo, runtime), status, trilha, modelo e runtime. Os filtros valem para as três abas.
- O estado de aba e filtros vai para o hash da URL (`#tab=kanban&status=running`). Um link abre a mesma visão.
- **Tabela (padrão).** Colunas: status, campanha (título e id), período, veredito e links. Ordem: data mais recente primeiro. Um clique abre o detalhe: pergunta, métricas, modelos, runtimes, máquina, partes, PRs, branch, relatórios, demos, referências, depende-de e substituída-por.
- **Kanban.** As colunas da tabela de status acima. `abandoned` e `superseded` ficam ocultas, e um filtro as mostra.
- **Linha do tempo.** Uma barra por campanha, de `started` (ou `created`) a `finished`. Sem `finished`, a barra vai até a data da geração. Agrupada por trilha, com a cor do status. Ideias do backlog não aparecem.
- Os links apontam para o GitHub (`blob/main/...`) quando o alvo é um arquivo do repositório, e para a página do site quando o alvo está em `reports/`.
- Os mockups aprovados ficam em `.superpowers/brainstorm/` (fora do git). Eles mostram a estrutura, não o visual final.

## Publicação e CI

- O `publish-pages.yml` já copia todo o `reports/` para o site. A página e o JSON são gerados localmente e commitados, como os outros relatórios. O workflow de publicação não muda.
- Workflow novo, `.github/workflows/campaigns.yml`: roda em `pull_request` e em `push` na `main` quando mudam `bench/**`, `tools/campaigns/**` ou `reports/campaigns.*`. Ele instala o uv e roda `uv run tools/campaigns/build.py --check` e os testes.
- Card novo no `reports/index.html`, numa seção nova `#campaigns`, a primeira da `<nav>`, porque o painel é o índice de todo o trabalho.

## Backfill dos 43 manifestos

1. Um script de uso único (`tools/campaigns/backfill.py`, removido depois ou mantido em `tools/campaigns/` como referência) gera rascunhos. Ele extrai o título e a data do cabeçalho do `plan.md`, a linha de status, os links para `results/summary.md`, as datas do primeiro e do último commit do diretório (`git log`) e os relatórios que citam a campanha em `reports/README.md`.
2. Um agente revisa cada rascunho contra as evidências: summaries, relatórios, campanhas posteriores e PRs (`gh pr list --search`). Ele preenche veredito e métricas a partir do `results/summary.md`.
3. Todo status que muda em relação à linha de status do `plan.md` ganha uma nota em `notes`: `"Status inferred 2026-12-09: <evidência>"`. Quando a evidência não basta, o status fica `unknown`. O agente não escolhe `done` ou `abandoned` sem evidência.
4. Todo `plan.md` cujo status mudou ganha uma linha no topo, acima do título original: `> Current status: see [campaign.yaml](campaign.yaml).` O texto original fica intacto. Os planos com status correto não mudam.
5. O agente escreve uma lista de revisão para o usuário, uma linha por campanha com status inferido. O usuário aprova a lista antes do merge.
6. O backlog começa vazio, ou com as ideias que o usuário ditar. O backfill não inventa ideias.

Candidatos conhecidos a status inferido: `hermes-eval`, `qwen3.8-harness-eval`, `qwen38-flash-next`, `qwen3.8-prefix-cache`, `splash-longctx-2026-10`, `splash16-2026-11`, `flashnext-weights-2026-11`, `splash-concurrency-2026-10`, `phase-5-new-arrivals`, e os diretórios sem linha de status (`coding-task`, `deepseek-v4-flash`, `degeneration` e outros).

## Documentação e instruções de agentes

| Arquivo | Mudança |
| --- | --- |
| [AGENTS.md](../../../AGENTS.md) | Na regra "A new benchmark run / campaign": o `campaign.yaml` entra no primeiro commit do diretório. Seção nova "Campaign lifecycle": quem muda o status de uma campanha atualiza o manifesto no mesmo PR; quem fecha uma campanha preenche veredito, métricas e links; depois, `uv run tools/campaigns/build.py` e commit das saídas. A convenção "update the earlier `plan.md` status" passa a dizer: o status vale no `campaign.yaml`; atualize o manifesto e o `superseded_by`, e ponha a linha de ponteiro no `plan.md` se ele ainda não tiver. A convenção "search `bench/*/results/`" passa a começar por `reports/campaigns.json`. A tabela de topo ganha o `bench/backlog.yaml`. |
| [README.md](../../../README.md) | O `campaign.yaml` na árvore de `bench/<campaign>/`, e o `bench/backlog.yaml` e o `tools/campaigns/` no layout. |
| [docs/testing-plan.md](../../testing-plan.md) | A seção "Current status (2026-05-29 …)" vira "Phase 1–2 results (snapshot 2026-05-29)". No topo dela entra uma linha: o status das campanhas vive em `reports/campaigns.html`. As tabelas de resultados ficam, porque são medições citadas em outros documentos. O item 7 de "Deliverables" ("bump … Current status") passa a apontar para o manifesto. |
| [reports/README.md](../../../reports/README.md) | Linha nova para `campaigns.html` e `campaigns.json`, com o comando de geração. |
| `.claude/skills/campaign-manifest/SKILL.md` | Skill de projeto nova, no formato da `svgbench-eval`. Três fluxos: abrir campanha, mudar status e fechar campanha. Cada fluxo tem o esquema, um exemplo preenchido e o comando de geração. |
| `plan.md` de campanhas novas | A linha de status do topo continua, e aponta para o `campaign.yaml`. |

## Ordem de entrega

Um PR, com um commit por etapa: (1) esquema, gerador, testes; (2) página e card; (3) CI; (4) backfill; (5) documentação e skill. O CI entra antes do backfill, mas a regra "todo diretório tem manifesto" só passa depois da etapa 4. Por isso o PR só fica verde no fim.

## O que fica para o construtor

- A estrutura interna de `build.py` e do template.
- Os detalhes visuais dentro do padrão do `index.html`.
- O formato da lista de revisão do backfill.
- Se o `backfill.py` fica no repositório depois do uso.
