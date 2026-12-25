# Proposta: corrigir a organização do repo, em ordem

> Data: 2026-12-25. Estado: aprovada em 2026-12-25. Base da análise: `origin/main` em `ef315947`.

## Objetivo

O repo cresceu de um conjunto de benchmarks para um repo que também instala e opera serviços no rig. A estrutura
não acompanhou. Esta proposta corrige os problemas em oito etapas. Cada etapa é um PR (ou uma tarefa sem PR) que
funciona sozinho e pode ser revertido sozinho.

**Resultado esperado**

- Um PR que quebra um script ou o roteador falha no CI.
- Um clone simples traz tudo o que os benchmarks usam.
- Uma campanha nova não altera o comportamento de uma campanha encerrada.
- Uma pessoa ou um agente acha uma única resposta para "qual modelo eu uso?".

**Fora do escopo**

- Reescrever campanhas encerradas ou regravar resultados.
- Mudar a visibilidade do repo. Ele continua público.
- Reescrever o histórico do git.

## Ordem

| # | Etapa | Depende de | Risco |
|---|---|---|---|
| 1 | Testes no CI | nada | baixo |
| 2 | Submódulos | 1 | médio: muda o checkout do rig |
| 3 | Scripts compartilhados | 1, PR 132 | médio: scripts usados em medições |
| 4 | Documentos de escolha de modelo | 2, PR 132 | baixo |
| 5 | Diretório `rig/` | 1, PR 132 | médio: caminhos do instalador |
| 6 | `AGENTS.md` | 3, 4, 5 | baixo |
| 7 | Limpeza | PR 132 | baixo, mas apaga coisas |
| 8 | Portas do rig | 5, PR 132 | médio: serviço em uso |

O [PR 132](https://github.com/snagnever/macstudio-local-llm/pull/132) está aberto e muda 258 arquivos, entre eles
`docs/official-drivers.md` e 9 arquivos de `tools/scripts/rig-drivers/`. As etapas 1 e 2 podem começar antes do merge
dele. As outras começam depois.

---

## Etapa 1. Testes no CI

**Problema.** O CI roda 2 das 33 suítes. Em um clone temporário, sem os testes `_live`, 39 testes falharam:

| Falhas | Suíte | Causa |
|---|---|---|
| 1 | `qwen38-27b-next-steps-2026-10` | Regressão real: `test_effort_rejects_high` |
| 21 | `engine-updates-2026-10` | Exige só que as pastas de dois packs existam; uma pasta vazia basta |
| 6 | `engine-updates-2026-10` | Exige um programa do rig (`mlx-dspark`) |
| 1 | `engine-updates-2026-10` | Python 3.14: `test_strict_grade_fails_without_typing_import` passa no 3.12 |
| 3 | `swift15-flashnext-2026-10` | Exige pesos do rig |
| 4 | `splash161-2026-11` | O arquivo esperado contém `/Users/vitor/LocalProjects/...` |
| 3 | `harness-delivery-2026-11` | O clone estava em `/tmp`. Em um clone na pasta do usuário, os testes passam |

**Mudanças**

1. Corrigir a regressão. O commit `61cdf2a2` (22/12) fez `run-candidate.sh` aceitar o esforço `high` para o NemoChonk.
   A campanha do 27B não aceita `high`. A recusa passa para o `run-arm.sh` da campanha do 27B.
2. Criar o marcador `rig` do pytest para os testes que exigem pesos ou programas do rig. O CI não os roda.
3. Trocar por marcadores os caminhos fixos dos arquivos esperados. Além do `splash161`, isso atinge
   `swift-uncensored-2026-11` e `stack-updates-2026-12`, que só passam com a pasta `/Users/vitor`.
4. Fixar o Python 3.12 nos testes e dar folga a um teste de tempo do `splash16`, que falha com a máquina ocupada.
5. Criar `.github/workflows/tests.yml`, que roda todas as suítes em `macos-latest`. Os scripts usam `sandbox-exec` e
   ferramentas BSD, que o Ubuntu não tem. O workflow não tem filtro de caminho: um check obrigatório que não roda
   bloqueia o PR.
6. Depois do merge, tornar `tests` e `secret-scan` obrigatórios na `main`. Hoje a `main` não tem proteção.
   **É uma configuração do GitHub: o dono aprova antes.**

**Mudança em 2026-12-25, pelo dono:** os itens 5 e 6 não valem mais. O GitHub muitas vezes não tinha uma máquina macOS
livre, e o check travava os merges. O workflow roda em Linux, deixa de fora os testes com o marcador `mac` e não é
obrigatório. Só o `gitleaks` é obrigatório na `main`.

**Pronto quando:** o workflow passa em um PR, e um PR de teste que reverte a correção do item 1 falha.

**Plano:** [2026-12-25-ci-test-suites.md](../plans/2026-12-25-ci-test-suites.md).

## Etapa 2. Submódulos

**Problema.** Cada correção no avaliador exige um PR no fork e outro aqui. O ponteiro mudou 29 vezes. Só 3 dos 28
worktrees têm o submódulo carregado, e o CI não o carrega.

**2a. Incorporar `local-llm-bench-m4-32gb`**

- O fork está 38 commits à frente do original e 0 atrás. O original não recebe commits desde abril.
- Trazer o commit fixado (`0b9b6fc4`) com `git subtree add --squash`, no mesmo caminho. Os 118 arquivos que citam o
  caminho continuam válidos.
- `--squash` evita trazer o histórico antigo, que o gitleaks do CI teria de varrer. O histórico fica no fork.
- Manter o arquivo `LICENSE` (MIT, vicnaum).
- Incluir `tests/` do avaliador no workflow da etapa 1.
- Antes: fechar o [PR 2 do fork](https://github.com/snagnever/local-llm-bench-m4-32gb/pull/2). Comparado à `main` do
  fork, ele só acrescenta 10 arquivos de log e de execução em `.bench-logs/`. Conferir também os ramos
  `codex/misc-benchmark-artifacts-20260822` e `deepseek-v4-metal-oom-fix`, que têm commits fora da `main`.
- Depois: arquivar o fork no GitHub. **Não apagar:** os commits antigos deste repo apontam para ele.

**2b. Remover `local-llm-bench`**

- O último uso novo em uma campanha é de julho. O original continua ativo.
- O fork tem um único commit que o original não tem (`d3bfbf5`). Ele contém uma correção do `bench.py` e o resultado do
  `agents-a1-xl`. Copiar o resultado para `bench/agents-a1-xl/results/`.
- Nos documentos, trocar os links por URLs do GitHub com o commit fixado. O fork fica no ar pelo mesmo motivo do 2a.
- Dez scripts de cinco campanhas antigas executam o `bench.py` nesse caminho. Eles não mudam. O caminho entra no
  `.gitignore`, e o `README.md` traz o comando que clona o fork ali, no commit `d3bfbf5`, para quem precisar repetir um
  teste antigo.
- Opcional: oferecer a correção ao projeto original. **É uma publicação externa: o dono aprova antes.**

**Nos dois casos,** corrigir no mesmo PR as linhas do `AGENTS.md` que chamam os submódulos de placar canônico e mandam
promover resultados para eles (17 a 20, 113 a 125, 140 e 147), e a seção de submódulos do `README.md`. Sem isso, um
agente seguiria um caminho que não existe até a etapa 6. A fonte dos resultados passa a ser `bench/<campanha>/results/`.

**Risco principal: o checkout do rig.** Os documentos chamam `tools/local-llm-bench-m4-32gb/.venv/bin/python`, que fica
dentro do submódulo. Em cada máquina, antes do `git pull`: conferir mudanças locais no submódulo, mover o `.venv` para
fora, rodar `git submodule deinit`, atualizar e devolver o `.venv`. O PR leva esse roteiro na descrição. Não fazer
durante uma campanha.

**Pronto quando:** `git clone` sem opções traz o avaliador, os testes dele passam no CI, `.gitmodules` não existe e uma
bateria curta roda no rig.

## Etapa 3. Scripts compartilhados

**Problema.** Scripts de campanhas encerradas funcionam como biblioteca. Uma busca por texto achou 83 scripts citados por
outra campanha, e 13 deles por três ou mais. Os mais usados:

| Script | Campanha de origem | Outras campanhas que o citam |
|---|---|---|
| `run-candidate.sh` (979 linhas) | `qwen38-flashnext-daily-driver-2026-09` | 25 |
| `idle-gate.sh` | `flashnext-next-steps-2026-10` | 11 |
| `run-battery.sh` | `flashnext-next-steps-2026-10` | 10 |
| `toolcall-probe.sh` | `stack-updates-2026-10` | 9 |
| `cache_probe.py` | `qwen3.8-prefix-cache` | 7 |
| `longctx_probe.py` | `splash-longctx-2026-10` | 5 |

**Mudanças**

1. Criar `tools/bench-lib/` com os 13 scripts citados por três ou mais campanhas e com o que eles chamam: os iniciadores
   `run-splash.sh`, `run-omlx.sh`, `run-mtplx.sh` e semelhantes. Os testes vão junto.
2. Manter um arquivo curto no caminho antigo. Os comandos dos planos antigos continuam válidos.
   - Script `.sh`: chama o novo com `exec`.
   - Módulo `.py`: entrega o módulo novo inteiro, com os nomes privados. `cache_probe.py` é importado por outros
     scripts, e um teste usa `_metrics_snapshot`.
   - Dois testes leem o texto do script antigo: `test_nemochonk_omlx.py:546` e `test_harness_fixes.py:57`. Eles passam a
     ler o caminho novo no mesmo PR.
3. Antes de mover, gravar a saída de `--print` de todos os braços de `run-candidate.sh`. Depois de mover, a saída deve
   ser igual, exceto pelos caminhos.
4. Criar uma checagem no CI: um script de campanha não cita `bench/<outra-campanha>/scripts/`. As citações atuais entram
   em uma lista de exceções que só pode diminuir.
5. Não mover os outros 70 scripts. Um deles só muda de lugar quando uma campanha nova precisar dele.

**Regra nova:** uma mudança em `tools/bench-lib/` preserva o comportamento dos braços existentes. Um braço novo recebe
opção nova, não um padrão novo.

**Pronto quando:** as saídas de `--print` coincidem, a checagem passa e um braço curto roda no rig pelo caminho novo.

## Etapa 4. Documentos de escolha de modelo

**Problema.** Três documentos respondem de forma diferente. `official-drivers.md` traz Qwen4 e Flash-Next.
`local-llm-reference.md` indica `qwen3-coder-next` como padrão do OpenCode. `docs/models/README.md` marca cinco modelos
como "DAILY DRIVER" além do Flash-Next. O placar "canônico" não muda desde 2026-07-06 e não cita os modelos atuais.

**Mudanças**

| Documento | Papel novo |
|---|---|
| `docs/official-drivers.md` | Única fonte de "o que o rig usa" |
| `docs/local-llm-reference.md` | Tabela curta de tarefa para modelo; aponta para os drivers oficiais |
| `docs/models/README.md` | Índice dos cards. "DAILY DRIVER" só para um modelo de `official-drivers.md` |
| `reports/campaigns.html` e `bench/*/results/` | Fonte dos resultados |
| `docs/testing-plan.md`, `M4_MAX_128GB_NOTES.md` | Histórico, com aviso e data no topo |

- Os documentos históricos **não mudam de lugar**: 38 e 29 arquivos os citam.
- Uma checagem no CI falha quando `docs/models/README.md` marca como "DAILY DRIVER" um modelo fora dos drivers oficiais.
- Atualizar o `README.md` da raiz, que hoje indica o placar de julho.

**Pronto quando:** os três documentos dão a mesma resposta e a checagem passa.

## Etapa 5. Diretório `rig/`

**Problema.** O `AGENTS.md` diz que `tools/` não recebe orquestração do rig, mas o roteador, os drivers e os scripts de
serviço estão em `tools/scripts/`.

**Mudanças**

| De | Para |
|---|---|
| `tools/scripts/rig-router/` | `rig/router/` |
| `tools/scripts/rig-drivers/` | `rig/drivers/` |
| `tools/scripts/serve-*.sh` | `rig/` |
| `docs/tailnet-dns.md` | `rig/tailnet-dns.md` |
| `tools/tests/test_rig_*.py`, `test_serve_*.py` | `rig/tests/` |

- Manter em `tools/scripts/` um arquivo curto para cada `serve-*.sh`, que chama o novo com `exec`. Doze scripts de
  campanha citam esses caminhos, e vários os usam para religar o servidor do dono no fim de uma fila. Um deles é da
  campanha `qwen4-vs-flashnext-2026-12`, que está em andamento.
- Atualizar os 16 arquivos que citam `rig-drivers` ou `rig-router`, entre eles `tools/reports/drivers.py`, `.github/workflows/reports.yml`
  e a skill `rig-disk-cleanup`. Planos e specs antigos não mudam.
- Os caminhos **no rig** não mudam: `~/rig-drivers/`, `/opt/llm-router` e `/var/llm-router`.
- Este PR só move arquivos. Ele não muda comportamento.

**Pronto quando:** os testes passam e `install.sh --print` do roteador mostra as mesmas ações de antes.

## Etapa 6. `AGENTS.md`

**Problema.** São 345 linhas lidas em toda sessão. Muitas só valem para quem escreve um relatório.

**Mudanças**

1. Mover o detalhe para `docs/conventions/`: relatórios e stack (39 linhas), tamanho dos pesos (20), nomes dos modelos
   (32) e política de saídas (51). Um documento serve a qualquer agente; uma skill serviria só ao Claude Code.
2. Manter no `AGENTS.md` cada título, uma frase com a regra e o link. Os 26 links para âncoras continuam válidos.
3. **Manter por inteiro a proteção de `~/rig-drivers/`.** Um agente precisa vê-la antes de apagar algo.
4. Atualizar o mapa: `rig/`, `tools/bench-lib/`, o fim dos submódulos e a fonte dos resultados.
5. Definir o idioma: código, git, `AGENTS.md`, `README.md`, cards e relatórios em inglês. Planos, pesquisas e specs em
   português ou inglês, um idioma por arquivo.

**Pronto quando:** o arquivo tem até 200 linhas e nenhum link interno quebra.

## Etapa 7. Limpeza

Cada item que apaga algo começa com uma lista e espera a confirmação do dono.

1. **Worktrees:** 21 já entraram na `main` e não têm mudanças. Repetir a checagem no dia, com os arquivos ignorados: dez
   têm sobras de até 2,1 MB. Não remover os que estão em uso.
2. **Worktrees com edições:** `heuristic-cori-30580a` (32 arquivos), `ngram-q8-learnings` (5) e `splash-primary-driver`
   (5). Mostrar o diff e decidir caso a caso.
3. **Commits sem PR:** abrir PR ou descartar `docs/agents-rig-sessions` (1 commit) e
   `report/flashnext-base-vs-swift-2026-11` (3 commits).
4. **Ramos remotos:** 56 já entraram na `main`.
5. **`vendor/web-search-mcp`:** nada no repo o usa, e só o código compilado está versionado. Conferir a configuração das
   duas máquinas e remover.
6. **Seis campanhas `unknown`:** fechar com o status da tabela abaixo.
7. **`generated_images/`:** quatro PNGs não versionados na raiz. Mover para a campanha certa ou apagar.
8. **Links:** corrigir os 4 links quebrados em `docs/models/deepseek-v4-flash/`.
9. **Licença:** o repo público não tem uma.

| Campanha | Status sugerido | Motivo |
|---|---|---|
| `qwen3.6-27b-ud-mlx`, `qwen3.6-ud-mlx` | `abandoned` | Resultados param em 2026-07-10 |
| `phase-5-new-arrivals` | `done` | Três modelos têm veredito; o resto não foi retomado |
| `qwen38-flash-next` | `superseded` | Campanhas posteriores responderam à pergunta |
| `hermes-eval` | `abandoned` | Só existe o plano |
| `qwen3.8-harness-eval` | o dono decide | Depende de testes manuais |

## Etapa 8. Portas do rig

**Problema.** Os scripts `serve-*` escutam em `0.0.0.0` por padrão, e o roteador os acessa com `api_key: none`. Quem está
na rede local pode chegar ao modelo sem passar pelo roteador. **Isso vem da leitura dos scripts. Não foi testado no rig.**

**Limite desta etapa.** O MacBook usa as portas diretas pelo Tailscale, e o `AGENTS.md` documenta esse uso. Escutar só em
`127.0.0.1` fecharia também esse acesso. O padrão proposto fecha a rede local e mantém o Tailscale.

**Mudanças**

1. Verificar, só com leitura, quais portas respondem sem chave pela rede local e pelo Tailscale.
2. Mudar o padrão dos scripts `serve-*` para `127.0.0.1` e publicar a porta 8585 com `tailscale serve`. O roteador já
   funciona assim. O endereço `http://mac-studio:8585` não muda para os clientes.
3. Medir a latência antes e depois. Se o `tailscale serve` mudar as medições, um benchmark remoto passa o endereço de
   escuta de forma explícita.
4. Atualizar `test_serve_flashnext_splash.py`, que exige `--host 0.0.0.0`.
5. Rodar de novo o `install.sh` dos drivers no rig e reiniciar os servidores. O rig usa cópias em `~/rig-drivers/`, então
   o merge sozinho não muda nada. **Combinar o horário com o dono.**

**Pronto quando:** pela rede local, a porta 8585 recusa a conexão. Pelo Tailscale, a porta 8585 e o roteador respondem.

---

## Decisões do dono

Cada decisão tem um padrão. Sem resposta contrária, a etapa usa o padrão.

| Etapa | Decisão | Padrão proposto |
|---|---|---|
| 4 | Os modelos do LM Studio (`qwen3-coder-next`, `qwen3.6-27b`, Gemma) ainda são usados no dia a dia? | Não: passam a "medido, fora de uso" |
| 6 | Idioma de planos e pesquisas | Português ou inglês, um por arquivo |
| 8 | Quem acessa o modelo sem passar pelo roteador? | Qualquer aparelho do Tailscale; ninguém da rede local |
| 7 | Licença | MIT |
| 7 | Status de `qwen3.8-harness-eval` | `abandoned` |

Cinco ações sempre esperam um "sim" explícito: a proteção da `main`, o arquivamento dos forks, a contribuição ao projeto
original, cada exclusão da etapa 7 e o reinício dos servidores do rig.

## Execução

Cada etapa recebe um plano próprio em `docs/superpowers/plans/` quando começar. Um plano escrito agora para as oito
ficaria desatualizado depois das primeiras.
