# Índice de execução e página ao vivo das campanhas — desenho

Data: 2026-12-26. Estado: aprovado pelo usuário em 2026-12-26. Mockup:
[2026-12-26-campaign-live-view-mockup.html](2026-12-26-campaign-live-view-mockup.html).

## Por quê

O usuário quer ver, em uma página web servida pelo Mac Studio na rede local, os passos das campanhas enquanto elas rodam. A
página combina animação com os dados capturados: velocidades, passos, memória e resultados.

Os dados já existem, mas nada os liga:

- O `run_queue.py` e o `with_server.py` gravam em caminhos fixos dentro da campanha. Nenhum arquivo diz qual campanha está
  ativa, nem em qual dos worktrees do rig (12 em 2026-12-26).
- Entre dois passos, o estado existe só na saída do `run_queue.py`. Em 2026-12-26, 8 minutos após o início da fila de smoke da
  `splash192-quick-2026-12`, `logs/` só tinha pastas vazias. A saída estava em um arquivo temporário de outra sessão.
- As fases da fila têm id, mas o título está em comentários livres.

O trabalho tem duas partes. A parte 1 é útil sem a parte 2.

1. **Índice de execução:** um JSON por campanha que diz o que roda e onde está cada dado.
2. **Página ao vivo:** um serviço no rig que lê o índice e mostra a campanha.

## Objetivos

1. Toda campanha nova que usa `tools/bench/` escreve o índice, sem código próprio.
2. As fases, os passos e as etapas aparecem sem cadastro manual, lidos da fila que de fato roda.
3. A página mostra em até 10 s o que o motor faz: ler o prompt, reusar o cache, escrever a resposta, esperar.
4. A página reproduz um passo encerrado (replay) com os mesmos dados.
5. A página abre em qualquer aparelho da rede local e da tailnet, inclusive no celular.

## Não objetivos

- Controlar a fila ou o modelo. A página só lê. O painel de modelos (porta 4002) continua com essa função.
- Dar vereditos ou comparar braços. O `decide.py` de cada campanha faz isso com a regra do `plan.md`.
- Migrar campanhas encerradas. Elas ficam congeladas.
- Trocar o painel publicado de campanhas (`reports/campaigns.html`) ou publicar a página ao vivo no GitHub Pages.
- Animar motores sem página de estado (oMLX, llama.cpp). Eles mostram passos, memória e resultados.

## Antiobjetivos

- **Alterar uma medição.** Uma página que muda a velocidade medida é pior que nenhuma página.
- **Parar uma medição.** Uma falha do índice ou da página nunca encerra uma fila ou um passo.
- **Movimento sem dado.** Cada elemento que se move representa um número gravado. Sem dado novo, o movimento para.

## Decisões

| Tema | Decisão | De quem |
| --- | --- | --- |
| Caminhos padrão e um JSON que aponta para os dados | Sim | usuário |
| Fases lidas automaticamente | Sim, da fila | usuário pediu; a fonte é escolha minha |
| Onde a página roda | No Mac Studio, na web, na rede local | usuário |
| Rede | Porta 4003 em `0.0.0.0`, sem chave, só leitura | minha escolha |
| Fonte dos dados | Só arquivos. O serviço não faz pedidos ao servidor do modelo | minha escolha |
| Tecnologia | `python3` 3.9 do macOS, sem dependências; uma página HTML sem build | minha escolha |
| Idioma da página | Inglês, como as outras páginas do repositório | minha escolha |
| Temperatura e potência da GPU | Desligadas por padrão até um teste no rig | minha escolha |

Sobre a rede: em 2026-12-25 o usuário aceitou que a rede local use o modelo sem chave
([repo-health](2026-12-25-repo-health-design.md), item 5). Esta página expõe menos que isso.

---

# Parte 1: o índice de execução

## Arquivos

| Arquivo | Conteúdo | Quem escreve |
| --- | --- | --- |
| `bench/<campanha>/logs/state.json` | O estado da campanha e os caminhos dos dados | `run_queue.py`, `with_server.py` e as sondas |
| `~/.local/state/rig-campaigns/<campanha>.json` | O caminho do `state.json`, em qualquer worktree | `run_queue.py`, `with_server.py` |

Os dois ficam fora do git: `logs/` já é ignorado, e o segundo está fora do repositório. O id da campanha é o nome do diretório.

O ponteiro tem `schema`, `campaign`, `state` (caminho absoluto) e `updated`. Ele não é apagado no fim, para o replay. Um leitor
ignora um ponteiro cujo destino não existe. `BENCH_REGISTRY` troca o diretório nos testes.

## `state.json`, versão 1

```json
{
  "schema": 1,
  "campaign": "splash192-quick-2026-12",
  "title": "Splash 1.9.2 with the Flash-Next driver (Swift 1.5) and Qwen4",
  "updated": 1798341000.2,
  "runner": {
    "kind": "queue",
    "file": "scripts/queue-a.txt",
    "pid": 55766,
    "pid_started": "Sat Dec 26 23:03:58 2026",
    "started": 1798337038.0,
    "ended": null
  },
  "activity": {"kind": "step", "since": 1798340400.0, "until": null, "reason": null},
  "current": "a128-s182-1",
  "phases": [
    {"id": "a128", "title": "Splash 1.8.2 against 1.9.2, 128K", "queue": "scripts/queue-a.txt"}
  ],
  "steps": [
    {
      "id": "a128-s182-1",
      "phase": "a128",
      "title": null,
      "status": "running",
      "stage": "measure",
      "stage_since": 1798340431.0,
      "started": 1798340400.0,
      "ended": null,
      "exit_code": null,
      "run": "fn1c-s182-speedall-131072-b1",
      "model_id": "flashnext-concise",
      "parts_total": 5,
      "parts": {
        "fn1c-s182-speedall-131072-b1": {
          "plan": ["cold", "identical", "append", "middle_mutation", "tool_turn"],
          "done": 1,
          "current": "identical"
        }
      },
      "files": {
        "line_log": "logs/lines/a128-s182-1.log",
        "records": "results/fn1c-s182-speedall-131072-b1.jsonl",
        "memory": "logs/fn1c-s182-speedall-131072-b1-mem.jsonl",
        "engine_status": "logs/fn1c-s182-speedall-131072-b1-status.jsonl",
        "server_log": "logs/fn1c-s182-speedall-131072-b1-server.log"
      }
    }
  ]
}
```

Regras:

- **O índice aponta e não copia medições.** Velocidade, memória e tokens ficam só nos arquivos originais.
- Os caminhos são relativos ao diretório da campanha. Todo horário é epoch em segundos.
- Um campo novo não muda `schema`. Mudar o significado de um campo ou remover um campo muda.
- Um leitor ignora campos que não conhece.
- Uma segunda fila da mesma campanha mantém os passos da primeira. A chave é o `id` do passo.
- `title` vem da linha `title:` do `campaign.yaml`, lida como texto, sem biblioteca de YAML. Sem ela, vale o id.
- Um passo que já tem código em `logs/done/` entra como `ok` ou `failed`. Seus horários ficam `null` se o índice não os tinha.

### Valores

| Campo | Valores |
| --- | --- |
| `activity.kind` | `check` (guard e servidor em uso), `cooldown` (espera do `idle`), `gap` (pausa entre passos), `paused` (`rig pause`: uma pessoa usa o rig), `step`, `stopped`, `done` |
| `activity.reason`, só em `stopped` | `held`, `server_running`, `idle_timeout`, `disk`, `swap`, `wired`, `stop_file`, `signal`, `error` |
| `step.status` | `pending`, `running`, `ok` (código 0), `failed` (outro código), `interrupted` (um sinal encerrou a fila; o passo roda de novo) |
| `step.stage`, escrito pelo `with_server.py` | `wait_memory`, `load`, `ready_check`, `measure`, `stop_server`, `null` no fim |

`activity.until` é o fim previsto de `cooldown` e `gap`. O `cooldown` pode passar desse horário enquanto a GPU não esfria.

### Quem conduz: `runner`

- `kind: queue`: o `run_queue.py`. Só ele escreve `runner` e `activity`. `can_pause: true` diz que a fila atende ao `rig pause`.
- `kind: server`: um `with_server.py` iniciado sem a fila, ou seja, sem `BENCH_STEP`. Ele assume o `runner` e a `activity`, com
  `file: null`, quando o `runner` anterior terminou ou morreu. Se uma fila viva existe, ele só cria o próprio passo.
- Um sinal que atinge só o `with_server.py` de uma fila dá um passo `failed`, e a fila continua. `stopped` com `signal` só existe
  quando o sinal atinge o `runner`.

### Campanha morta

O leitor considera a campanha morta quando `activity.kind` não é `stopped` nem `done` e o processo `pid` não existe, ou existe com
outro horário de início (`ps -o lstart=`, lido com `LC_ALL=C` e `TZ=UTC`). O segundo teste evita confundir um pid reutilizado.

## Fases

A fila já tem `<phase> <id> <command>`. O título vem de uma linha nova, opcional:

```text
#: a128 | Splash 1.8.2 against 1.9.2, 128K
#: a128 s182-1 | Splash 1.8.2, first start
a128 s182-1 bash scripts/run-arm.sh fn1c 1.8.2 speedall 131072 1
```

- Uma linha `#:` é um comentário para uma versão antiga do `run_queue.py`. A fila continua válida nela.
- Sem título, o leitor mostra o id.
- Uma linha `#:` que cita uma fase ou um passo inexistente é erro da fila (código 65), também no `--dry-run`.
- O `plan.md` não é fonte de fases. Ele é texto livre e pode divergir do que roda.

## Partes de um passo

Uma parte é um cenário ou uma sessão dentro de `--run`. O `with_server.py` passa `BENCH_STATE` (caminho do `state.json`) e
`BENCH_STEP` (id do passo) ao comando. A sonda anuncia o plano no início e cada parte ao começar e ao terminar.

- `cache_probe.py` anuncia os cenários com `--session-id` como chave. Duas sondas em paralelo usam duas chaves.
- `tool_loop.py` anuncia os turnos da mesma forma.
- Um script da campanha usa a função do módulo ou o comando:
  `python3 "$TOOLS/state.py" part --key s1 --plan cold,append --current cold --done 0`
- Um arquivo extra da campanha entra com `python3 "$TOOLS/state.py" file --key requests results/x.jsonl`.
- Sem `BENCH_STATE`, a chamada não faz nada e sai com código 0.
- No `cache_probe.py`, cada cenário em cada repetição conta como uma parte.
- **O total de partes não é adivinhado.** `with_server.py --parts N` grava `parts_total`. Sem a opção, a página mostra só quantas
  partes terminaram. Um passo com 20 sessões em sequência, por exemplo, usa `--parts 20`.

Quando o `with_server.py` roda sem a fila, ele cria o passo com o id igual a `--name`, sem fase.

## Escrita

Um módulo novo, `tools/bench/state.py`, faz toda a escrita. Python 3.9, sem dependências.

1. Pega o lock de `logs/state.lock` (`fcntl.flock`), com espera máxima de 1 s.
2. Lê o arquivo, muda só os campos do chamador, escreve em um arquivo temporário e troca com `os.replace`.
3. Se o lock, a leitura ou a escrita falhar, registra uma linha no log e volta. **Nenhuma exceção sai do módulo.**
4. O chamador guarda a mudança que falhou. A próxima escrita dele a inclui. O `with_server.py` tenta de novo a cada amostra.

O índice é escrito nas transições, não a cada amostra. Um `state.json` ilegível é movido para `state.json.bad-<horário>`, e um
novo começa a partir da fila.

## Outras mudanças

- `run_queue.py` define `BENCH_STATE` e `BENCH_STEP` no ambiente de cada linha.
- `rig_state.idle()`, `rig_state.guard()` e `may_start()` passam a informar o motivo da recusa. Os códigos de saída não mudam.
- `with_server.py --sensors`: grava `logs/<nome>-sensors.jsonl` a cada 5 s, com `t`, temperatura, potência e uso da GPU, a
  partir do `macmon`. Desligado por padrão. A opção vira padrão só se o teste do rig (abaixo) não mostrar custo.
- `rig.py status` mostra uma linha por campanha do registro: passo, etapa e fila viva ou morta. O `pgrep` continua como a guarda
  de `load` e `unload`, porque ele também vê campanhas antigas.
- `tools/bench/README.md`: as seções "Write a campaign" e "What a run records" ganham o índice e as linhas `#:`.
- `AGENTS.md`: uma regra nova diz que uma campanha nova dá título às fases e usa os caminhos do `with_server.py`.

Uma campanha em execução não é afetada pelo merge: ela usa as ferramentas do próprio worktree.

## Testes da parte 1

- Fila com título, sem título e com `#:` inválido.
- Transições de um passo com o servidor falso que os testes de `with_server.py` já têm.
- Segunda fila na mesma campanha; retomada com `logs/done/` preenchido.
- Dois processos que escrevem ao mesmo tempo: nenhuma mudança se perde.
- Diretório sem permissão de escrita, lock preso e JSON corrompido: o passo termina com o mesmo código de saída.
- Sinal na fila durante cada etapa: `activity` termina em `stopped` com `signal`, e o passo em `interrupted`.
- Sinal só no `with_server.py`: passo `failed`, e a fila continua.
- `with_server.py` sem fila: depois de uma fila encerrada, depois de uma fila morta e ao lado de uma fila viva.

---

# Parte 2: a página ao vivo

## O que a pessoa vê

O mockup mostra a tela com dados reais: a Task 2 da `stack-updates-2026-12`, no terceiro passo de duas sessões de 256K.

1. **A frase do momento.** Uma linha grande diz o que o motor faz agora, por exemplo "Reading two prompts". Abaixo ficam o passo,
   o tempo decorrido e a estimativa do que falta.
2. **O percurso.** Cada fase é um grupo com título. Cada passo é uma estação: encerrado, atual, com falha ou pendente. O passo
   atual enche conforme as partes terminam, quando `parts_total` existe.
3. **As pistas.** Cada requisição ativa tem uma pista, até 4. Esta é a parte animada e o elemento principal da página.
4. **Os gráficos do passo.** Velocidade de leitura, velocidade de escrita e memória, cada um com seu eixo.
5. **As medições encerradas.** Uma tabela com uma linha por registro de `records`, a mais nova primeiro.

### A pista

- Um quadrado representa 1.024 tokens do prompt. Um prompt de 256K tem cerca de 250 quadrados.
- Quadrado vazio: o motor ainda não leu. Azul: leu. Verde-água: veio do cache.
- Um ponto laranja representa um token da resposta.
- Um prompt novo enche em minutos. Um prompt em cache enche de uma vez. Essa diferença é o que a página deve deixar óbvio.
- Ao terminar, a pista fica esmaecida até outra requisição ocupar o lugar.
- Uma requisição com menos de 2.000 tokens de prompt e menos de 200 tokens de resposta não ganha pista. A página conta essas como
  "short requests". Um teste de qualidade tem prompt curto e resposta longa, então ganha pista.
- Um ponto é 1 token da resposta. Ele é 10 tokens quando uma resposta do passo passa de 5.000, e 100 quando passa de 50.000.

A cor segue o significado em toda a página: azul é leitura, laranja é escrita, verde-água é cache. As três são os três primeiros
slots da paleta de referência da skill `dataviz`, validados para uso em conjunto nos modos claro e escuro.

### Texto ao vivo

O usuário pediu em 2026-12-27 a pergunta e a resposta em tempo real, com animação própria. A campanha liga com `with_server.py --live-text`.

- `bench2.py` pede a resposta em partes (`stream: true`) e grava o texto novo em `logs/<nome>-text.jsonl` a cada 0,25 s. Vale para
  Splash e oMLX. Sem a opção, nada muda. A resposta, a nota e o registro são os mesmos com ela e sem ela.
- O serviço envia só o texto novo, a cada segundo. Quem abre a página no meio de uma pergunta recebe os últimos 20.000 caracteres.
- A pergunta ganha uma marca azul conforme o modelo a lê. O pensamento novo entra em laranja e esfria até cinza, em uma janela de altura fixa.
  A resposta fica separada, no formato da lista de perguntas. No Splash, ponto vazado é pensamento e ponto cheio é resposta.
- "Pause to read" para o texto e abre tudo o que chegou. "Follow again" volta ao momento atual.
- O replay não tem texto ao vivo. Com menos movimento pedido pelo sistema, ou no próprio Mac Studio, o texto aparece sem animação.
- Alternativas rejeitadas: um proxy entre o cliente e o motor, porque entra no caminho da medição; e o texto só no fim, porque não é ao vivo.
- A opção fica desligada por padrão. `bench/live-text-cost-2026-12` não achou perda de velocidade no Splash 1.9.2 nem no
  oMLX 0.8.8, com ruído perto de 2%. Pela regra do teste, ela pode ser o padrão no oMLX. Ela continua uma escolha de cada campanha.

### Estados

| Situação | O que aparece |
| --- | --- |
| `cooldown` ou `gap` | "Cooling down before the next step" e a contagem até `until`; depois dele, "waiting for the GPU" |
| `wait_memory` | "Waiting for free memory" e há quanto tempo. O `with_server.py` ainda não grava amostras nesta etapa |
| `load`, `ready_check` | "Loading the model" e a memória que cresce |
| `stop_server` | "Stopping the model" e há quanto tempo. As amostras já terminaram |
| `measure` sem requisição ativa | "No request in the engine" e há quanto tempo |
| Uma ou mais requisições | "Reading…", "Writing…" ou as duas, com as pistas |
| Motor sem página de estado | "This engine reports no live progress", mais partes, memória e registros |
| Em `load` ou `measure`, sem amostra nova por mais de 15 s | O movimento para e a página diz há quanto tempo não há dado |
| `stopped` | O motivo em palavras e o que fazer, por exemplo "Another model server is running" |
| Fila morta | "The queue ended without closing", com o horário da última escrita |
| Nenhuma campanha ativa | A última campanha e a lista de passos com replay |
| Conexão perdida | "Reconnecting", com os últimos dados esmaecidos |

Com mais de uma fila viva, a página mostra a de `updated` mais recente e um seletor. O rig roda um modelo por vez, então isso é raro.

### Estimativa

O tempo restante do passo é a mediana da duração dos passos encerrados com `ok` da mesma fase, menos o decorrido. Sem um passo
encerrado na fase, a página não mostra estimativa. Ela também não mostra quando o mais longo desses passos passa de 1,5 vez o mais
curto: a fase mistura contextos ou modelos, e a mediana não vale.

### A tabela de medições

| Registro | Reconhecido por | Colunas |
| --- | --- | --- |
| `cache_probe.py` | campo `scenario` | As do mockup |
| `tool_loop.py` | campo `turn` | Sessão, turno, ferramenta, certo ou errado |
| Outro | | Só a contagem: "12 records" |

Um arquivo extra que a campanha registra com `state.py file` fica no índice, mas a primeira versão da página não o lê.

### Nomes dos cenários

| `scenario` | Na página |
| --- | --- |
| `cold` | New prompt |
| `identical` | Same prompt again |
| `append` | Prompt plus a turn |
| `middle_mutation` | Change in the middle |
| `tool_turn` | Prompt plus a tool result |

Um cenário fora da lista aparece com o próprio nome.

## O serviço

Um diretório novo, `tools/scripts/rig-live/`, com `server.py`, `index.html`, `install.sh`, `run-live.sh`, `README.md`. O padrão é o
do `rig-panel/`: `launchd` do usuário, início no login, log em `~/Library/Logs/rig-live.log`, `install.sh --print` e `stop`.

| Rota | Resposta |
| --- | --- |
| `GET /` | A página |
| `GET /api/events` | SSE: um evento `snapshot` ao conectar, depois `update` com o que mudou |
| `GET /api/steps` | Campanhas e passos com dados para replay |
| `GET /api/replay?campaign=<id>&step=<id>` | As séries completas do passo, no formato do `snapshot` |
| `GET /health` | `ok` |

Qualquer outro método ou rota responde 405 ou 404. `campaign` e `step` são procurados no registro e no índice; nunca viram
caminho de arquivo.

### Leitura dos arquivos

- Uma thread lê os arquivos a cada 1 s, e só enquanto há um navegador conectado. Sem navegador, o serviço não lê nada.
- Ela guarda a posição de cada arquivo e lê só o que é novo. Uma última linha incompleta espera a próxima leitura.
- Se o inode mudou ou o arquivo encolheu, ela lê de novo desde o início. Isso acontece sempre: o `with_server.py` reescreve o
  `records` no fim do passo.
- O máximo é de 16 conexões SSE. A seguinte recebe 503.

### Do `/status` do Splash para a página

O serviço converte cada amostra para um formato sem relação com o motor. Campos lidos do Splash (schemas 8 e 9):

| Dado da página | Origem |
| --- | --- |
| Pistas | `active_requests[]`: `id`, `phase`, `prompt_tokens`, `prompt_processed`, `generated_tokens`, `age_ms` |
| Velocidade de leitura | Δ`metrics.prefill_input_tokens` ÷ Δ`metrics.prefill_wall_ms` |
| Velocidade de escrita | Δ`metrics.decode_output_tokens` ÷ Δ`metrics.decode_wall_ms` |
| Memória do motor | `memory_actual.current_bytes` |
| Requisições curtas | Δ`requests.completed` menos as que tiveram pista |

- **As velocidades usam contadores acumulados**, então uma requisição que começa e termina entre duas amostras também conta.
- A velocidade é a do tempo ocupado. Um intervalo com menos de 32 tokens não gera ponto: a linha tem uma lacuna, não um zero.
- **Cache por requisição é uma estimativa.** O Splash dá só o total, em `cache.reused_tokens`. O aumento do total em um intervalo
  vai para as requisições que saíram da espera nele, por ordem de `id`, até o `prompt_processed` de cada uma. Quando o registro
  chega, o valor exato substitui a estimativa.
- Um campo ausente vira `null`, e a parte correspondente da página some. Uma versão nova do Splash não derruba o serviço.
- A memória do sistema vem de `memory` (`wired_gb`). É ela que aparece no gráfico; a do motor só a substitui quando falta.

### Animação

- O navegador mostra o passado recente: 1,4 vez o intervalo entre as amostras, ou 7 s para amostras de 5 s. Ele interpola em
  linha reta entre duas amostras e nunca extrapola.
- O deslocamento usa o relógio do servidor, enviado em cada evento.
- As pistas são `canvas`; os gráficos são SVG. A animação para com a aba oculta.
- Com `prefers-reduced-motion`, a tela muda a cada amostra, sem transição.
- O replay usa o mesmo código, com pausa, barra de tempo e velocidades 10×, 30× e 120×.

## Proteção da medição

- O serviço não abre conexão com o servidor do modelo.
- `launchd` com `ProcessType` `Background` e `LowPriorityIO`: o macOS dá prioridade às medições.
- A animação roda na GPU de quem abre a página. **O README diz para não abrir a página no próprio Mac Studio durante uma
  medição.** Se o pedido vem de um endereço do próprio Mac, a página abre sem animação e explica o motivo.
- Limite de aceite no rig, com um navegador conectado: menos de 1% de um núcleo em média e menos de 60 MB.

### Teste no rig, antes de deixar o serviço ligado

Mesmo braço e contexto de 32K, ordem `a b b a`: `a` com o serviço parado, `b` com o serviço ligado e a página aberta no MacBook.
Comparar com `stats.py boots`. O serviço fica ligado se o intervalo de 95% da razão do `T_turno` incluir 1 e a razão ficar abaixo de
1,02. Com 2 repetições por lado o ruído é grande, então um resultado acima do limite pede mais 2 por lado antes da decisão. O
mesmo teste, em separado, decide o `--sensors`. Os dois precisam do rig livre e do sim do usuário.

## Rede e privacidade

- O endereço é `http://mac-studio:4003/` na tailnet e `http://<nome ou IP do Mac>:4003/` na rede local.
- O serviço aceita só cabeçalhos `Host` conhecidos: `mac-studio`, `macstudio.local`, `localhost`, o nome da tailnet (lido de um
  arquivo local, nunca do repositório) e um endereço IP. Isso impede que um site externo leia a página pelo navegador.
- A resposta tem só os campos deste documento. Ela não tem comandos, caminhos absolutos nem linhas de log.
  Os textos de prompt e de resposta também ficam fora, com uma exceção pedida pelo usuário em 2026-12-27: as perguntas de um
  teste de qualidade e as respostas a elas. As perguntas são de datasets públicos. O texto vem só quando a pessoa abre a pergunta.
  A segunda exceção é de 2026-12-27, também a pedido do usuário: o texto ao vivo (abaixo).
- Sem CORS e sem conteúdo externo na página.
- Os textos das perguntas e das respostas entram na página como nós de texto, nunca como HTML. Desde 2026-12-27, a pedido do usuário,
  `format.js` desenha fórmulas, markdown e cores de código. As fórmulas usam a biblioteca Temml, que fica no repositório; o navegador só
  a pede quando há uma fórmula. O serviço continua sem dependências e a página continua sem build.
- O `install.sh` informa se o firewall do macOS bloqueia a porta. Ele não muda o firewall.

## Testes da parte 2

- Conversão do `/status` contra uma amostra real reduzida da `stack-updates-2026-12` (`k2c2LL-262144-j3`, uma amostra a cada 10 s).
  O arquivo original está só no rig, em `logs/`. A versão reduzida entra no git como fixture; o mockup já traz os mesmos números.
- Arquivo com linha incompleta, reescrito, truncado e ausente.
- Cada linha da tabela de estados, com um `state.json` montado.
- `Host` desconhecido, rota com `..`, método diferente de GET e 17ª conexão.
- A resposta não contém os campos de texto dos registros (`content_head`, `reasoning_tail`).
- Navegador: 1280 px e 375 px, claro e escuro, `prefers-reduced-motion`, e reconexão após reiniciar o serviço.

---

# Entrega

| PR | Conteúdo | Precisa do rig? |
| --- | --- | --- |
| 1 | `state.py`, mudanças em `run_queue.py`, `with_server.py`, `rig_state.py`, sondas e `rig.py`; testes; documentação | Não. A primeira campanha nova confirma |
| 2 | `rig-live/` com replay e modo ao vivo; testes; `docs/rig-operations.md`, `tools/README.md` | Sim, para instalar e para o teste de interferência |

A `splash192-quick-2026-12` não ganha o índice: ela roda com as ferramentas do commit em que começou. A página dela exigiria um
adaptador próprio, que fica fora deste trabalho.

## O que fica para quem constrói

- A divisão interna do `server.py` e o formato exato dos eventos `update`.
- Os detalhes visuais que o mockup não mostra, dentro dos tokens de cor de `reports/index.html`.
- O texto exato das mensagens de estado, desde que digam a causa e a ação.
