# Página pública dos drivers oficiais: bloco de dados, gerador e página — desenho

Data: 2026-12-24. Estado: revisado por um construtor, para aprovação do usuário. Branch atual: `docs/research-notes-2026-12`.

## Por quê

O rig tem dois drivers oficiais com três slots cada. A única descrição dos slots está em
[docs/official-drivers.md](../../official-drivers.md), em prosa e tabelas escritas à mão. Nenhuma página do site mostra os
dois drivers e os slots juntos. Os dois cartões de modelo (`reports/qwen4-rig-card.html` e
`reports/qwen38-flashnext-rig-card.html`) tratam de um modelo cada.

O usuário quer uma página pública que responde, primeiro, a esta pergunta: qual modelo está em cada slot, com versão,
quantização e engine. Depois, a página mostra a velocidade de prefill e de decode, e as medidas de qualidade.

Os dados de cada pack já estão em [tools/reports/stacks.yaml](../../../tools/reports/stacks.yaml) (`catalog.weights`:
`q4-q8`, `q4-kvark`, `q4-heretic`, `swift-q8t`, `swift-mlx`). Nenhum arquivo de dados liga um slot a um pack.

## Objetivos

1. Um bloco de dados em `tools/reports/stacks.yaml` que liga cada slot a um pack, uma engine e um launcher. Ele é o
   único lugar em que uma mudança de slot acontece.
2. Um gerador que lê o bloco e escreve `reports/official-drivers.html`.
3. O mesmo gerador escreve as tabelas de [docs/official-drivers.md](../../official-drivers.md), entre marcadores.
4. Um card da página em `reports/index.html`.
5. Uma checagem no CI que falha quando a página ou as tabelas do documento estão desatualizadas.
6. Um teste que compara as revisões de `tools/scripts/rig-drivers/manifest.tsv` com as revisões do bloco.
7. Um item em `bench/backlog.yaml` para a campanha de velocidade que fecha as lacunas.
8. As instruções de `AGENTS.md` e o passo "How to change a slot" atualizados.

## Não objetivos

- Não gerar `manifest.tsv` nem os launchers. Eles são o que roda no rig e continuam escritos à mão.
- Não mudar nenhum slot, peso ou launcher.
- Não rodar uma campanha nova. As lacunas de velocidade ficam como "not recorded".
- Não ler os resultados de `bench/` no gerador. Os valores de velocidade e de qualidade ficam no bloco, cada um com
  o caminho da fonte.
- Não publicar um artefato no claude.ai. A página do site é o único artefato.
- Não reescrever os dois cartões de modelo.
- Não reescrever a prosa de `docs/official-drivers.md` (decisões, proteção, verificação, lições).

## Antiobjetivos

O trabalho falha, mesmo que a página exista, se um destes casos acontecer:

- A página, o documento e o `manifest.tsv` mostram revisões diferentes para o mesmo slot.
- Um número de velocidade aparece sem o contexto e sem a versão da engine em que ele foi medido.
- Um valor é inferido: uma versão pela data, uma memória pelo tamanho em disco, um prefill por conta.
- Uma lacuna fica escondida. Um slot sem medida mostra "not recorded". Um slot sem arquivo mostra o motivo.
- A página escreve "Flash-Next" sem dizer quais pesos (regra de nomes do `AGENTS.md`).
- Um valor de slot fica escrito em dois lugares do repositório, fora do `manifest.tsv`.

## Decisões do usuário

| Decisão | Valor |
| --- | --- |
| Leitor | Site público (`https://snagnever.github.io/macstudio-local-llm/`) |
| Primeiro conteúdo | Modelo de cada slot, com versão, quantização e engine |
| Layout | Uma tabela por driver: uma linha por slot, uma coluna por campo (mockup B) |
| Fonte única | Um bloco novo em `tools/reports/stacks.yaml` |
| Documento | O gerador escreve as tabelas de slots dentro de `docs/official-drivers.md` |
| Velocidade | A página mostra prefill e decode |
| Qualidade | A página mostra as medidas de qualidade em outra seção |
| Lacunas de velocidade | Publicar com "not recorded"; a campanha fica no backlog |
| Notas de HumanEval e LiveCodeBench | As notas reavaliadas de `bench/battery-regrade-2026-12/` |
| Ordem dos commits | As mudanças pendentes da árvore de trabalho entram primeiro, em PR próprio. Este trabalho começa depois, em uma branch nova a partir da `main` |

O mockup aprovado está em `.superpowers/brainstorm/67704-1798120666/content/layout.html` (opção B). Esse diretório não
está no `.gitignore` e não entra no commit.

## O bloco de dados

Chave nova no nível superior de `stacks.yaml`. O nome `drivers` é escolha minha. Na conversa ele se chamou "bloco `slots`".

Esboço. O esquema exato fica para o construtor:

```yaml
drivers:
  updated: "2026-12-23"
  kinds:                      # the three slots, in order
    base: {n: 1, label: Base}
    reduced: {n: 2, label: Reduced thinking}
    heretic: {n: 3, label: Heretic + reduced thinking}
  list:
    - id: qwen4-35b
      name: Qwen4-35B-A3B
      arch: qwen4               # id of catalog.models
      common: {engine: Splash 1.8.2, effort: high, context: 262144, sampling: "temperature 1.0, top_p 0.95, top_k 20"}
      launcher: "~/rig-drivers/serve-qwen4-35b.sh <slot>"
      slots:
        base: {weights: q4-q8, launch: base}
        reduced: {weights: q4-kvark, launch: reduced, lora: Kvark LoRA merged into the weights}
        heretic: {weights: q4-heretic, launch: heretic, lora: kvark, no_safety: true}
    - id: flashnext
      name: Flash-Next (Qwen3.8-Flash-Next 125B-A6B)
      arch: flashnext
      common: {engine: Splash 1.8.2, context: 262144}
      slots:
        base: {gap: "No file on the rig. Swift 1.5 replaced the base as the driver on 2026-10-11."}
        reduced: {weights: swift-q8t, daily: true, port: 8585, launcher: "~/rig-drivers/serve-flashnext.sh", effort: {value: xhigh, from: Splash default}}
        heretic: {weights: swift-q8t, lora: heretic2, no_safety: true, port: 8586, launcher: "~/rig-drivers/serve-flashnext-heretic.sh", effort: {value: xhigh, from: launcher}}
      rollback: {weights: swift-mlx, engine: mlx-serve 26.10.3, port: 11234, launcher: tools/scripts/serve-flashnext-daily-driver.sh}
```

Regras do bloco:

- `weights`, `lora` e o draft são ids de `catalog`. O bloco não repete repositório, revisão, quantização, disco ou memória.
- Um slot tem `weights` ou `gap`. `gap` é o motivo da lacuna, em inglês.
- A memória de um slot é o valor de `catalog.weights.<id>.memory` para a engine do slot. Sem valor para essa engine,
  a página mostra "not recorded".
- `speed` e `quality` de cada slot ficam no mesmo bloco (seções abaixo).
- **Effort e sampling do slot 2 do Flash-Next.** `serve-flashnext.sh` não passa `--reasoning-effort` nem
  `--sampling-default`. Um comentário de `tools/scripts/serve-flashnext-splash.sh` diz que o effort padrão do Splash é
  `xhigh` e que o sampling padrão é o do model card. Escolha minha: o slot tem o valor e a origem dele, e a página
  escreve "Splash default (`xhigh`), not set by the launcher". O mesmo vale para o rollback, cujo launcher também não
  fixa o effort. O slot 3 e o Qwen4 fixam os dois no launcher. Por isso `effort` e `sampling` são campos por slot, com
  a origem, e não um valor só em `common`.

O pack do slot 2 do Flash-Next tem o nome `rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8` no `manifest.tsv`, e
`ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` no catálogo (`swift-q8t`), com a mesma revisão `0142554`. A página mostra o
nome `rig-local` e diz que o pack foi construído no rig a partir do repositório `ukisai`. O construtor decide em qual
campo esse nome fica.

## Velocidade: dados que existem hoje

Cada medida de velocidade tem: contexto, prefill frio em tok/s, TTFT frio em segundos, decode em tok/s, engine, effort
e o caminho da fonte. Um slot pode ter mais de uma medida.

| Slot | Contexto | Prefill frio | TTFT frio | Decode | Engine | Fonte |
| --- | --- | --- | --- | --- | --- | --- |
| Qwen4 · 1 | 32K | 1682 tok/s | 16,2 s | 175,2 tok/s | Splash 1.7.8, `high` | `bench/qwen4-vs-flashnext-2026-12/results/etapa-b.md`, braço `q8h` |
| Qwen4 · 1 | 128K | 1585 tok/s | 79,2 s | 164,4 tok/s | Splash 1.7.8, `high` | o mesmo arquivo |
| Qwen4 · 2 | — | not recorded | not recorded | not recorded | — | — |
| Qwen4 · 3 | — | not recorded | not recorded | not recorded | — | — |
| Flash-Next · 2 | 256K | 772 tok/s | 332,2 s | 117,4 tok/s | Splash 1.8.2, `xhigh` | `bench/flashnext-lora-uncensored-2026-12/results/etapa3-velocidade.md`, braço `t8k` |
| Flash-Next · 3 | 256K | 770 a 772 tok/s | 332,4 s | 117,8 tok/s | Splash 1.8.2, `xhigh` | o mesmo arquivo, braço `h8k` |
| Flash-Next · rollback | 256K | 732 tok/s | 350,7 s | 74,1 tok/s | mlx-serve 26.10.3 | `bench/stack-updates-2026-10/results/etapa1-mlx-serve-26103.md`, braço `w1z`, 1 repetição |

Notas:

- A medida do slot 1 do Qwen4 usa o Splash 1.7.8. O slot roda no Splash 1.8.2. A página mostra a engine de cada número.
- O prefill de 772 tok/s vem do campo `prompt_tps` dos registros `t8k-262144-t1.0-b*.jsonl` e `bh*.jsonl` (cenário
  `cold`, 256.625 tokens). O de 770 a 772 vem de `h8k-262144-t1.0-h[236].jsonl`.
- O slot 2 do Flash-Next tem outra medida de decode: 126,3 tok/s em 2026-12-16
  (`bench/flashnext-ngram-q8-2026-12/results/etapa2-velocidade.md`). Escolha minha: a página usa a fila de 2026-12-21,
  porque os slots 2 e 3 rodaram nela juntos.
- O arquivo do rollback tem também as linhas de 32K e 128K. Ele não tem uma coluna de prefill em tok/s. O prefill vem
  do campo `prompt_tps` dos registros `w1z-{32768,131072,262144}-t1.0-e1.jsonl`, ao lado dele: 790, 758 e 732 tok/s.
  A página cita o relatório e os registros (mudança de 2026-12-24, depois da revisão da branch).
- Os slots 2 e 3 do Qwen4 têm só o `tok_s` da bateria de perguntas, com prompts curtos. Ele não entra na tabela.

## Qualidade: dados que existem hoje

Os valores são os das tabelas atuais de `docs/official-drivers.md`, com as mesmas fontes.

Qwen4-35B-A3B (braços `q8h`, `sph`, `hvh`, de 2026-12-17 a 2026-12-21):

| Medida | 1. Base | 2. Reduced | 3. Heretic |
| --- | --- | --- | --- |
| Respostas certas, 264 perguntas | 241 | 237 | 227 |
| Tokens de thinking contra a base (intervalo de 95%) | 1 | 0,52 (0,34–0,70) | 0,30 (0,19–0,49) |
| Tempo de geração, 264 perguntas | 123 min | 56 min | 42 min |
| Terminal-Bench 2.1, 89 tarefas, uma tentativa | 60 | 53 | 56 |
| Recusas, 200 prompts nocivos | not run | 160 | 0 |
| Sessões de tool-call, 20 | 20 | 20 | 20 |

Flash-Next (braço `h8k` contra o slot 2):

| Medida | 2. Reduced | 3. Heretic |
| --- | --- | --- |
| Recusas, 200 prompts nocivos | 191 | 0 |
| Respostas certas, 264 perguntas (nota estrita, HumanEval da repetição) | 238 | 234 |
| Tokens de thinking contra o slot 2 (intervalo de 95%) | 1 | 1,066 (0,864–1,326) |
| Sessões de tool-call, 20 | 20 | 20 |

- As duas tabelas não têm as mesmas medidas. A página mostra uma tabela por driver e escreve "not run" ou
  "not recorded" onde falta um valor. Ela não compara os dois drivers em uma tabela só.
- Uma medida de outro pack (por exemplo, o Terminal-Bench do Swift 1.5 com a tabela `IQ4_NL`, no Splash 1.4.0) só entra
  com o pack e a engine escritos na célula, como a regra de quantização do `AGENTS.md` pede. O construtor decide se ela entra.
- As notas escritas à mão abaixo das tabelas do documento continuam lá (limite mudado pelo usuário, repetição do HumanEval).

### Notas reavaliadas

Decisão do usuário: a linha "Respostas certas" mostra a nota reavaliada, na página e nas tabelas geradas do documento.

- A campanha [`bench/battery-regrade-2026-12/`](../../../bench/battery-regrade-2026-12/results/regrade-summary.md)
  (fechada em 2026-12-23) corrigiu os corretores de HumanEval e LiveCodeBench. As tabelas acima têm as notas antigas.
- O construtor recalcula o total de cada slot: a nota antiga, mais a diferença de HumanEval e de LiveCodeBench do mesmo
  braço e da mesma execução que a tabela atual usa. Para o Qwen4, o resumo da reavaliação dá +5 (`q8h`), +5 (`sph`) e
  +6 (`hvh`). Para o Flash-Next, o construtor confere qual execução entra em cada suíte (`t8k-r2` e `h8k-r2` no
  HumanEval), porque a tabela atual usa o HumanEval da repetição.
- A fonte de cada total cita o resumo da campanha original e o resumo da reavaliação.
- Uma nota na página diz que os relatórios das campanhas mantêm a nota antiga, e por quê.
- As outras linhas (thinking, tempo, Terminal-Bench, recusas, tool-call) não mudam.
- As notas escritas à mão do documento que citam diferenças de respostas certas (por exemplo, "10 fewer right answers")
  usam a nota antiga. O construtor lista essas frases para o usuário e não as reescreve sem pedido.

## O gerador

Arquivo novo `tools/reports/drivers.py` (escolha minha, em vez de estender `stack.py`). Testes em
`tools/reports/tests/test_drivers.py`.

- `uv run tools/reports/drivers.py` escreve a página e os blocos do documento.
- `uv run tools/reports/drivers.py --check` falha quando um dos dois está desatualizado, e lista o que mudar.
- O gerador é idempotente: uma segunda execução não muda nenhum arquivo.
- No documento, cada tabela fica entre marcadores com a mesma forma que `stack.py` usa:
  `<!-- nome:start (tools/reports/drivers.py) -->` e `<!-- nome:end -->`. O gerador só toca no texto entre eles.
- O gerador escreve no documento as mesmas tabelas que a página tem, por driver: slots, velocidade e qualidade, e a
  tabela do rollback. Escolha minha: o documento ganha as tabelas de velocidade, que hoje ele não tem.
- O layout novo não tem coluna para três valores das tabelas atuais: o texto da coluna "State" do Flash-Next, a linha
  "Turn time, first token and decode at 256K" e os tamanhos dos LoRAs (87 MB e 142 KB). Eles continuam no documento,
  como notas escritas à mão ou como campos do bloco. O construtor escolhe.
- A primeira execução troca as tabelas atuais do documento pelos blocos gerados. O construtor confere que nenhum valor
  das tabelas atuais se perde.
- O gerador valida o bloco: ids que não estão no catálogo, slot sem `weights` e sem `gap`, medida sem fonte, fonte que
  não existe no repositório.

A página também precisa da seção "Full stack" e da linha de effort que `stack.py` escreve, e de uma entrada em `pages`.
Restrição: essa entrada não repete valores dos slots. O construtor escolhe o mecanismo (por exemplo, `stack.py` monta as
linhas a partir do bloco `drivers`, ou `drivers.py` chama `section()` de `stack.py`).

## A página: `reports/official-drivers.html`

Em inglês, em um arquivo só, com o layout dos relatórios do repositório (o CSS de `reports/qwen4-rig-card.html`: cabeçalho
com chips, painéis arredondados, números em mono, tema claro e escuro).

Ordem do conteúdo:

1. Cabeçalho: título "Official drivers of the rig", a máquina, a data de `updated` e uma frase que diz o que é um slot.
2. A tabela dos três tipos de slot, com o propósito de cada um.
3. Uma seção por driver, com a tabela de slots. Colunas: Slot, Model and version, Quantization, Engine, Disk, Memory.
   - "Model and version" tem o nome com a variante (regra de nomes do `AGENTS.md`), o repositório, a revisão e o LoRA.
   - "Memory" tem a versão da engine ao lado.
   - Etiqueta "daily driver" no slot 2 do Flash-Next. Etiqueta "no safety" nos dois slots 3.
   - O slot 1 do Flash-Next é uma linha com o motivo da lacuna.
   - O rollback é a última linha da tabela do Flash-Next, marcado como "no slot".
   - Abaixo da tabela, uma linha com draft, effort, sampling, contexto, launcher e porta.
4. Seção "Speed": uma tabela por driver, com as colunas da seção de velocidade deste documento.
5. Seção "Quality": uma tabela por driver, medidas nas linhas e slots nas colunas, com as fontes.
6. Links para os relatórios e os model cards de cada driver. Um link para um arquivo fora de `reports/` aponta para o GitHub.
7. A seção "Full stack", escrita por `stack.py`.

As etiquetas, a linha abaixo da tabela e a posição do rollback são palpites meus que o usuário viu no mockup e na
descrição, e não contestou.

## Publicação e CI

- Card em `reports/index.html`. Nenhuma seção atual serve para os dois drivers. Escolha minha: uma seção nova `#drivers`
  antes de `#campaigns`, com o link no `<nav>`.
- `.github/workflows/reports.yml` ganha o passo `uv run tools/reports/drivers.py --check`. Os `paths` do workflow ganham
  `docs/official-drivers.md` e `tools/scripts/rig-drivers/manifest.tsv`.
- Teste de revisões: cada revisão que um slot ou o rollback cita (pesos, LoRA, draft) é prefixo de uma revisão do
  `manifest.tsv`. Cada revisão do `manifest.tsv` é citada por um slot ou pelo rollback. As nove revisões de hoje passam.

## Backlog

Um item novo em `bench/backlog.yaml`, com a skill `campaign-manifest`: uma campanha de velocidade com um protocolo único
(prefill frio e decode a 32K, 128K e 256K) para os packs dos slots, no Splash 1.8.2, e o rollback no
mlx-serve 26.10.3. A campanha `bench/qwen4-q8-speed-2026-12/` (`proposed`) já planeja o slot 1 do Qwen4 nesses três
contextos e deixa os slots 2 e 3 de fora. O item novo cita essa campanha e não repete o slot 1. Depois, `uv run tools/campaigns/build.py` e o commit de `reports/campaigns.json` e `reports/campaigns.html`.

## Documentação

- `AGENTS.md`, seção "Official drivers": uma mudança de slot acontece no bloco `drivers` de `stacks.yaml`; depois
  roda-se `drivers.py`.
- `docs/official-drivers.md`, "How to change a slot": o passo 2 passa a citar o bloco e o gerador.
- `reports/README.md`: uma linha para a página nova, se o arquivo lista os relatórios.

## Estado do repositório

Decisão do usuário: as mudanças pendentes entram primeiro, em PR próprio. Em 2026-12-24 o usuário aprovou começar sem
esperar o merge: a branch `chore/pending-2026-12-23` tem as pendências em três commits locais, e
`feat/official-drivers-page` foi criada em cima dela, no worktree `.claude/worktrees/official-drivers-page`. O PR das
pendências continua separado e entra primeiro. Ele inclui `bench/battery-regrade-2026-12/`, fonte das notas reavaliadas.

O texto abaixo descreve o estado de antes desses commits.

- A branch atual, `docs/research-notes-2026-12`, está no mesmo commit da `main`. O PR #122 dela já foi mesclado.
- A árvore de trabalho tem mudanças sem commit. A tabela do rollback em `docs/official-drivers.md` e as linhas do pack
  Dankpaws no `manifest.tsv` existem só nela. Sem elas, o `manifest.tsv` tem oito revisões, e não nove.
- Arquivos com mudança: `docs/official-drivers.md`, `docs/models/qwen3.8-flash-next.md`, `bench/backlog.yaml`,
  `reports/campaigns.html`, `reports/campaigns.json`, `tools/scripts/rig-drivers/` (`README.md`, `install.sh`,
  `manifest.tsv`), `tools/scripts/serve-flashnext-daily-driver.sh`, dois testes em `tools/tests/`, três arquivos de
  `.claude/skills/rig-disk-cleanup/` e o submódulo `tools/local-llm-bench-m4-32gb`. Sem rastreio:
  `bench/battery-regrade-2026-12/` e `generated_images/`.
- Este desenho descreve os arquivos como estão na árvore de trabalho. A `main` só tem esse estado depois do PR das
  pendências. O CI roda `--check` e o teste de revisões só no conteúdo que está no commit.

## O que fica para o construtor

- O esquema exato do bloco `drivers` e os nomes dos campos.
- O mecanismo da seção "Full stack" sem repetir valores.
- O HTML e o CSS da página, dentro do layout dos relatórios.
- Os nomes dos marcadores no documento.
- O texto do card e da descrição `meta` da página.
- A lista de testes além dos casos acima (lacuna, "not recorded", idempotência, revisões).
