# Página ao vivo das campanhas — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `http://mac-studio:4003/` mostra a campanha que roda no rig, com animação e dados, e reproduz os passos encerrados.

**Architecture:** um serviço em `tools/scripts/rig-live/` lê o índice de execução e os arquivos que ele aponta. `reader.py` converte os
arquivos em dados da página e não conhece HTTP. `server.py` atende HTTP e SSE (eventos do servidor para o navegador). `index.html`
desenha e não conhece o Splash. O serviço nunca abre conexão com o servidor do modelo.

**Tech Stack:** Python 3.9 do macOS, só biblioteca padrão; uma página HTML sem build e sem dependência; `launchd`; pytest.

**Spec:** [2026-12-26-campaign-live-view-design.md](../specs/2026-12-26-campaign-live-view-design.md), Parte 2.
[Mockup aprovado](../specs/2026-12-26-campaign-live-view-mockup.html).

## Global Constraints

- `python3` 3.9, nenhuma dependência, nenhum passo de build. Nada externo na página.
- **O serviço só lê, e lê só arquivos.** Nenhum pedido ao servidor do modelo. Nenhuma escrita fora do próprio log.
- Sem navegador conectado, o serviço não lê nenhum arquivo.
- Porta 4003, em `0.0.0.0`, sem chave e sem CORS. Máximo de 16 conexões SSE.
- A resposta tem só os campos deste plano. Nunca: texto de prompt ou resposta, comandos, caminhos absolutos, linhas de log.
- `campaign` e `step` de um pedido são procurados no registro e no índice. Eles nunca viram caminho.
- A animação interpola entre duas amostras e nunca extrapola.
- Limite no rig, com um navegador conectado: menos de 1% de um núcleo em média e menos de 60 MB.
- Página, código, comentários, mensagens e commits em inglês.
- Nenhum teste lê `~/.local/state`: `BENCH_REGISTRY` aponta para o diretório temporário.
- Nenhum arquivo de teste termina em `_live.py`: o `run_tests.py` ignora esses nomes.
- Nada é instalado no rig antes da Task 7, que precisa do sim do usuário.

Comando dos testes, chamado de `PYTEST` abaixo:

```bash
uv run --no-project --python 3.12 --with pytest --with pyyaml pytest -q -p no:cacheprovider
```

## Review Focus

1. **O `with_server.py` reescreve `records` no fim do passo.** A tabela não duplica nem perde linhas (Task 1).
2. **Um passo repetido usa os mesmos nomes de arquivo.** A página começa do zero e não mistura as duas tentativas (Task 2).
3. **O relógio do MacBook está errado em minutos, ou o MacBook dormiu.** A página usa o relógio do serviço e volta ao presente (Task 5).
4. **O worktree da campanha é apagado com a página aberta.** O serviço continua e mostra outra campanha ou nenhuma (Task 2).
5. **Um prompt maior que 256K ou uma resposta longa.** A grade cresce, e nenhum quadrado ou ponto some (Task 5).

## Arquivos

| Arquivo | Ação | Responsabilidade |
| --- | --- | --- |
| `tools/bench/state.py` | Modify | `read_pointers()`: o índice com o diretório da campanha |
| `tools/scripts/rig-live/reader.py` | Create | Ler os arquivos e montar os dados da página |
| `tools/scripts/rig-live/server.py` | Create | Rotas, SSE, limites e cabeçalhos |
| `tools/scripts/rig-live/index.html` | Create | A página |
| `tools/scripts/rig-live/run-live.sh`, `install.sh`, `README.md` | Create | Serviço do `launchd`, no padrão do `rig-panel/` |
| `tools/tests/test_rig_live_reader.py`, `test_rig_live_server.py`, `test_rig_live_install.py` | Create | Testes |
| `tools/tests/fixtures/rig_live/` | Create | Campanha reduzida, com dados reais |
| `docs/rig-operations.md`, `tools/README.md`, `AGENTS.md`, spec | Modify | Endereço, instalação, porta |

O `install.sh` copia `tools/bench/state.py` para o diretório do serviço. O `reader.py` importa `state` desse diretório ou, no
repositório, de `tools/bench/`.

## Formato dos dados

Os nomes abaixo valem para todas as tasks. Todo horário é epoch em segundos.

```text
snapshot = {now, local, campaigns, campaign, situation, step}
campaigns = [{id, title, live, updated}]                  # a mais recente primeiro
campaign  = {id, title, live, phases: [{id, title}], steps: [{id, phase, title, status, stage, started, ended,
             parts_done, parts_total}], current}
situation = {key, title, detail, since, until}
step      = {id, title, model_id, started, ended, estimate_s, interval_s, engine, requests, more_requests, short_requests,
             speed: [[t, read_tps, write_tps]], memory: [[t, gb]], records, other_records}
request   = {id, lane, prompt, start, end, points: [[t, done, cached, generated]], phases: [[t, "wait"|"read"|"write"]]}
record    = {kind: "probe", t, scenario, session, prompt, cached, ttft_ms, output, write_tps}
          | {kind: "tool", t, session, turn, tool, correct}
update    = {now, campaigns?, campaign?, situation?, step?: {campos simples que mudaram,
             add: {speed, memory, records}, requests: [os que mudaram, só com os pontos novos]}}
```

- `local` é verdadeiro quando o pedido vem do próprio Mac.
- `engine` é falso quando o motor não tem página de estado.
- Uma troca de passo, de `started` ou de arquivo de `engine_status` envia um `snapshot` inteiro, e não um `update`.

## Preparação

- [x] Ramo `feat/rig-live` a partir de `origin/main`, depois do merge do [PR do índice](https://github.com/snagnever/macstudio-local-llm/pull/185).
- [x] No spec, trocar "schema 8" por "schemas 8 e 9". Em 2026-12-27, 718 amostras do Splash 1.9.2 (schema 9) no rig tinham todos os
  campos que a página usa.
- [ ] Criar a fixture com um script temporário, por SSH e só em leitura. Fonte no rig:
  `~/LocalProjects/macstudio-local-llm-stackupd/bench/stack-updates-2026-12/logs/k2c2LL-262144-j3-status.jsonl` (5 MB, 268 amostras).
  Manter só os campos da tabela "Do `/status` do Splash para a página", `schema_version` e `t`. Os registros vêm de
  `bench/stack-updates-2026-12/results/k2c2LL-262144-j3-s1.jsonl` e `-s2.jsonl`, que já estão no git, juntos em um arquivo.
  O `state.json` e o arquivo de memória da fixture são montados à mão, com o `state.py`.
- [ ] Conferir que a fixture não tem `/Users/` nem texto de resposta e que tem menos de 300 KB.
- [ ] Commit: `docs(specs): plan the live page of the campaigns`.

---

### Task 1: `reader.py`, os arquivos e a conversão

**Files:** Create `reader.py`, `tools/tests/test_rig_live_reader.py`. Modify `tools/bench/state.py`, `tools/bench/tests/test_state.py`.

**Interfaces (Produces):**

```python
# state.py
def read_pointers() -> list[tuple[Path, dict]]: ...   # (diretório da campanha, índice); read_all() passa a usá-la

# reader.py
class Tail:                                    # um arquivo JSONL
    def __init__(self, path: Path): ...
    def read(self) -> tuple[bool, list[dict]]: ...   # (começou de novo?, linhas novas)
def inside(campaign: Path, relative: str) -> Optional[Path]: ...   # None quando o caminho sai da campanha
class Engine:                                  # amostras do /status → requests, speed, short_requests, more_requests
    def add(self, t: float, status: dict) -> None: ...
    def record(self, record: dict) -> None: ...      # o registro dá o cache exato e o fim
def record_of(row: dict) -> Optional[dict]: ...      # "probe", "tool" ou None (conta em other_records)
```

Regras que o spec não fixa:

- `Tail` lê por blocos e linha a linha. Um passo de 2 h tem perto de 30 MB de `/status`, e o serviço tem 60 MB.
- Uma linha completa que não é JSON é ignorada. Uma linha incompleta espera a próxima leitura.
- Um contador que diminui significa motor novo: encerra as requisições abertas e não gera ponto de velocidade.
- Uma requisição que some da amostra termina no `wall_end` do seu registro, limitado às duas amostras. Sem registro, no meio delas.
- O registro casa com a requisição de mesmo `prompt` que terminou no mesmo intervalo. Sem par, só a tabela o mostra.
- Com mais de 4 requisições grandes ao mesmo tempo, as excedentes contam em `more_requests` e não ganham pista.

- [ ] **Step 1: testes que falham.** Um teste por linha:
  - `Tail`: linha incompleta e depois completa; arquivo ausente que aparece; arquivo truncado; arquivo trocado com `os.replace`.
  - `inside`: `results/x.jsonl` passa; `../x`, `/etc/hosts` e um link simbólico para fora dão `None`.
  - Velocidade: 1.000 tokens em 2.000 ms dão 500.0; 31 tokens dão `None`; contador menor dá `None`.
  - Requisição de 1.999 tokens: sem pista, `short_requests == 1`. Requisição de 2.000 tokens: com pista.
  - Cache: `reused_tokens` cresce 5.000 e duas requisições saem da espera com `prompt_processed` 3.000 e 4.000 → 3.000 e 2.000.
    Depois do registro, vale `cached_tokens`.
  - Cada campo do Splash ausente, um por vez (parametrizado): nenhuma exceção, e só o dado que depende dele vira `None`.
  - Fixture inteira: 13 requisições têm pista, todas com prompt acima de 250.000, em 2 pistas. As encerradas com pista mais
    `short_requests` somam 91. Nenhum ponto tem `done > prompt` ou `done` menor que o anterior.
  - `record_of`: `cache_probe`, `tool_loop` e outro. O resultado não tem `content_head` nem `reasoning_tail`.
- [ ] **Step 2:** `PYTEST tools/tests/test_rig_live_reader.py` → falha: `No module named 'reader'`.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** `PYTEST tools/tests/test_rig_live_reader.py tools/bench/tests/test_state.py` → passa. Os números 13, 2 e 91 foram
  contados no arquivo original em 2026-12-27: se não baterem, o erro está na fixture ou no código.
- [ ] **Step 5:** commit `feat(rig-live): read the files of a step and turn them into page data`.

### Task 2: a campanha, a situação e as mudanças

**Files:** Modify `reader.py`, `test_rig_live_reader.py`.

**Interfaces (Produces):**

```python
def situation(document: dict, live: bool, now: float, last_sample: Optional[float]) -> dict: ...
def estimate(document: dict, step: dict) -> Optional[float]: ...   # duração prevista do passo, em segundos
class View:                                     # o que um navegador vê; campaign=None segue a mais recente
    def __init__(self, campaign: Optional[str] = None): ...
    def snapshot(self) -> dict: ...
    def poll(self) -> Optional[tuple[str, dict]]: ...    # ("snapshot"|"update", dados), ou None sem mudança
def steps() -> list[dict]: ...                  # campanhas e passos que têm engine_status, memory ou records
def replay(campaign: str, step: str) -> Optional[dict]: ...
```

`situation.key`: `checking`, `cooldown`, `gap`, `wait_memory`, `load`, `stop_server`, `measure`, `no_engine`, `no_data`, `stopped`, `dead`, `done`,
`none`. O serviço escreve `title` e `detail`. O navegador troca o texto só em três casos, que dependem do que ele desenha: "Reading…"
ou "Writing…", "No request in the engine" e "Reconnecting".

Regras:

- Sem escolha, a campanha é a viva de `updated` mais recente. Sem campanha viva, é a de `updated` mais recente.
- O passo é `current`. Sem ele, é o último que terminou.
- `alive()` chama `ps`: no máximo uma vez a cada 5 s por campanha.
- `parts_done` é a soma de `done` das chaves.
- `memory` usa `wired_gb` do arquivo `memory`. Sem esse arquivo, usa `memory_actual.current_bytes` do motor.

- [ ] **Step 1: testes que falham.**
  - `situation`: um caso por linha da tabela "Estados" do spec, menos "Uma ou mais requisições" e "Conexão perdida". Cada motivo de
    `stopped` tem um `detail` próprio. `cooldown` com `until` no passado diz "waiting for the GPU". `no_data` só em `load` e `measure`, a
    partir de 15 s.
  - `estimate`: passos de 100, 110 e 120 s → 110; de 100 e 151 s → `None`; nenhum `ok` na fase → `None`; de 100 e 150 s → 125.
  - `View`: uma amostra nova dá `update` só com ela; nada novo dá `None`; `records` reescrito com as mesmas linhas dá `None`; reescrito com uma
    linha a mais dá só essa linha; passo novo dá `snapshot`; o mesmo passo com outro `started` dá `snapshot` sem dados antigos.
  - O diretório da campanha some entre dois `poll()`: nenhuma exceção, e a próxima campanha aparece.
  - Aplicar todos os `update` sobre o primeiro `snapshot` dá o mesmo resultado que um `snapshot` novo. A função que aplica fica no
    teste e serve de referência para o JavaScript.
  - `replay` de campanha ou passo desconhecido, ou com `../`, dá `None`.
  - Nenhuma saída tem `/Users/`, o diretório temporário ou um campo fora de "Formato dos dados".
- [ ] **Step 2:** rodar → falha por falta de `View`.
- [ ] **Step 3:** implementar. **Step 4:** rodar → passa.
- [ ] **Step 5:** commit `feat(rig-live): describe the campaign and send only what changed`.

### Task 3: `server.py`

**Files:** Create `server.py`, `tools/tests/test_rig_live_server.py`.

**Interfaces (Produces):** `server.py [--host 0.0.0.0] [--port 4003] [--hosts FILE]`; códigos de saída 64 (uso) e 69 (porta em uso).
Rotas do spec, mais `GET /api/events?campaign=<id>`.

Regras:

- `ThreadingHTTPServer`. Uma thread lê a cada 1 s e entrega a mesma mudança a todos os navegadores da mesma campanha. O último
  navegador que sai descarta a `View`.
- Um comentário SSE a cada 15 s mostra uma conexão morta. Uma escrita parada por 20 s encerra a conexão.
- Uma fila de saída com mais de 50 eventos encerra a conexão. O navegador reconecta e recebe um `snapshot`.
- `/api/replay` atende um pedido por vez.
- `local` é verdadeiro quando o endereço do cliente é igual ao endereço local da conexão.
- `Host`: sem a porta, sem o ponto final e em minúsculas. Vale um endereço IP, `mac-studio`, `macstudio.local`, `localhost` ou uma linha de
  `~/.config/rig-live/hosts`. Outro valor, ou nenhum, dá 403.
- Cabeçalhos: `Cache-Control: no-store`, `X-Content-Type-Options: nosniff` e uma `Content-Security-Policy` que permite só o código da
  própria página e `connect-src 'self'`.
- O log tem início, fim e erros. Ele não tem uma linha por pedido.

- [ ] **Step 1: testes que falham**, com o servidor real em uma porta livre:
  - `/health` → `ok`; `/` → a página; `/x`, `/../server.py` e `/%2e%2e/server.py` → 404; `POST /` → 405.
  - `Host: evil.example` → 403; `Host: 192.168.1.5:4003` → 200; um nome do arquivo `--hosts` → 200.
  - `/api/events` envia um `snapshot` e, depois de uma linha nova no arquivo, um `update`.
  - A 17ª conexão recebe 503; quando uma das 16 fecha, a próxima entra em até 20 s.
  - Sem navegador, o serviço não abre arquivos: um contador em `Tail.read` não muda em 3 s.
  - `/api/replay` com passo desconhecido → 404.
  - Nenhuma resposta tem `Access-Control-Allow-Origin`.
  - Uma exceção em `View.poll` vira uma linha no log, e a leitura seguinte funciona.
  - Conexão do próprio computador: `local` é `true`.
- [ ] **Step 2:** rodar → falha. **Step 3:** implementar. **Step 4:** rodar → passa, também com `/usr/bin/python3 server.py`.
- [ ] **Step 5:** commit `feat(rig-live): serve the page data on port 4003`.

### Task 4: a página com replay

**Files:** Create `index.html`. A página parte do mockup: mesmas cores, tipografia, disposição e textos.

**Consumes:** `/api/steps`, `/api/replay`, "Formato dos dados".

Estrutura do código, em um só arquivo: `store` (dados e aplicação de `update`), `clock` (o tempo que a tela mostra), `draw` (funções que
recebem dados e tempo). `draw` é igual no replay e ao vivo.

- [ ] **Step 1:** percurso, pistas, gráficos e tabela a partir de um `snapshot`. O que muda em relação ao mockup:
  - A grade da pista tem `ceil(prompt / 1024)` quadrados. A altura das respostas cresce de 200 em 200 pontos.
  - O eixo da velocidade vai até o próximo valor redondo acima do máximo do passo. O da memória vai até 128 GB.
  - Um passo com falha usa `--fail` e um sinal, e não só a cor. Uma campanha com muitos passos quebra a linha dentro da fase.
  - A tabela tem as colunas de `probe` ou de `tool`, e a contagem de `other_records`.
  - Todo texto dos dados entra por `textContent`. Um título com `<img onerror>` aparece como texto.
- [ ] **Step 2:** barra de replay: pausa, tempo, 10×, 30× e 120×, e a escolha de campanha e passo. O endereço guarda a escolha em
  `#replay=<campanha>/<passo>`.
- [ ] **Step 3:** abrir no navegador com a fixture e comparar com o mockup no mesmo instante do passo: frase, pistas, velocidades e linhas da
  tabela iguais. Olhar 1280 px e 375 px, claro e escuro, e `prefers-reduced-motion`. O console não tem erro.
- [ ] **Step 4:** commit `feat(rig-live): replay a finished step in the browser`.

### Task 5: o modo ao vivo

**Files:** Modify `index.html`. Create, só para a verificação e fora do git, um script que copia a fixture linha a linha com o tempo real.

Regras:

- O tempo da tela é o do serviço menos 1,4 × `interval_s`, e nunca passa da última amostra. `interval_s` é a mediana dos últimos intervalos.
- O relógio do navegador serve só para medir o tempo entre dois quadros. Ao voltar de uma aba oculta, a tela vai direto ao presente.
- `EventSource` reconecta. Enquanto isso a página mostra "Reconnecting", com os dados esmaecidos.
- Com 503, a página diz que há 16 páginas abertas e tenta de novo a cada 30 s.
- Com `local`, a página não anima e diz por quê.
- Mais de uma campanha viva mostra o seletor. Sem campanha viva, a página mostra a última e a lista de passos com replay.

- [ ] **Step 1:** implementar a conexão, `update`, `clock` e as situações da Task 2.
- [ ] **Step 2: verificar no navegador**, com o script a alimentar os arquivos:
  - A página mostra uma amostra nova em até 10 s.
  - O script para por 20 s: o movimento para, e a página diz há quanto tempo não há dado.
  - O serviço reinicia: a página reconecta sem recarregar.
  - Cada situação da Task 2, com um `state.json` montado, em 1280 px e em 375 px.
  - Relógio falso 10 minutos adiantado (`Date.now` trocado): a tela não muda.
  - Prompt de 400.000 tokens e resposta de 5.000: todos os quadrados e pontos aparecem.
  - O objeto `store` é igual ao `snapshot` novo depois de 50 `update`.
- [ ] **Step 3: custo do serviço** no MacBook, com um navegador e a fixture por 60 s: `ps -o %cpu,rss,time`. Registrar os números no README.
- [ ] **Step 4:** commit `feat(rig-live): follow the campaign that runs`.

### Task 6: instalação e documentação

**Files:** Create `install.sh`, `run-live.sh`, `README.md`, `tools/tests/test_rig_live_install.py`. Modify os documentos da tabela "Arquivos".

- `install.sh [--print]`, `install.sh stop [--print]`. Códigos 64, 66, 69 e 77 como no `rig-panel/install.sh`. Variáveis de teste:
  `LIVE_ROOT`, `LIVE_STATE`, `LIVE_PLIST`, `LIVE_INSTALL_TEST=1`.
- Destino `~/.local/opt/rig-live/`; serviço `local.rig-live`, com `ProcessType` `Background`, `LowPriorityIO`, `RunAtLoad` e `KeepAlive`.
- O serviço roda com `/usr/bin/python3` e `env -i`. O log é `~/Library/Logs/rig-live.log`, com troca em 20 MB.
- `~/.config/rig-live/hosts` recebe o nome da tailnet, lido com `tailscale status --self --json`. No rig, o comando não está no
  `PATH`: ele é `/Applications/Tailscale.app/Contents/MacOS/Tailscale`. Sem ele, o script diz como criar o arquivo. O script não imprime o
  nome. Um arquivo que já existe não muda.
- O script informa o estado do firewall e não o muda.

- [ ] **Step 1: testes que falham:** `--print` não cria nada e mostra cada ação; a instalação de teste cria os cinco arquivos e um plist
  válido (`plutil -lint`, marcado `mac`); a segunda instalação atualiza; `stop` remove só o plist; argumento desconhecido → 64; o serviço
  copiado inicia do destino e responde em `/health`, sem o repositório no `PYTHONPATH`.
- [ ] **Step 2:** rodar → falha. **Step 3:** implementar. **Step 4:** rodar → passa.
- [ ] **Step 5:** documentos. O README diz o que a página lê, o que ela não mostra e que ninguém deve abri-la no Mac Studio durante uma
  medição. `docs/rig-operations.md` ganha o endereço, a porta e a linha de "After a merge"; `tools/README.md` ganha a linha do diretório.
- [ ] **Step 6:** as cinco checagens de `tools/README.md`, uma revisão independente do ramo e o PR.
- [ ] **Step 7:** commit `feat(rig-live): install the live page as a service of the rig`.

### Task 7: no rig (depois do merge, com o sim do usuário)

Esta task muda o rig. Pedir o sim antes de cada item e seguir "Share the rig" do `AGENTS.md`.

- [ ] Instalar com o rig livre. Abrir a página no MacBook e no celular, pela tailnet e pela rede local.
- [ ] Medir o custo por 10 minutos com um navegador, durante uma campanha com o índice: menos de 1% de um núcleo e menos de 60 MB.
- [ ] Teste de interferência do spec: braço de 32K, ordem `a b b a`, comparação com `stats.py boots`. O serviço fica ligado se o intervalo
  de 95% da razão incluir 1 e a razão ficar abaixo de 1,02. O mesmo teste, em separado, decide o `--sensors`.
- [ ] Se o limite não for cumprido: `install.sh stop`, e registrar o resultado no README.

## Execução

Recomendação: **nativa**, nesta sessão, com uma revisão independente no fim. As Tasks 1 a 5 usam o mesmo formato de dados, e a página
precisa de alguém que viu o mockup e os dados reais.
