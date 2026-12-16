# Campanha qwen4-vs-flashnext-2026-12 — Qwen4-35B-A3B em Q6+ como especialista ao lado do Flash-Next

> Current status: see [campaign.yaml](campaign.yaml).

> **Status: APROVADA (2026-12-09).** O usuário aprovou a proposta em 09/12. A parte executável está na [§8](#8-execução). Branch: `bench/qwen4-vs-flashnext-2026-12`, a partir da `origin/main`.
>
> **Para agentes:** REQUIRED SUB-SKILL: use superpowers:subagent-driven-development (recomendado) ou superpowers:executing-plans para executar este plano task a task. Os steps usam checkbox (`- [ ]`). Pare só nas condições de "Paradas" (§8).

Pesquisa de origem: [`research/qwen4-35b-community-20261209.md`](../../research/qwen4-35b-community-20261209.md).
Campanha anterior: [`bench/stack-updates-2026-12/results/summary.md`](../stack-updates-2026-12/results/summary.md) (NO-GO do `q4` como driver).

## 1. Perguntas

1. Em quais tarefas o Qwen4-35B-A3B em Q6 ou Q8 entrega um resultado igual ou melhor que o Flash-Next `k2`, em menos tempo?
2. O Q8 ganha do Q6 o bastante para valer 10 GB a mais? O Q6 ou o Q8 ganham do `UD-Q4_K_M` medido em 12/2026?
3. O esforço `high` no lugar de `xhigh` corta tokens sem perder qualidade?
4. O Kvark-Sparkle-2.1 corta tokens sem perder qualidade, comparado com o Qwen4 base no mesmo quant?
5. Com os parâmetros do fabricante (sem penalidade e com a saída recomendada de até 131072 tokens), o `q4` chega a 20/20 sessões certas na sonda de tool calls? Em 12/2026 ele fez 19/20 em `fp0`, e a sessão errada foi um corte no teto de 2048 tokens.
6. Quanto custa trocar de modelo no rig (parar o `k2`, subir o Qwen4 e voltar)?
7. O LeanQwen-35B-A3B, um fine-tune do Qwen4 para coding agents, faz o mesmo trabalho de agente com menos turnos e menos thinking que o Qwen4 base, no mesmo quant? (Pedido do usuário, 09/12, a partir do post [r/Qwen_AI 1yghvkl](https://www.reddit.com/r/Qwen_AI/comments/1yghvkl/).)

O Flash-Next continua como driver. O Qwen4 entra como especialista e troca de lugar com o `k2` quando a tarefa pedir. O rig serve um modelo por vez.

## 2. Por que esta campanha (o que a pesquisa mostrou)

- Nenhuma fonte comparou o Qwen4 em Q6 ou Q8 com o Flash-Next em Q4 ou mais, no mesmo hardware. As vitórias publicadas do Qwen4 usam o Flash-Next em IQ2 ou IQ3.
- O braço `q4` de 12/2026 usou o `UD-Q4_K_M` em `xhigh`. A comunidade e a Unsloth indicam uma qualidade maior com Q6+ e um gasto menor de tokens com `high`.
- A sonda de tool calls de 12/2026 usou `--max-tokens 2048`, e os harnesses usaram 32768. A Qwen recomenda até 131072 tokens de resposta e até 262144 de raciocínio em tarefas de agente (§3.1).
- A campanha de 12/2026 também rodou o perfil `fp1` (`frequency_penalty 1`), que fica fora da recomendação dos fabricantes.
- Geração 3D, animação e visão têm demos do Qwen4, mas nenhuma comparação controlada com o Flash-Next.

## 3. Braços

| braço | peso | runtime | esforço | papel |
|---|---|---|---|---|
| `k2k` | `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS`, mesma revisão de 12/2026 | Splash 1.7.8 | `xhigh` | base: o driver como ele roda hoje |
| `q8h` | `unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL` (62.3 GB) | Splash 1.7.8 | `high` | candidato a especialista |
| `q8x` | o mesmo peso | Splash 1.7.8 | `xhigh` | separa o efeito do esforço |
| `q6h` | `unsloth/Qwen4-35B-A3B-GGUF:UD-Q6_K_XL` (52.2 GB) | Splash 1.7.8 | `high` | o Q6 basta? |
| `sph` | `Egzakta/Kvark-Sparkle-2.1-35B-A3B` GGUF `Q8_0` | Splash 1.7.8 | `high` | versão menos verbosa |
| `lqh` | `headroomlabs/LeanQwen-35B-A3B-GGUF` `Q8_0` (60.0 GB, 2 partes) | Splash 1.7.8 | `high` | fine-tune para coding agents; só texto |
| `q4h` | o `UD-Q4_K_M` de 12/2026 | Splash 1.7.8 | `high` | só na Etapa B: tool calls com os parâmetros do fabricante (pergunta 5) |
| `q8m` (futuro) | `mlx-community` `oQ8e-mtp` | oMLX | `high` | runtime MLX; fora desta campanha, por decisão do usuário |

Sufixo dos braços: `k` = Splash 1.7.8 (em 12/2026, `h` era a 1.6.1 e `j` a 1.7.7). O `k2k` repete o driver na 1.7.8, porque os números da 1.7.7 não valem como base direta.

O runtime de cada braço Qwen4 é o Splash 1.7.8. Se o Splash não carregar um peso, esse braço passa para o llama.cpp (master ≥ b12973, com `--spec-type draft-mtp --spec-draft-n-max 2`), e o resumo registra a troca.

**Parâmetros.** Todo braço roda com os parâmetros que o fabricante do peso recomenda (§3.1). Nenhum braço usa o esforço `low` nem o perfil `fp1`.

### 3.1 Parâmetros recomendados pelos fabricantes (levantados em 09/12)

| peso | fonte | esforço | temperature | top_p | top_k | min_p | presence | repetition | saída |
|---|---|---|---|---|---|---|---|---|---|
| Qwen4-35B-A3B (`q8`, `q6`, `q4`) | card da Qwen, `generation_config.json`, card e docs da Unsloth | `high` (padrão); níveis `xhigh`, `high`, `low`, `off` | 1.0 | 0.95 | 20 | 0 | 0 | 1.0 | até 131072 de resposta e 262144 de raciocínio em tarefas de agente |
| Swift-1.5 Flash-Next (`k2`) | card do Swift 1.5 (avaliação), card e `generation_config.json` do Qwen3.8-Flash-Next | `xhigh` (padrão da Qwen3.8; o Swift foi avaliado em `xhigh`); níveis `xhigh`, `medium`, `low` | 1.0 | 0.95 | 20 | 0 | 0 | 1.0 | igual ao Qwen4; contexto nativo 262144 |
| Kvark-Sparkle-2.1 (`sp`) | card da Egzakta, `generation_config.json` | `high` (padrão); níveis `off`, `low`, `high`, `xhigh`; em agentes, `high` explícito | 1.0 em tarefas gerais; **0.6 em agentes de código** | 0.95 | 20 | 0 | 0 | 1.0 | 32768 na avaliação de 1 turno; 64K nos runs do OpenCode |
| LeanQwen-35B-A3B (`lq`) | card da Headroom (Modelfile do Ollama) | não declarado; herda o `high` do Qwen4 | **0.6** | não declarado; herda 0.95 | não declarado; herda 20 | 0 | 0 | 1.0 | não declarado |

Notas dos fabricantes que mudam a campanha:
- **Penalidades:** a Qwen permite `presence_penalty` entre 0 e 2 contra repetição, mas avisa que um valor alto pode misturar idiomas. A Unsloth só usa `min_p 0.01` e `presence_penalty 1.5` nos quants de 1 e 2 bits. Nenhum braço desta campanha usa penalidade.
- **Raciocínio preservado:** o Qwen4 e o Qwen3.8 mantêm o thinking dos turnos anteriores por padrão (`preserve_thinking`). O Splash não tem flag para isso, então vale o padrão do template. A auditoria da Etapa A registra se cada harness devolve o thinking ao servidor.
- **Esforço baixo em agentes:** a Qwen avisa que um esforço menor nem sempre reduz o tempo total de uma tarefa de agente.
- **Sparkle em agentes:** a Egzakta pede um guarda contra loop de tool calls. Sem ele, o modelo às vezes repete a mesma edição com thinking vazio. A matriz registra esses loops pelo timeout e pelo número de chamadas.
- **Draft:** a Unsloth recomenda o MTP com profundidade 2 no llama.cpp. O Splash escolhe o próprio draft (DFlash2). O draft muda só a velocidade, não a distribuição das respostas.

**Como a campanha aplica os parâmetros:**
- **Servidor:** cada braço sobe o Splash com `--reasoning-effort` e com `--sampling-default` para os 7 parâmetros de sampling do perfil dele. O perfil "agente" do `sp` troca só a temperatura para 0.6. Um arquivo só (`scripts/profiles.sh`) guarda os perfis.
- **Sondas da campanha** (`ptbr_probe.py`, `ferry_probe.py`, `repo_qa.py`, `vision_probe.py`): não mandam sampling nem esforço no request, então valem os padrões do servidor.
- **Sondas antigas** (`tool_loop.py` via `toolcall-probe.sh`, bateria `t1`): mandam sampling no request. A campanha passa os valores do perfil do braço por variável de ambiente.
- **Harnesses:** o `--sampling-default` só vale para o request que não manda sampling. Um proxy (`sampling_proxy.py`) fica entre o harness e o Splash, tira do request os campos de sampling, e registra o que cada harness mandava. Assim valem os padrões do servidor também nos harnesses.
- **Saída:** teto de 131072 tokens de resposta em sondas, bateria e harnesses (`CLAUDE_CODE_MAX_OUTPUT_TOKENS=131072`), raciocínio sem teto (padrão do Splash), e contexto de servidor de 262144 para caber o prompt e a resposta. Nas sondas de contexto longo, o servidor sobe com o tamanho do prompt mais 131072.

## 4. Etapas

### Etapa A — Pré-voo e smoke (~3 h)

- Espaço em disco no rig para ~225 GB de downloads (`q8`, `q6`, `sph` e `lqh`), mais o `mmproj` e o LoRA de idioma. A fila do Splash 1.7.8 registrou 460 GB livres em 09/12.
- Download dos pesos com a revisão fixada no `plan.md`.
- Para cada braço:
  - o Splash carrega o peso com a tabela n-gram;
  - HTTP 200 com o esforço e o sampling do perfil do braço;
  - uma resposta com tool call;
  - o draft que o Splash escolhe fica registrado.
- **Auditoria de parâmetros.** Uma sessão curta de cada harness (Claude Code, OpenCode, Pi e `dsh`) passa pelo `sampling_proxy.py`. O proxy registra os campos de sampling que o harness mandava, o teto de saída e se ele devolve o thinking dos turnos anteriores. A linha `Started ·` do log do Splash confirma o esforço.
- **Custo da troca.** Medir 3 vezes:
  - o tempo de `stop k2k` → `start q8h` até `/health`;
  - o primeiro prompt frio de 32K;
  - a volta para o `k2k`.

### Etapa B — Tool calls, quant e esforço (~6 h)

- **Tool calls.** `toolcall-probe.sh --sessions 20 --max-tokens 131072`, num servidor de 262144, em `k2k`, `q4h`, `q8h`, `q8x`, `q6h`, `sph` e `lqh`, só com o perfil `fp0` e o sampling do fabricante. Contar também os turnos só de thinking (`reasoning_only.py`) e a mistura de idioma (`script_mix.py`).
- **Pergunta 5.** O `q4h` com 20/20 em `fp0` mostra que a falha de 12/2026 em `fp0` veio do teto de 2048.
- **Idioma em português.** Uma sonda nova de 30 prompts em pt-BR (texto livre, explicação de código e resumo), em todos os braços. A contagem segue o `leak_eval.py` do `yi-sudo/qwen4-langfix`. Ela soma os caracteres Han, Hangul, Kana e Cirílico.
- **Velocidade.** `cache_probe` a 32K e 128K, 2 reps, em `k2k`, `q8h` e `q6h`. O Q8 decodifica mais devagar que o Q4; esta etapa mede quanto.

### Etapa C — Bateria de qualidade (~25 h)

- `run-battery.sh` com as suítes `gpqa livecodebench humaneval`, em `k2k`, `q8h`, `q8x`, `q6h`, `sph` e `lqh`, com o perfil `t1` no sampling do fabricante de cada braço, `TOOLBENCH_MAX_TOKENS=131072` e contexto de 262144.
- O `k2k` roda a mesma bateria na 1.7.8. Os números de 12/2026 eram da 1.7.7, então só servem como referência.
- Os JSONL por questão vão para `results/`, com a mediana de tokens de saída por suíte.

### Etapa D — Tarefas de especialista (~12 h)

São tarefas novas, todas com o mesmo prompt em `k2k` e no melhor braço Qwen4 das Etapas B e C (o "Qwen4 escolhido"). Cada tarefa roda 3 reps por braço, em um harness só: OpenCode, a 262144, com o perfil "agente" de cada peso.

| categoria | tarefas | o que se mede |
|---|---|---|
| Geração 3D | Gear City, cavalo low-poly, cubo de Rubik (prompts da pesquisa, §4) | abre sem erro no console; checagens da rubrica; julgamento cego em pares |
| Animação | Rafflesia (sem bibliotecas), leão-Gandalf em SVG, mais o SVGBench do `bench/harness-matrix/` | rubrica e julgamento cego; nota do SVGBench pela skill `svgbench-eval` |
| Contexto longo | relatório com agulha, isca e correção a 128K e a 256K; QA de um repo inteiro no prompt a 256K | respostas exatas; "não consta" quando o dado não existe |
| Visão | recibos e esboço para HTML | o Splash serve a visão com `--model-dir` e `--mmproj`, sem `--language-only`; o llama.cpp fica como reserva |

Em todas as tarefas: wall, tokens de saída e tokens de thinking.

**Julgamento cego.** As saídas viram capturas de tela e um vídeo curto, num navegador headless, com nomes trocados. O juiz vê os dois resultados lado a lado sem saber o braço. Claude julga com uma rubrica e o usuário julga os mesmos pares (§7).

### Etapa E — Agente de código (~15 h)

- **Matriz.** 7 tarefas × 4 harnesses × 3 pesos (`k2`, Qwen4 escolhido, `lqh`) × 2 reps = 168 sessões, com o método de 12/2026, mas com o contexto de 262144, a saída de 131072 e o perfil "agente" de cada peso, pelo `sampling_proxy.py`. Por sessão: prontas, `wall_s`, chamadas ao modelo, tokens de thinking e tokens visíveis.
- **Pares do Claude Code.** `rc2` e `rc2s` em `k2`, no Qwen4 escolhido e no `lqh`, com `CLAUDE_CODE_MAX_OUTPUT_TOKENS=131072`, a 262144. A pergunta é se o `high` reduz os 2× de tokens de 12/2026.

### Etapa F — Fechamento (~2 h)

- `results/summary.md` com as respostas às 6 perguntas e um veredito por categoria.
- Report público em `reports/`, com o card no `index.html`.
- Card do modelo atualizado em `docs/models/qwen4-35b-a3b.md`.

**Total estimado: ~66 h de rig**, com a visão e o `lqh`, sem o `q8m`. O teto de 131072 e o contexto de 262144 podem alongar as sessões em que o modelo pensa muito; a Etapa B mede quanto, e o resumo registra o total real.

## 5. Regras de decisão

| veredito | regra |
|---|---|
| **Quant** | O `q6h` substitui o `q8h` como Qwen4 escolhido se ficar a no máximo 1 questão do `q8h` em cada suíte da Etapa C e empatar nas sondas da Etapa B. Senão, o escolhido é o `q8h`. |
| **Esforço** | O `high` vence se o `q8h` ficar a no máximo 1 questão do `q8x` por suíte e gastar ≥ 20% menos tokens de saída na mediana. |
| **Sparkle** | O `sph` substitui o Qwen4 base se ficar a no máximo 1 questão do `q8h` por suíte e gastar ≥ 20% menos tokens. |
| **LeanQwen** | O `lqh` substitui o Qwen4 escolhido no papel de agente de código se, na matriz, fizer prontas ≥ as do escolhido − 3 (5% de 56), e a mediana de `wall_s` e a de tokens gerados ficarem ≤ 0.85 × as do escolhido. A bateria e as guardas valem igual para ele. Ele não entra na visão, porque não tem o projetor. |
| **Saída recomendada** | Só registro: sessões certas do `q4h` em `fp0` com o teto de 131072, contra 19/20 com 2048 em 12/2026. |
| **Guarda: tool calls** | Qwen4 escolhido ≥ `k2k` − 1 sessão em `fp0`; zero turnos só de thinking. |
| **Guarda: idioma** | taxa de respostas em pt-BR com outra escrita ≤ a do `k2k` + 0.01. |
| **Ganha na categoria** | Nas tarefas da Etapa D: o Qwen4 escolhido vence ou empata em ≥ 50% dos pares cegos, e a mediana do wall fica ≤ a do `k2k`. |
| **Especialista** | O Qwen4 vira especialista numa categoria se passa nas duas guardas, ganha na categoria, e o tempo ganho na tarefa é maior que o custo da troca (Etapa A). |

A decisão de usar o Qwen4 como especialista fica com o usuário.

## 6. Restrições

- **Rig:** Mac Studio M4 Max 128 GB, `ssh vitor@mac-studio`, um modelo por vez.
- **Runtime:** Splash 1.7.8 (`~/.local/opt/qwen38/splash-v1.7.8/`, SHA-256 `6d92a0fdf7b4347e19290519750496b11f365ee4033ed5fdb457a72dc63fa1c2`), a versão mais nova instalada no rig, mesmas flags de base de 12/2026 (`--idle-release off --language-only --no-webui --offline --verify-rows auto`, porta 8585).
- **Fila do rig:** a campanha [`splash178-parallel-2026-12`](../splash178-parallel-2026-12/plan.md) instalou a 1.7.8 e ocupa o rig desde 09/12, com a porta 8585 fora do ar. Esta campanha começa só depois que aquela fila grava `QUEUE: done`.
- **Térmico:** `idle-gate.sh` entre bandas, 120 s entre braços, ordem ABBA.
- **Reaproveitar:**
  - os scripts de 12/2026: `run-arm.sh`, `lang_mix.py`, `reasoning_only.py`, `turn_prefill.py`;
  - `toolcall-probe.sh` (stack-updates-2026-10), `longctx_probe.py` (splash-longctx-2026-10), `run-battery.sh` (flashnext-next-steps-2026-10) e `matrix.py` (harness-delivery-2026-11);
  - o `queue.sh` da splash178-parallel, que ainda não está no git (só no worktree dela no rig);
  - a skill `svgbench-eval`.
- **Saídas:** `results/` rastreado, com os JSONL por questão e por sessão. Os artefatos HTML e SVG das tarefas da Etapa D vão para `results/` (pequenos) ou para `demos/`, se forem publicados. `logs/` fica ignorado.
- **Idioma e commits:** prosa em pt-BR; código e git em inglês, `bench(qwen4-vs-flashnext-2026-12): ...`.

## 7. Decisões do usuário (2026-12-09)

1. **Juiz das tarefas de 3D e animação: os dois.** Claude julga primeiro, com capturas, vídeo curto e rubrica. Depois o usuário julga os mesmos pares às cegas. O resumo mostra os dois vereditos e onde eles divergem.
2. **Braço MLX (`q8m`): trabalho futuro.** Fica fora desta campanha.
3. **Visão: entra.** Ela roda nas tarefas de recibos e de esboço para HTML, em `k2` e no Qwen4 escolhido (+~3 h). Ajuste de 09/12: o Splash 1.7.8 tem `--mmproj` (com `--model-dir`), e o `--language-only` é só uma flag da base. A visão roda no Splash, com o runtime igual ao dos outros braços. O llama.cpp ≥ b12973 fica como reserva, porque o rig só tem o b11609.
4. **LoRA de idioma: entra.** Se a guarda de idioma falhar, o Qwen4 escolhido roda a sonda em pt-BR de novo no llama.cpp com `--lora` (LPFchan v3.2).
5. **LoRA de idioma: Etapa L, no fim da fila (09/12, depois da Etapa B).** A guarda de idioma falhou em todos os Qwen4. A Etapa L roda depois da Etapa E (`scripts/queue-l.txt`, `CAMPAIGN_STAGES=l`). O `run-lora.sh` sobe o Qwen4 escolhido no llama.cpp b11609 com o LoRA em escala 0 e liga ou desliga o LoRA por `POST /lora-adapters`. A sonda em pt-BR roda 3 vezes em cada condição, em ordem ABBA, no mesmo processo. O LoRA (`b34eb577`, 17.7 MiB) entrou no `download.sh`.

**LeanQwen (pedido do usuário, 09/12):** braço `lqh`, no quant `Q8_0`, o maior publicado.
- **O que é:** LoRA de rank 16 na atenção, na atenção linear e no expert compartilhado, fundido nos pesos em fp32 antes do quant. Os experts roteados, o roteador, os embeddings e a cabeça de saída não mudaram. Só texto. Apache-2.0.
- **O que o card diz:** 80 tarefas de bugfix no OpenCode, uma tentativa cada, num só codebase. Resolveu 76.3% contra 73.6% do base, dentro do ruído. 21% menos chamadas, 48% menos thinking e 26% menos tempo. Os números vêm do bf16 com o LoRA em vLLM, e nenhum GGUF foi avaliado no benchmark [terceiro, números do próprio autor].
- **Ressalva de quant:** o `Q8_0` dele é um Q8_0 padrão, e o `q8h` é o `UD-Q8_K_XL`. No Q4 e no Q8 padrão, a KLD do Q8_0 fica perto da do UD (0.0248 contra 0.0217, SolsticeAI). O resumo registra essa diferença.
- **Splash:** GGUFs da comunidade carregam desde a 1.7.7, mas ninguém testou este. Se o arquivo não tiver a cabeça MTP, o Splash usa o draft DFlash2.

**Braço Q6 (pesquisa de receitas, 09/12):** fica o Unsloth `UD-Q6_K_XL`. Ele tem a menor KLD entre os 6 bits, e as notas do Splash 1.7.6 dizem que todos os quants da Unsloth carregam. Nenhuma receita própria ganha dele além do ruído ([nota, §2.1](../../research/qwen4-35b-community-20261209.md#21-receitas-de-6-bits-pesquisa-complementar-0912)).

**Trabalho futuro:**
- O `UD-Q6_K_XL` com a tabela n-gram em Q5_1 (~45.8 GB, via `--ple` no llama.cpp), como teste de tamanho.
- O Splash 1.8.0, que saiu em 12-09 e não está instalado no rig. Ele prefere a tabela n-gram em BF16 nos GGUF divididos.

## 8. Execução

**Objetivo:** responder às 7 perguntas da §1 com medições no rig, no Splash 1.7.8, e dar um veredito por categoria.

**Arquitetura:** uma fila (`queue.sh`) roda no rig, num worktree desta branch, com o servidor do usuário fora do ar, e religa esse servidor em toda saída. Cada linha da fila é um comando da campanha com um id; um marcador com o exit code registra o fim de cada linha. O `run-arm.sh` da campanha traduz o código do braço (`q8h`, `k2k`, ...) para o braço do `run-candidate.sh` e para as flags do Splash. O esforço vai no servidor (`--reasoning-effort`), e assim vale para sondas, bateria e harnesses, que fixam `xhigh` no request.

**Stack:** bash 3.2 e Python 3.9 stdlib no rig; Chrome headless do rig para as capturas; pytest via `uv run --no-project --with pytest`; `ssh vitor@mac-studio`.

**Spec:** §1 a §7 deste arquivo e a [nota de pesquisa](../../research/qwen4-35b-community-20261209.md).

### 8.1 Restrições globais

- **Splash:** `~/.local/opt/qwen38/splash-v1.7.8/bin/splash`, versão `1.7.8`, SHA-256 `6d92a0fdf7b4347e19290519750496b11f365ee4033ed5fdb457a72dc63fa1c2`. Não instalar outra versão durante a campanha. Flags de base: `--idle-release off --language-only --no-webui --offline --verify-rows auto`, porta 8585.
- **Pesos fixos:**

  | pack | repo e arquivos | revisão |
  |---|---|---|
  | `k2` | `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF`, `IQ4_XS/*` | `0142554c963a8653912c0c8283f05f13f63653f3` |
  | `q4` | `unsloth/Qwen4-35B-A3B-GGUF`, `UD-Q4_K_M/*` (já no rig) | `85a51187d937d87d799be9a10fa30732ee31432c` |
  | `q8` | `unsloth/Qwen4-35B-A3B-GGUF`, `UD-Q8_K_XL/*` (62.3 GB) | `3260a77d6f04ad2a5b227b1915b6a1d148140fad` |
  | `q6` | o mesmo repo, `UD-Q6_K_XL/*` (52.2 GB) | `3260a77d6f04ad2a5b227b1915b6a1d148140fad` |
  | `sp` | `Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF`, `Kvark-Sparkle-2.1-35B-A3B-Q8_0-*` (49.9 GB) | `306a27333500b073e61e6a057afaf05f07017118` |
  | `lq` | `headroomlabs/LeanQwen-35B-A3B-GGUF`, `LeanQwen-35B-A3B-Q8_0/*` (60.0 GB) | `ac887ef4e3ca7b025d3c6b527aa85628023d6ad1` |

  Projetores de visão: `mmproj-F16.gguf` do repo da Unsloth (`3260a77`) e `mmproj-Swift-1.5-Qwen3.8-Flash-Next-BF16.gguf` do repo do `k2` (`0142554`). Draft do Qwen4: `RadixArk/Qwen4-35B-A3B-Dflash2` `cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7`, já no rig.
- **Braços:** `k2k` = `k2` em `xhigh`; `q8h`, `q8x` = `q8` em `high` e `xhigh`; `q6h`, `sph`, `lqh`, `q4h` = `q6`, `sp`, `lq`, `q4` em `high`. Todos no Splash 1.7.8.
- **Esforço:** flag de servidor `--reasoning-effort <high|xhigh>`. A linha `Started ·` do log do Splash mostra o esforço de cada request.
- **Parâmetros:** os da §3.1, por perfil (`geral` ou `agente`), em `scripts/profiles.sh`. Servidor: `--reasoning-effort` e `--sampling-default` para `temperature`, `top_p`, `top_k`, `min_p`, `presence_penalty`, `frequency_penalty` e `repetition_penalty`. Sem perfil `fp1`. Teto de resposta: 131072 tokens em sondas, bateria e harnesses (`CLAUDE_CODE_MAX_OUTPUT_TOKENS=131072`); raciocínio sem teto; contexto de 262144 nas sessões de agente, na bateria e nas sondas de tool call.
- **Fila:** começa só depois que `logs/queue.log` da splash178-parallel (worktree `~/LocalProjects/local-llms-863d9e3c204840d0/splash178-parallel-run-ab3d69/`) mostra `QUEUE: done`. A fila desta campanha para com `GUARD` se o disco livre cair abaixo de 150 GB ou o swap crescer mais de 2048 MB.
- **Térmico:** `idle-gate.sh --minutes 10` antes de cada fase; 120 s entre linhas da fila; ordem ABBA nas fases com dois ou mais braços.
- **Saídas:** `results/` rastreado; `logs/` ignorado. Nenhum texto de sessão no git. As chaves do julgamento cego ficam em `logs/` até o fim do julgamento do usuário.
- **Commits:** `bench(qwen4-vs-flashnext-2026-12): ...`, em inglês, com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

### 8.2 Pontos de revisão

1. **Um peso que o Splash não carrega** (o `sp` tem 10 GB a menos que o Q8_0 da Unsloth, sinal de uma tabela n-gram diferente; o `lq` nunca rodou no Splash): a linha falha com rc ≠ 0, a fila segue, e o resumo marca o braço como "não carregou". Teste: `test_queue_continues_after_failed_line`.
2. **O esforço do servidor não chega ao request:** o `run-arm.sh` põe `--reasoning-effort` no comando do Splash, e o smoke confere `effort high` nas linhas `Started ·`. Testes: `test_arm_effort_flag` e `test_usage_reads_effort`.
3. **Variáveis `CLAUDE*` limpas antes do braço** apagam o teto de 131072 dos pares do Claude Code: o `run-arm.sh` limpa o ambiente e depois exporta `CLAUDE_CODE_MAX_OUTPUT_TOKENS=131072`. Teste: `test_arm_exports_claude_max_output`.
4. **Uma sessão da matriz que cruza a meia-noite:** o log do Splash só tem `HH:MM:SS`. O `splash_usage.py` soma um dia quando a hora volta. Teste: `test_usage_window_crosses_midnight`.
5. **A fila para no meio** (STOP, sinal, guard): o servidor do usuário volta, e um novo start continua na primeira linha sem marcador. Testes: `test_stop_file_ends_after_current_line` e `test_user_server_back_on_signal`.
6. **Um harness manda o próprio sampling** e passa por cima do `--sampling-default`: o `sampling_proxy.py` tira os campos e registra os valores tirados. Testes: `test_proxy_strips_sampling` e `test_proxy_logs_stripped_fields`.
7. **Um braço sobe sem o perfil do fabricante:** o `run-arm.sh` falha com 64 se o `profiles.sh` não tiver o perfil. Teste: `test_every_arm_has_provider_profile`.

### 8.3 Mapa de arquivos

| arquivo | ação | papel |
|---|---|---|
| `bench/qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh` | Modify | Splash 1.7.8 (`SPLASH_178`, sufixo `k`, tag `1.7.8`), packs `q8 q6 sp lq` em `splash_pack()`, esforço `high` em `FLASHNEXT_EFFORT` |
| `bench/harness-delivery-2026-11/scripts/rig-server.sh` | Modify | `RIG_SPLASH_TAG=1.7.8`, packs `q8 q6 sp lq`, `RIG_SPLASH_XARGS` passa para `FLASHNEXT_SPLASH_XARGS` |
| `bench/stack-updates-2026-10/scripts/toolcall-probe.sh` | Modify | `TOOLCALL_CTX` (padrão 65536), `TOOLCALL_PROFILES` (padrão `fp0 fp1`) e `TOOLCALL_SAMPLING` (padrão os valores de hoje) |
| `bench/swift15-flashnext-2026-10/scripts/ab-battery.sh` | Modify | `AB_T1_SAMPLING` troca os valores do perfil `t1` (padrão os de hoje) |
| `bench/harness-delivery-2026-11/scripts/harness.py` | Modify | `HARNESS_CONTEXT`, `HARNESS_MAX_OUTPUT` e `HARNESS_EFFORT` (padrões de hoje) |
| `.../scripts/profiles.sh` | Create | perfis do fabricante (§3.1) por pack e perfil (`geral` ou `agente`) |
| `.../scripts/sampling_proxy.py` | Create | proxy que tira o sampling do request e registra os campos tirados e se o thinking anterior volta |
| `bench/qwen4-vs-flashnext-2026-12/scripts/run-arm.sh` | Create | código do braço → braço do RC, tag, `--reasoning-effort`, saídas |
| `.../scripts/serve-vision.sh` | Create | Splash com `--model-dir` e `--mmproj`, sem `--language-only` |
| `.../scripts/download.sh` | Create | downloads com revisão fixa e conferência de tamanho |
| `.../scripts/queue.sh`, `queue-<etapa>.txt` | Create | fila com marcadores, `STOP`, guard e retorno do servidor do usuário |
| `.../scripts/swap_cost.sh` | Create | custo da troca `k2` → Qwen4 → `k2` |
| `.../scripts/splash_usage.py` | Create | chamadas, tokens e esforço por janela de tempo, a partir do log do Splash |
| `.../scripts/script_mix.py` | Create | taxa de respostas com Han, Hangul, Kana ou Cirílico |
| `.../scripts/ptbr_probe.py`, `prompts/ptbr-30.jsonl` | Create | sonda de 30 prompts em pt-BR |
| `.../scripts/ferry_probe.py` | Create | relatório com agulha, isca, correção e campos ausentes, a 131072 e 262144 |
| `.../scripts/repo_qa.py`, `prompts/repo-qa.json` | Create | QA de um repo inteiro no prompt, a 262144 |
| `.../scripts/specialist.py`, `tasks/*.md` | Create | sessões de OpenCode das tarefas de 3D, animação e SVGBench |
| `.../scripts/page_check.py` | Create | Chrome headless: erros de console, 4 quadros (0, 1, 2 e 4 s), checagens da rubrica |
| `.../scripts/blind_pairs.py` | Create | pares cegos A/B com semente fixa; chave em `logs/` |
| `.../scripts/vision_fixtures.py`, `vision_probe.py` | Create | recibos e esboço sintéticos com gabarito; sonda de visão |
| `.../scripts/matrix_usage.py` | Create | junta os registros da matriz com o `splash_usage.py` |
| `.../scripts/rules.py` | Create | as regras de decisão da §5, sobre os JSON de `results/` |
| `.../tests/` | Create | `conftest.py`, `qf_helpers.py`, `test_qf_arms.py`, `test_download.py`, `test_queue.py`, `test_qf_tools.py`, `test_profiles.py`, `test_specialist.py`, `test_rules.py` |

Comando dos testes, no MacBook e no rig:

```bash
uv run --no-project --with pytest python -m pytest --import-mode=importlib bench/qwen4-vs-flashnext-2026-12/tests bench/stack-updates-2026-12/tests bench/stack-updates-2026-10/tests bench/harness-delivery-2026-11/tests bench/qwen3.8-prefix-cache/tests/test_tool_loop.py -q
```

### 8.4 Paradas

Pare e pergunte ao usuário quando:
- `GUARD` parar a fila (disco, swap ou snapshot do `k2`);
- o servidor do usuário não voltar (`USER SERVER DID NOT COME BACK`);
- o Splash não carregar nem o `q8` nem o `q6`;
- a guarda de idioma falhar e o LoRA de idioma exigir um llama.cpp novo (instalação de runtime);
- os pares cegos estiverem prontos para o julgamento do usuário (Task 9).

### Task 0: Branch, worktree e downloads

**Files:** Create `scripts/download.sh`; Test `tests/test_download.py`.

**Interfaces:** Produces `download.sh [--print]`: para cada pack da §8.1, `snapshot_download(repo, revision=rev, allow_patterns=[...])` com o Python do Splash 1.7.8; no fim, confere o tamanho de cada snapshot (±1%) e imprime `DOWNLOAD: done`.

- [ ] **Step 1: Teste.** `test_download_print_pins_revisions`: a saída de `--print` tem uma linha por pack `q8 q6 sp lq`, mais os dois `mmproj`, cada uma com a revisão da §8.1 e o padrão de arquivos.
- [ ] **Step 2: Rodar e ver falhar; implementar; rodar e ver passar.**
- [ ] **Step 3: Commit, push, e worktree no rig:** `git worktree add ~/LocalProjects/macstudio-local-llm-q4vfn bench/qwen4-vs-flashnext-2026-12`.
- [ ] **Step 4: Esperar a fila da splash178-parallel** (`QUEUE: done`). Depois, `nohup caffeinate -i bash scripts/download.sh > logs/download.log 2>&1 &`. Esperado: `DOWNLOAD: done` e ≥ 200 GB livres.

### Task 1: Splash 1.7.8 e packs novos no `run-candidate.sh` e no `rig-server.sh`

**Files:** Modify `run-candidate.sh:54-55, 98-126, 493-548, 664-665` e `rig-server.sh`; Test `tests/test_qf_arms.py`.

**Interfaces:** Produces os braços do RC `k2k q4k q8k q6k spk lqk` (sufixo `k` = `SPLASH_178`, `--runtime-revision v1.7.8-verify-auto…`), `FLASHNEXT_SPLASH_TAG=1.7.8` aceito pelos braços `rc*`, `FLASHNEXT_EFFORT=high` aceito, e `rig-server.sh start <k2|q8|q6|sp|lq>` com `RIG_SPLASH_TAG=1.7.8`.

- [ ] **Step 1: Testes** (padrão `show_arm()` da stack-updates, com `--print`):
  - `test_k_arms_run_on_178`: para cada braço `k`, a saída tem `splash-v1.7.8/bin/splash`, `--model <repo>:<variante>`, `--revision <rev da §8.1>` e `v1.7.8-verify-auto`;
  - `test_qwen4_packs_pin_draft`: `q8k q6k spk lqk` têm `--draft-model RadixArk/Qwen4-35B-A3B-Dflash2 --draft-revision cb9d9b21…`;
  - `test_effort_high_accepted`: `FLASHNEXT_EFFORT=high` não sai com 64;
  - `test_rig_server_178_packs`: `rig-server.sh start q8 --print` com `RIG_SPLASH_TAG=1.7.8` imprime o comando do RC com `FLASHNEXT_SPLASH_PACK=q8`;
  - os testes da stack-updates e da harness-delivery continuam verdes.
- [ ] **Step 2: Ver falhar; implementar; ver passar.**
- [ ] **Step 3: Commit.**

### Task 2: `run-arm.sh` e `serve-vision.sh` da campanha

**Files:** Create `scripts/run-arm.sh`, `scripts/serve-vision.sh`; Test `tests/test_qf_arms.py`.

**Interfaces:**
- `run-arm.sh <braço> <ctx> [args do RC]`, braço em `k2k q8h q8x q6h sph lqh q4h` (o `q4h` usa o braço `q4k` do RC). Para um braço `rc*`, `PACK=<braço>` escolhe o pack. `PROFILE=agente` troca o perfil de sampling (padrão `geral`). Ele limpa `CLAUDE* ANTHROPIC* FLASHNEXT_SPLASH_* FLASHNEXT_EFFORT QWEN38_*`, lê o perfil em `profiles.sh`, exporta `FLASHNEXT_SPLASH_TAG=1.7.8`, `FLASHNEXT_SPLASH_XARGS="--reasoning-effort <e> --sampling-default …"`, `FLASHNEXT_SPLASH_REVX=-e<e>`, `FLASHNEXT_EFFORT=<e>`, `CLAUDE_CODE_MAX_OUTPUT_TOKENS=131072`, `CLAUDE_BIN=~/.local/opt/harness/claude-2.1.337/claude`, e grava em `results/` e `logs/`. Braço desconhecido: exit 64.
- `serve-vision.sh <k2|q8|q6> [--print]`: `splash serve --model-dir <snapshot>/<variante> --mmproj <arquivo> --model <id>` com as flags de base menos `--language-only`, na porta 8585.

- [ ] **Step 1: Testes:** `test_arm_maps_to_rc` (cada código → braço do RC e esforço da §8.1), `test_arm_effort_flag` (`--reasoning-effort high` no comando do `q8h`, `xhigh` no do `q8x`), `test_arm_exports_claude_max_output` (com `CLAUDE_CODE_MAX_OUTPUT_TOKENS=1` no ambiente de entrada, o RC recebe 131072), `test_unknown_arm_exits_64`, `test_vision_drops_language_only`.
- [ ] **Step 2: Ver falhar; implementar; ver passar.**
- [ ] **Step 3: Commit.**

### Task 3: Fila

**Files:** Create `scripts/queue.sh`, `scripts/queue-a.txt` … `queue-e.txt`; Test `tests/test_queue.py`.

**Interfaces:** `queue.sh [--dry-run] <arquivo>`. Linha: `<fase> <id> <comando…>`; `#` inicia comentário. A fila roda `bash -c "<comando>"` dentro da pasta da campanha. Marcador: `logs/done/<fase>-<id>` com o exit code. Última linha: `QUEUE: done` ou `QUEUE: stopped`. Parte do `queue.sh` da splash178-parallel: `STOP`, `guard`, `ports_free`, `stop_user`, `start_user` com 5 tentativas, idle gate por fase e `trap finish EXIT`. O guard confere o snapshot do `k2` (96278696 KiB), disco ≥ 150 GB e swap. As variáveis `LOGS_DIR`, `GATE`, `STOP_USER`, `START_USER`, `GUARD`, `GAP_S` e `PORTS` trocam as partes nos testes.

- [ ] **Step 1: Testes:** `test_dry_run_lists_pending_and_finished`, `test_queue_continues_after_failed_line`, `test_stop_file_ends_after_current_line`, `test_user_server_back_on_signal`, `test_guard_failure_stops_before_line`, `test_queue_files_parse` (todo `queue-*.txt` tem ids únicos e só chama scripts que existem).
- [ ] **Step 2: Ver falhar; implementar; ver passar.**
- [ ] **Step 3: Commit.**

### Task 4: Ferramentas de medição e regras

**Files:** Create `splash_usage.py`, `script_mix.py`, `ptbr_probe.py`, `prompts/ptbr-30.jsonl`, `ferry_probe.py`, `repo_qa.py`, `prompts/repo-qa.json`, `matrix_usage.py`, `rules.py`, `swap_cost.sh`; Test `tests/test_qf_tools.py`, `tests/test_rules.py`.

**Interfaces:**
- `splash_usage.window(log: Path, t0: datetime, t1: datetime) -> dict` com `calls`, `input_tokens`, `cached_tokens`, `output_tokens`, `efforts: dict[str, int]`, lidos das linhas `Started ·` e `Done ·`.
- `script_mix.rate(texts: list[str]) -> dict` com `texts`, `leaks`, `rate`, `by_script`; Han, Hangul, Kana e Cirílico.
- `ptbr_probe.py --base-url --model --out [--n 30]`: um request por prompt, `max_tokens 131072`, sem campos de sampling nem de esforço; JSONL com `id`, `kind` (`livre`, `codigo`, `resumo`), `content`, `reasoning_tokens`, `output_tokens`.
- `ferry_probe.py --base-url --model --context N --out [--seed 0]`: relatório sintético com 1 agulha, 1 isca com o mesmo campo, 1 correção posterior e 2 perguntas sobre campos ausentes; nota `correct`, `decoy_taken`, `absent_ok` por pergunta.
- `repo_qa.py --base-url --model --context 262144 --out`: empacota os arquivos de `prompts/repo-qa.json["files"]` até o contexto e faz as 10 perguntas com resposta exata.
- `matrix_usage.py --records D --boot-log F --sessions-logs D --out F`: para cada registro, a janela é `[mtime(log) − wall_s − 10 s, mtime(log)]`.
- `rules.py --results D --out results/rules.json`: uma função por veredito da §5 (`quant`, `effort`, `sparkle`, `leanqwen`, `probe_cap`, `toolcall_guard`, `language_guard`, `category_win`, `specialist`), cada uma retorna `{"verdict": bool|None, "inputs": {...}}`; `None` quando falta dado.
- `swap_cost.sh --reps 3`: tempo de `stop k2` → `q8h` em `/health`, do primeiro prompt frio de 32K (`cache_probe --scenarios cold`) e da volta do `k2`; grava `results/swap-cost.json`.

- [ ] **Step 1: Testes:**
  - `test_usage_reads_effort` e `test_usage_window_crosses_midnight`, sobre um log de fixture;
  - `test_script_mix_counts_cyrillic` (`"привет"` conta; `"ação"` não conta);
  - `test_ptbr_prompts_30_three_kinds` (10 de cada `kind`);
  - `test_ferry_grades_decoy_and_absent` (resposta com o valor da isca → `decoy_taken`; "não consta" num campo ausente → `absent_ok`);
  - `test_repo_qa_fits_context` (o pacote fica abaixo de 262144 − 8192 tokens pela estimativa de 4 caracteres por token);
  - `test_rules_leanqwen` (prontas 50 contra 52, `wall_s` 0.80× e tokens 0.84× → `True`; tokens 0.90× → `False`), `test_rules_quant` e `test_rules_missing_data_is_none`.
- [ ] **Step 2: Ver falhar; implementar; ver passar.**
- [ ] **Step 3: Commit.**

### Task 4b: Perfis do fabricante, proxy de sampling e teto de saída

**Files:** Create `scripts/profiles.sh`, `scripts/sampling_proxy.py`; Modify `scripts/run-arm.sh`, `scripts/serve-vision.sh`, `rig-server.sh`, `toolcall-probe.sh`, `ab-battery.sh`, `harness.py`, `specialist.py`, `vision_probe.py`, `queue-*.txt`; Test `tests/test_profiles.py`.

**Interfaces:**
- `profiles.sh` (bash 3.2, para `source`): `profile_xargs <pack> <geral|agente> [esforço]` imprime `--reasoning-effort <e>` e um `--sampling-default NOME=VALOR` para cada um dos 7 parâmetros da §3.1; `profile_sampling <pack> <perfil>` imprime as flags de `tool_loop.py` e do `ab-battery.sh` (`--temperature … --top-p … --top-k … --min-p 0 --presence-penalty 0 --repetition-penalty 1.0`). Pack ou perfil desconhecido: exit 64.
- `rig-server.sh start <pack>`: com `RIG_PROFILES_SH` apontando para o `profiles.sh` da campanha, usa o perfil `RIG_PROFILE` (padrão `geral`) e o esforço do pack; com `RIG_SAMPLING_PROXY=<porta>`, sobe o proxy na frente do Splash e imprime o `BASE_URL` do proxy.
- `sampling_proxy.py --listen P --upstream URL --log F`: repassa tudo; nos POST JSON de `/v1/chat/completions`, `/v1/messages` e `/v1/responses`, tira os 7 campos de sampling e grava por request `{"t", "path", "stripped": {...}, "max_tokens", "reasoning_back": bool}`. Python 3.9 stdlib; streaming repassado chunk a chunk.

- [ ] **Step 1: Testes:** `test_every_arm_has_provider_profile`, `test_sparkle_agent_profile_is_06`, `test_leanqwen_is_06_in_both_profiles`, `test_k2_xhigh_qwen4_high`, `test_proxy_strips_sampling`, `test_proxy_logs_stripped_fields`, `test_proxy_streams_unchanged`, `test_toolcall_probe_env_defaults_unchanged` (sem as variáveis novas, o `--print` é igual ao de hoje), `test_harness_env_overrides`.
- [ ] **Step 2: Ver falhar; implementar; ver passar.** Todos os testes antigos continuam verdes.
- [ ] **Step 3: Commit.**

### Task 5: Ferramentas das tarefas de especialista

**Files:** Create `specialist.py`, `tasks/gear-city.md`, `tasks/horse.md`, `tasks/rubik.md`, `tasks/rafflesia.md`, `tasks/gandalf-lion.md`, `page_check.py`, `blind_pairs.py`, `vision_fixtures.py`, `vision_probe.py`; Test `tests/test_specialist.py`.

**Interfaces:**
- Tarefa: Markdown com `## Prompt` (o texto da nota, §4), `## Arquivo` (o nome que a sessão deve criar, `index.html` ou `out.svg`) e `## Rubrica` (checagens com seletor ou texto esperado).
- `specialist.py --pack P --task T --rep N --out D --logs D`: uma sessão de OpenCode com `harness.command("opencode", …)`, `harness.sandboxed` e limite de 1200 s, a 131072; copia o arquivo para `results/specialist/<T>/<P>-r<N>/` e grava `record.json` (`wall_s`, `exit`, `timeout`, `file_ok`). `--svgbench <slug>` usa a pergunta do `questions.json` e grava o SVG em `bench/harness-matrix/logs/opencode/<modelo>/<slug>.svg`, com `<modelo>` = `qwen38-flashnext-k2k-178` ou `qwen4-35b-<braço>-178`.
- `page_check.py <arquivo> --rubric T --out D`: Chrome headless (`SVGBENCH_CHROME`), erros de console, 4 quadros, e cada item da rubrica como `pass`/`fail`.
- `blind_pairs.py --a D --b D --seed 1209 --out results/specialist/pairs --key logs/pairs-key.json`: para cada tarefa e rep, a pasta `pair-NN/` tem `A/` e `B/` com os quadros; a chave diz qual braço é A.
- `vision_fixtures.py --out D`: 6 recibos em HTML renderizados a PNG, com o gabarito em JSON (loja, data, itens, total), e 2 esboços de página com a lista de elementos esperados.
- `vision_probe.py --base-url --model --fixtures D --out F`: um request por imagem; nota por campo do recibo e por elemento do esboço.

- [ ] **Step 1: Testes:** `test_tasks_have_prompt_file_rubric`, `test_specialist_print` (com `--print`, o comando é OpenCode no sandbox com o prompt da tarefa), `test_svgbench_model_dir_name`, `test_blind_pairs_deterministic_and_hidden` (mesma semente → mesma chave; nenhum nome de braço nos caminhos de `pairs/`), `test_vision_fixtures_match_truth` (o total do gabarito é a soma dos itens), `test_vision_grading`.
- [ ] **Step 2: Ver falhar; implementar; ver passar.**
- [ ] **Step 3: Commit.**

### Task 6: Etapa A — smoke e custo da troca

- [ ] **Step 1: Smoke** (`queue-a.txt`): para cada braço `k2k q8h q8x q6h sph lqh q4h`, `run-arm.sh <braço> 32768 --scenarios cold --tag smoke`; para cada pack `q8 q6 sp lq`, uma resposta com tool call (`toolcall-probe.sh <braço> --sessions 1 --max-tokens 131072 --suffix smoke`); `serve-vision.sh k2` e `serve-vision.sh q8` com uma imagem de `vision_fixtures.py`.
  Esperado: HTTP 200; `effort high` ou `effort xhigh` nas linhas `Started ·`; o draft escolhido aparece no boot log.
- [ ] **Step 2: Custo da troca:** `swap_cost.sh --reps 3`.
- [ ] **Step 3: `results/etapa-a.md`:** quais braços carregaram, o draft de cada um, o tipo do tensor n-gram do `sp` e do `lq` (do boot log), a visão no Splash, e o custo da troca. Um braço que não carregou sai das etapas seguintes. Se a visão não subir no Splash, ela passa para o llama.cpp ≥ b12973 (parada da §8.4, por ser uma instalação nova).
- [ ] **Step 4: Commit.**

### Task 7: Etapa B — tool calls, idioma e velocidade

- [ ] **Step 1: `queue-b.txt`:**
  - `toolcall-probe.sh <braço> --sessions 20 --max-tokens 131072 --suffix b` com `TOOLCALL_CTX=262144`, `TOOLCALL_PROFILES=fp0` e `TOOLCALL_SAMPLING` do perfil do braço, para `k2k q4h q8h q8x q6h sph lqh`, em ordem ABBA com o `k2k` nas pontas;
  - `run-arm.sh <braço> 65536 --exec "python3 scripts/ptbr_probe.py …" --tag ptbr` nos mesmos braços;
  - `run-arm.sh <braço> <ctx> --repeat 2 --tag spd` com `ctx` 32768 e 131072, em `k2k q8h q6h`.
- [ ] **Step 2: `results/etapa-b.md`:** sessões certas por braço e perfil, `reasoning_only.py`, `script_mix.py`, `turn_prefill.py`, e os gates de velocidade. Rodar `rules.py` (`probe_cap`, `toolcall_guard`, `language_guard`).
- [ ] **Step 3:** Se a guarda de idioma falhar no `q8h` e no `q6h`, parar (§8.4) para decidir o LoRA de idioma.
- [ ] **Step 4: Commit.**

### Task 8: Etapa C — bateria, e a escolha do Qwen4

- [ ] **Step 1: `queue-c.txt`:** `run-battery.sh <braço> battery --suites "gpqa livecodebench humaneval" --effort <e> --ctx 131072 --label <braço>` com `BATTERY_CAMPAIGN_DIR` = esta pasta, para `k2k q8h q8x q6h sph lqh`, em ordem ABBA.
- [ ] **Step 2: `results/etapa-c.md`:** acertos por suíte, `summarize_ab.py` contra o `k2k`, e a mediana de tokens de saída. Rodar `rules.py` (`quant`, `effort`, `sparkle`).
- [ ] **Step 3: Gravar `results/chosen.json`** com o Qwen4 escolhido (`q8h` ou `q6h`; `sph` se a regra Sparkle passar), pela regra Quant.
- [ ] **Step 4: Commit.**

### Task 9: Etapa D — tarefas de especialista e julgamento cego

- [ ] **Step 1: `queue-d.txt`**, com o pack escolhido (`$CHOSEN`) e o `k2k`:
  - 5 tarefas × 2 braços × 3 reps com `specialist.py`, com `PROFILE=agente`, servidor de 262144, `HARNESS_CONTEXT=262144` e `HARNESS_MAX_OUTPUT=131072`, pelo `sampling_proxy.py`;
  - as 25 perguntas do SVGBench que o `qwen3.8-flash-next` já tem em `bench/harness-matrix/logs/opencode/`, 1 rep por braço;
  - `ferry_probe.py` com servidor de 262144 e de 393216 (prompts de ~130K e ~261K, mais 131072 de resposta) e `repo_qa.py` com servidor de 393216, em `k2k`, no escolhido e no `lqh`. O `k2` passa do contexto nativo de 262144 só no servidor de 393216, com o YaRN estático que o Splash liga sozinho acima da janela nativa (a Qwen indica ajustar o fator ao contexto);
  - `vision_probe.py` com `serve-vision.sh k2` e `serve-vision.sh <escolhido>`.
- [ ] **Step 2: Capturas e notas:** `page_check.py` em cada arquivo; a skill `svgbench-eval` para as notas do SVGBench.
- [ ] **Step 3: Pares cegos:** `blind_pairs.py`. Claude julga cada par com a rubrica e grava `results/specialist/claude-verdicts.json` sem ler a chave.
- [ ] **Step 4: Parada (§8.4):** mandar ao usuário o caminho de `results/specialist/pairs/` e um formulário simples (`pairs/verdicts-user.json` com `A`, `B` ou `empate` por par). Esperar o retorno.
- [ ] **Step 5: `results/etapa-d.md`:** os dois vereditos, onde divergem, wall e tokens, contexto longo e visão. Rodar `rules.py` (`category_win`).
- [ ] **Step 6: Commit.**

### Task 10: Etapa E — matriz e pares do Claude Code

- [ ] **Step 1: `queue-e.txt`:**
  - `matrix.py --packs k2,$CHOSEN_PACK,lq --harnesses claude,opencode,pi,dsh --out results/matrix --logs logs/matrix`, com `RIG_SPLASH_TAG=1.7.8`, `RIG_PROFILES_SH=<este profiles.sh>`, `RIG_PROFILE=agente`, `RIG_SAMPLING_PROXY=8586`, `HARNESS_CONTEXT=262144` e `HARNESS_MAX_OUTPUT=131072`. O esforço sai do perfil de cada pack (`k2` em `xhigh`, os Qwen4 em `high`);
  - `matrix_usage.py` sobre cada pack;
  - `PACK=<pack> PROFILE=agente run-arm.sh rc2 262144 --tag rc2-<pack>-<n>` e `rc2s`, 3 pares por pack, em `k2`, no escolhido e no `lq`, em ordem ABBA.
- [ ] **Step 2: `results/etapa-e.md`:** prontas, `wall_s`, chamadas e tokens por pack e harness; tokens de thinking dos pares. Rodar `rules.py` (`leanqwen`, `specialist`).
- [ ] **Step 3: Commit.**

### Task 10b: Etapa L — LoRA de idioma (decisão 5)

- [ ] **Step 1:** `queue-l.txt`: `download.sh` e `run-lora.sh <escolhido> --reps 3`. Roda depois de `CAMPAIGN: done`.
- [ ] **Step 2: `results/etapa-l.md`:** a taxa de `script_mix.py` com e sem o LoRA, por repetição e somada. A guarda de idioma com o LoRA (≤ `k2k` + 0.01). O efeito do runtime fica de fora porque as duas condições rodam no llama.cpp.
- [ ] **Step 3: Commit.**

### Task 10c: Etapa M — LoRA na Splash 1.8.1 e Terminal-Bench 2.1 (pedido do usuário, 13/12)

- A Etapa L falhou no LoRA: o llama.cpp b11609 não conhece o tokenizer `qwen4`. A Splash 1.8.1 (12/12) aplica um adaptador PEFT com `--lora DIR`, inclusive no `lm_head`, o único módulo do LoRA do LPFchan. O usuário aprovou instalar a 1.8.1.
- `queue-m.txt`: smoke do LoRA (5 prompts) e a sonda em pt-BR no `q6h` na 1.8.1, com e sem o LoRA, 3 vezes cada, em ABBA. Depois, o Terminal-Bench 2.1 no `q6h` e no `lqh` com o Docker no próprio rig (`run-tbench.sh`): smoke de 5 tarefas por braço e, se passar, as 89 tarefas. O Flash-Next não roda de novo (decisão do usuário); a referência é o 57/89 de 10/2026 (`splash-longctx-2026-10`). No fim, a fila fecha o Docker Desktop. Em 14/12, o usuário adiou as 89 tarefas do `lqh`: a linha `tb-lqh` foi marcada como pulada e fica para uma execução futura (ver `results/etapa-m.md`).
- `results/etapa-m.md`: a taxa de vazamento com e sem o LoRA, e a guarda de idioma com o LoRA; aprovadas por braço, pares McNemar contra o 57/89, memória do rig.

### Task 10d: Etapa N — Flash-Next com limite de 2400 s (pedido do usuário, 14/12)

- Na Etapa D, 5 das 7 respostas quebradas do `k2` bateram no limite de 1200 s do OpenCode com o arquivo pela metade (`gear-city` r1–r3, `rafflesia` r2 e r3). As do `q6h` terminaram dentro do limite.
- `queue-n.txt`: o `k2k` roda de novo `gear-city` e `rafflesia`, 3 reps cada, com `--limit-s 2400`. O resto é igual à Etapa D: perfil, Splash 1.7.8, harness e prompts. Sem Docker. Custo máximo: 6 × 40 min = 4 h.
- As respostas vão para `results/specialist/<tarefa>/k2-t2400-r<N>/`. As respostas da Etapa D, os pares cegos e os walls do `rules.py` não mudam.
- Depois: `page_check.py` em cada resposta; registrar timeout, wall, tokens de saída (log do Splash) e se a página roda. Comparar 1200 s e 2400 s em `results/etapa-n.md`.
- Roda depois que a Etapa M termina: `CAMPAIGN_STAGES=n bash scripts/campaign.sh`. A fila devolve o servidor do usuário na porta 8585 no fim.

### Task 10e: Etapa O — 3D com a visão ligada (pedido do usuário, 15/12)

- Nas Etapas D e N, o OpenCode mandou a prévia PNG ao servidor, e o servidor recusou (`--language-only`). O OpenCode encerra a sessão nesse erro, antes da autoconferência. Isso aconteceu em 34 de 46 sessões do `k2` e em 25 de 40 do `q6`.
- `queue-o.txt`: o `k2k` e o `q6h` servidos com o projetor de visão (`ARM_VISION=1` no `run-arm.sh`; `splash-vision.sh` tira o `--language-only` e põe `--model-dir` e `--mmproj` do snapshot fixado, como o `serve-vision.sh` da Etapa D). O resto é igual à Etapa D: perfil `agente`, esforço, sampling e Splash 1.7.8.
- Primeiro, um smoke por braço (`tasks/smoke-image.md`, `vision_smoke.py`): a sessão precisa ler um PNG e seguir. Se um smoke falhar, a linha `smoke-gate` para a fila.
- Depois, as tarefas de 3D (`gear-city`, `horse`, `rubik`), 3 reps por braço, com `--limit-s 2400` nos dois. Assim o `k2` contra a Etapa N isola a visão.
- Respostas em `results/specialist/<tarefa>/<pack>-vis-r<N>/`; o `rules.json` não as lê. Pares cegos novos com a chave em `logs/pairs-key-o.json`. Registro: wall, timeout, erro de imagem, `page_check`, RSS e tok/s. Resultado em `results/etapa-o.md`.
- No fim, a fila devolve o servidor do usuário na porta 8585 como antes (mesma seleção, com `--language-only`).

### Task 10f: Etapa P — Longtail-SWE no Qwen4 Q6 e no Flash-Next, na Splash 1.8.2 (pedido do usuário, 15/12)

**Pergunta.** Em issues reais e recentes, o Qwen4 Q6 (`q6h`, sem LoRA) resolve tantas tarefas quanto o Flash-Next (`k2k`)? Em quanto tempo e com quantos tokens? A validação com o `oracle` (`results/longtail-docker.md`) mostrou que o Docker do Studio roda o Longtail-SWE. O usuário aprovou a rodada ("Sim, peça a rodada") e pediu a Splash mais recente ("use o splash mais recente para rodar").

- **Sorteio** (`longtail_sample.py`, `results/longtail/sample-order.json`): dataset `longtail-swe/longtail-swe` 1.1.0, fixado pelo hash `ae541b836c71…` (`-d longtail-swe/longtail-swe@sha256:…`), split `hard`. Sem Elixir e Julia, que falham por emulação: sobram 152 tarefas. Cotas: Scala 7, F# 6, Dart 6, Haskell 6, R 5, Swift 5, Clojure 5, Lua 5, OCaml 5, Kotlin 5, Erlang 5. Dentro de cada linguagem, a ordem é a de `md5('42' || instance_id)`. As 8 tarefas que passaram na validação são a primeira da sua linguagem nessa ordem e contam como triadas (`results/longtail/triage-prior.json`).
- **Triagem** (`longtail-triage.sh`, `longtail_triage.py`): o `oracle` roda em cada tarefa, uma por vez, com o servidor do usuário no ar. Uma tarefa que falha roda de novo. Duas falhas excluem a tarefa, com o motivo, e a próxima da mesma linguagem entra. Uma linguagem sem tarefas passa as vagas para a linguagem com mais tarefas restantes. A lista final (`results/longtail/tasks-60.json`, `ids-a.txt`, `ids-b.txt`) e as excluídas são commitadas antes de qualquer modelo rodar, e não mudam depois.
- **Resultado da triagem** (15/12, 19:06–22:37, `results/longtail/triage.jsonl`): 60 tarefas, nas cotas pedidas. Nenhuma linguagem acabou, então nenhuma vaga mudou de linguagem. O `oracle` rodou 65 vezes em 58 tarefas; as outras 8 já tinham passado na validação. Seis tarefas falharam duas vezes e saíram da lista. Nas seis, os testes falham com o patch de referência:
  - Erlang: `widgrensit__asobi-254`, `widgrensit__asobi-322`, `widgrensit__asobi-434`;
  - Haskell: `scrive__kitab-20`;
  - Scala: `apache__datafusion-comet-4429`;
  - Swift: `cocoanetics__swiftmcp-148`.

  A tarefa `samply__blaze-3368` (Clojure) falhou na primeira vez e passou na segunda. Ela fica na lista, pela regra, mas o teste dela é instável: um erro de um braço nela pode ser ruído. Nenhuma tentativa teve `Illegal instruction`. As imagens das 60 tarefas ocupam cerca de 97 GB (disco livre de 956 para 859 GB). Os lotes: `ids-a.txt` tem as 10 primeiras na ordem global do md5, e `ids-b.txt` as outras 50.
- **Runtime:** Splash **1.8.2** (14/12) nos dois braços, em `~/.local/opt/qwen38/splash-v1.8.2`, instalada pelo `install-runtime.sh` com o SHA-256 da release (`8c4c9fa8…`, commit `dc47951`). A versão fica fixa até o fim da etapa. As outras etapas usaram a 1.7.8 (e a M, a 1.8.1): os tempos não são comparáveis entre etapas. Se a 1.8.2 falhar num braço, a etapa para; nenhum braço roda em outra versão.
- **Braços:** os mesmos pesos, contexto (262144), esforço (`k2k` `xhigh`, `q6h` `high`), sampling do fabricante (perfil `agente`) e limites de memória da campanha (`run-arm.sh` com `ARM_SPLASH_TAG=1.8.2`). Nenhum recurso novo opcional: sem KV de 4 bits (`nvfp4`), sem LoRA, sem Energy Mode (`--gpu-share` fica no padrão 100). O `q6h` mantém o draft fixado da campanha (`RadixArk/Qwen4-35B-A3B-Dflash2` `cb9d9b2`), e não o draft novo da Inco.
- **Padrões que mudaram da 1.7.8 para a 1.8.2** (pelo `splash serve --help` das duas versões e pelas notas das releases 1.8.0 a 1.8.2):

  | padrão | 1.7.8 | 1.8.2 | valor efetivo nos dois braços |
  |---|---|---|---|
  | `--kv-format` | `int8` | `int8` (`nvfp4` é opcional) | `int8` |
  | `--activations` | `auto` no Qwen4 | `bf16` no Qwen4 | `bf16`: no M4 Max o `auto` também fica em `bf16` (o `auto` só arredonda no M5) |
  | `--ple-file-cache` | não existe | `auto` | desligado: o `auto` só vale para checkpoint MLX, e os dois braços são GGUF |
  | `--gpu-share` | não existe | 100 | 100 |
  | draft do Qwen4 | RadixArk | Inco DFlash2 numa partida online sem pino | RadixArk `cb9d9b2` (a campanha fixa o draft e roda `--offline`) |
  | tabela n-gram de GGUF dividido | Q8_0 | BF16, se houver | registrado no smoke (log do Splash) |

- **Agente:** `terminus-2`, harbor 0.8.0, `-n 1`, uma tentativa por tarefa, `--no-delete` (as imagens ficam), o timeout do agente definido pelo dataset (3600 s, multiplicador 1.0) igual nos dois braços, e o sampling do braço como kwargs do agente, como no Terminal-Bench da Etapa M (`run-longtail.sh`).
- **Ordem** (`queue-p.txt`, com `CAMPAIGN_STAGES=p bash scripts/campaign.sh`): smoke de 3 tarefas por braço (`results/longtail/smoke.ids`), depois o `q6h` nas 60, depois o `k2k` nas 60. Antes das tarefas de cada job, `server_smoke.py` confere que o modelo carrega, que uma tool call funciona, que a resposta é coerente e que o cache de prefixo é reusado no segundo turno, e anota tok/s e memória de pico. Os scripts comparam o código do erro HTTP, e não o texto (a 1.8.2 mudou o texto do 503 `runtime_unavailable`). O smoke do `k2k` é também o teste de memória, com o Docker em 12 GB e o modelo gerando.
- **Guarda** (`longtail_guard.sh`, a cada 5 s): memória livre (páginas livres + especulativas) abaixo de 8 GB em duas amostras seguidas, ou disco livre abaixo de 300 GB, para a fila (`logs/STOP`) e interrompe o harbor. O contexto não diminui para caber.
- **Tempo:** a estimativa do pedido é de 21 h no Q6 e 35 h no Flash-Next, mais cerca de 4 h de testes por braço. Depois das 10 primeiras tarefas de cada braço (`ids-a.txt`), `longtail_report.py --gate` projeta as 60. A fila para se a projeção passar de 2× a estimativa (50 h no Q6, 78 h no Flash-Next). Com a 1.8.2, a projeção substitui a estimativa nos relatos.
- **Servidor:** a fila troca o modelo da porta 8585 pelo procedimento da campanha (`queue.sh`), depois de conferir que ninguém usa o servidor. Em toda saída, a fila devolve o servidor do usuário (Flash-Next na Splash 1.7.8, a configuração de hoje). A troca definitiva para a 1.8.2 é outra decisão do usuário.
- **Docker:** a VM sobe de 4096 para 12288 MiB, sem nenhum container em uso. A última linha da fila devolve o arquivo de configuração original (`logs/longtail/docker-settings-orig-p.json`). As imagens existentes não são apagadas.
- **Validade:**
  - Uma falha de infraestrutura (Docker, rede, servidor, verificador) roda de novo uma vez, no job `<job>-retry`. Conta como falha de modelo, sem nova tentativa: `AgentTimeoutError`, `ContextLengthExceededError` e `OutputLengthExceededError`.
  - Os containers têm internet. `longtail_report.py` marca a tarefa quando um comando do agente acessa o repositório de origem no GitHub ou roda `git fetch`, `pull`, `clone` ou `ls-remote`. O placar sai com e sem as tarefas marcadas, com o mesmo critério nos dois braços.
  - O relatório conta `Illegal instruction` na saída do terminal: a emulação pode quebrar comandos do agente mesmo quando o `oracle` passa.
- **Regra de leitura:** McNemar exato nas 60 tarefas pareadas. Sem diferença significativa (p ≥ 0.05), o texto diz "não detectamos diferença", e não "são iguais". O placar não é comparável com o público: sem Elixir e Julia, dataset 1.1.0, outro agente.
- **Entrega:** `results/longtail-swe.md` (placar por braço, tabela por tarefa e por linguagem, McNemar, só-um-passa, timeouts, wall mediano e total, tokens de saída, passos e limites) e o `summary.md` atualizado. Nada além das 60 tarefas e dos dois braços.

**Estado em 16/12, 01:32: parada pela guarda de memória no smoke do Flash-Next.** A decisão de continuar é do usuário.

- **Smoke do servidor na 1.8.2:** passou nos dois braços (tool call, coerência e reuso do prefixo no turno 2, com 13984 tokens em cache). O decode ficou em 199–285 tok/s no Qwen4 Q6 e em 148–187 tok/s no Flash-Next. Os dois logs de boot mostram KV `int8`, cached states `int8` e activations `bf16`. O log de boot não tem nenhuma linha sobre a tabela n-gram. O Flash-Next carrega o draft `incoai/Qwen3.8-Flash-Next-DFlash2` na 1.8.2, mas o log da 1.7.8 tem a mesma linha, então esse padrão não mudou.
- **Smoke de 3 tarefas do Qwen4 Q6 (22:51–01:12):** 1 de 3 passou (`serverpod__skills-30`, Dart, em 1124 s). As outras duas (`johnynek__bosatsu-1699` e `widgrensit__asobi-259`) bateram o timeout de 3600 s do agente. O contexto chegou a 234K tokens. Nenhuma falha de infraestrutura, nenhum `Illegal instruction`. Na tarefa que passou, o agente rodou `git ls-remote` e `git fetch upstream main` no repositório de origem no GitHub: a tarefa fica marcada. O pico de wired foi 61 GB, e a memória livre da guarda nunca ficou abaixo de 26 GB.
- **Projeção do Q6 pelo smoke:** média de 2812 s por tarefa, então 60 tarefas levam cerca de 47 h. A estimativa do pedido é de 21 h (2,2×). O limite do gate de 10 tarefas é 50 h. Três tarefas são uma amostra pequena, e duas delas bateram o timeout.
- **Smoke do Flash-Next (01:14–01:31):** a guarda parou a rodada às 01:28:44, com memória livre de 7,94 GB em duas amostras. A tarefa era `johnynek__bosatsu-1699`, no passo 132, com 112K tokens de contexto. O wired do Flash-Next cresceu com o contexto: 76,3 GB no começo e 87,0 GB a 112K tokens, cerca de 0,8 GB por minuto. As páginas livres caíram para 0,3 GB. O swap não mudou (808 MB), e o container usava 315 MB. Por essa taxa, o wired passa de 100 GB perto de 256K tokens, e a VM do Docker tem 12 GB. A parada aconteceu antes de qualquer pressão de memória real.
- **Depois da parada:** o harbor não parou com o SIGINT da guarda e parou com um SIGTERM manual às 01:31. A guarda agora manda SIGTERM quando o harbor segue vivo 30 s depois do SIGINT. A fila devolveu a porta 8585 ao Flash-Next na Splash 1.7.8, que respondeu a `/health`, a `/v1/models` e a um pedido de chat. A VM do Docker voltou a 4096 MiB, com o arquivo de configuração idêntico ao original. O arquivo `logs/STOP` fica no lugar para a fila não seguir sozinha.

**Smoke do Flash-Next com o Docker no MacBook (decisão do usuário, 16/12).** O usuário aprovou repetir só o smoke do `k2k`, nas mesmas 3 tarefas (`results/longtail/smoke.ids`). O harbor e os containers rodam no MacBook, e o Studio só serve o modelo. A rodada começa só quando o usuário avisar, à noite, que o MacBook está livre. A rodada de 60 tarefas não está aprovada.

- **Condições:** as mesmas do smoke anterior. Splash 1.8.2, contexto 262144, `terminus-2`, harbor 0.8.0, `-n 1`, o timeout do agente do dataset, e a guarda de memória no Studio (8 GB livres, 300 GB de disco). A VM do Docker do Studio fica em 4096 MiB. O job novo é `lt-k2k-smoke-mb`, então o job parcial `lt-k2k-smoke` não é retomado.
- **Conexão:** o Studio não tem chave SSH para o MacBook, e esta etapa não cria nenhuma. O `authorized_keys` do Studio já aceita a chave `vitor@vitormbpro2026-agent` do MacBook. Por isso, só o MacBook abre conexão: uma conexão SSH mestre com um socket de controle e o túnel `127.0.0.1:18585` → `127.0.0.1:8585` do Studio. O servidor do Studio não muda o controle de acesso.
- **Lado do Studio** (`run-longtail-split.sh`, linha `p2 smoke-k2-mb` de `queue-p2.txt`): a fila troca o modelo da 8585 e serve o `k2k` na 1.8.2. Depois grava o comando do harbor em `logs/longtail/split/<job>/harbor.args`, roda o smoke do servidor, liga a guarda (arquivo de disparo `GUARD-TRIP-<job>`) e grava `ready`. Então espera pelo MacBook, que reporta em `mb-state`. Quando o MacBook escreve `done`, o `longtail_report.py --job` gera o resultado. Em todos os outros finais, o Studio grava `abort`, e a fila devolve a 8585 ao Flash-Next na 1.7.8. Limites: 30 min sem o primeiro heartbeat do MacBook, heartbeat com mais de 5 min, ou 3 × 7200 + 3600 s depois do `ready`.
- **Lado do MacBook** (`longtail_mb.sh`, autocontido): confere o harbor 0.8.0, o Docker e o python3, abre o túnel, espera o `ready` por até 2 h e roda o harbor com `OPENAI_API_BASE` no túnel. A cada 5 s, ele grava o heartbeat e lê `abort` e o disparo da guarda. Com `abort`, com o disparo ou com o Studio sem resposta por 60 s, ele manda SIGINT ao harbor e SIGTERM 30 s depois. Depois copia o que existe para o Studio e grava `stopped`. As falhas de infraestrutura rodam mais uma vez em `<job>-retry`. No fim, ele copia os jobs para `logs/longtail-runs/` do Studio e grava `done rc=N`. Se a conexão mestre cair, ele a abre de novo, e o túnel volta junto.
- **Diferença do smoke anterior:** cada chamada do agente ao modelo passa pelo túnel da tailnet (cerca de 210 ms de ida e volta, medido pelo pai às 07:15). Os tempos deste smoke não se comparam com os do smoke de 15/12.
- **Ensaio** (16/12, sem trocar modelo e sem baixar imagem): 15 testes com ssh, harbor e docker falsos (`tests/test_stage_p2.py`) cobrem o caminho `done` com retry, o disparo da guarda com o SIGTERM de reserva, o `abort`, a perda do Studio e os limites de espera do Studio. Um ensaio no próprio Studio (`longtail_mb.sh --dry-run` com só o ssh falso) passou nos caminhos reais da campanha, no harbor 0.8.0, no Docker e no `/health` da 8585. O lado do MacBook não foi ensaiado daqui.

### Task 11: Etapa F — fechamento

- [x] **Step 1:** `results/summary.md` com as respostas às 7 perguntas, o `rules.json`, a ressalva de quant do `lq` e um veredito por categoria.
- [x] **Step 2 (aprovado pelo usuário em 15/12):** report em `reports/` (`qwen4-specialist-2026-12.html`), com o card no `reports/index.html`, e o card do modelo em `docs/models/qwen4-35b-a3b.md`.
- [x] **Step 3:** conferir que o servidor do usuário responde em `/health` e `/v1/models` e que o snapshot do `k2` tem 96278696 KiB.
- [ ] **Step 4: Commit e PR.**

## 9. Execução autônoma no rig (pedido do usuário, 09/12)

O MacBook pode ser desligado durante a campanha. Por isso a campanha roda inteira no Mac Studio:

- **Onde:** worktree `~/LocalProjects/macstudio-local-llm-q4vfn`, branch `bench/qwen4-vs-flashnext-2026-12`. Uma sessão do Claude Code no rig (conexão SSH `macstudio` do app) supervisiona.
- **Cadeia destacada:** `scripts/campaign.sh` espera o `download.sh` terminar, espera qualquer outro `queue.sh` do rig terminar antes de cada etapa, e roda as filas `queue-a.txt` a `queue-e.txt` em ordem, com `nohup caffeinate -i`, e não depende de nenhuma sessão. Ela grava `logs/campaign.log`, `logs/queue-<x>.log`, um marcador `logs/stage-<x>.done` por etapa, e a última linha `CAMPAIGN: done` ou `CAMPAIGN: stopped <etapa>`. Um novo start continua na primeira etapa sem marcador, e o `queue.sh` continua na primeira linha sem marcador.
- **Passos entre etapas:**
  - depois da C, a cadeia roda `rules.py` (`results/rules-c.json`) e grava `results/chosen.json` pela regra Quant e pela regra Sparkle (`sph` se a Sparkle passar; senão `q6h` se a Quant passar; senão `q8h`);
  - depois da D, a sessão supervisora roda `page_check.py` em cada saída e `blind_pairs.py`. O julgamento de Claude e o do usuário não bloqueiam a Etapa E, porque a E usa o escolhido da C.
- **Ambiente dos harnesses:** `HARNESS_TOOLS_BIN` e o Python do toolenv da harness-delivery no rig (`~/LocalProjects/macstudio-local-llm-swiftunc/bench/harness-delivery-2026-11/logs/toolenv`), como na Etapa 7 de 12/2026.
- **A sessão supervisora:** escreve `results/etapa-<x>.md` quando cada etapa termina, faz o julgamento cego de Claude, commita no rig, e para nas condições da §8.4. Se ela cair, a cadeia continua; outra sessão retoma lendo `logs/campaign.log`, `logs/queue-*.log` e os marcadores.
- **Commits:** no worktree do rig. O push para o `origin` fica com o usuário.
