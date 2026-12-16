# Etapa A — smoke, visão, custo da troca e auditoria de parâmetros (09/12/2026)

Rig: Mac Studio M4 Max, 128 GB. Splash 1.7.8. Horas do relógio do rig.
Fila: `scripts/queue-a.txt`, de 14:58 a 16:07, aberta pela cadeia `scripts/campaign.sh`.
O download terminou antes, com `DOWNLOAD: done` e os 6 tamanhos conferidos (±1%).

## Resultado curto

- Seis braços carregaram: `k2k`, `q4h`, `q8h`, `q8x`, `q6h` e `sph`. O `lqh` não carregou nesta fila, por um erro no nome da variante (abaixo). A correção já vale na Etapa B.
- O esforço do servidor vale em todo request. Quando o request pede outro esforço, o Splash troca e registra `effort xhigh → high`.
- A visão sobe no Splash, no `k2` e no `q8`. A nota dos recibos desta fila não vale, por um erro na imagem (abaixo).
- Custo da troca, mediana de 3 reps: **43.6 s** (10.0 s até o `q8h` responder, 16.2 s do primeiro prompt frio de 32K, 17.4 s até o `k2` responder de novo).
- Auditoria: os quatro harnesses não mandam sampling, devolvem o thinking e chegam ao servidor. O `pi` e o `dsh` falharam aqui por um erro de caminho e rodaram de novo no início da Etapa C.

## Linhas da fila

| linha | rc | nota |
|---|---|---|
| `smoke-k2k`, `smoke-q4h`, `smoke-q8h`, `smoke-q8x`, `smoke-q6h`, `smoke-sph` | 0 | 3 de 3 agulhas a 32K em todos |
| `smoke-lqh`, `tool-lqh` | 69 | o servidor morreu no boot: `no single GGUF matches :Q8_0` |
| `tool-q8h`, `tool-q6h`, `tool-sph` | 0 | 1 sessão, 4 de 4 turnos certos em cada |
| `vision-fixtures`, `vision-k2`, `vision-q8` | 0 | a visão sobe; recibos inválidos (imagem cortada) |
| `swap-cost` | 0 | `results/swap-cost.json` |
| `audit-proxy` | 0 | `pi` e `dsh` saíram com exit 1 em 0.2 s; a linha não propaga esse exit |

### O `lqh` não carregou

O repo do LeanQwen guarda o GGUF dividido na pasta `LeanQwen-35B-A3B-Q8_0/`. O Splash 1.7.8 só aceita esse alvo pelo nome da pasta. O `:Q8_0` não casa com nada. A correção está no `run-candidate.sh` (pack `lq`, variante `LeanQwen-35B-A3B-Q8_0`, commit `60268cb7`). Conferi a escolha com o `select_gguf` do próprio Splash, offline.

Decisão: o `smoke-lqh` roda de novo no início da Etapa C (linha `a smoke-lqh-r`). O `tool-lqh` não roda de novo, porque a linha `tool-lqh-b` da Etapa B sobe o mesmo servidor e roda 20 sessões. O draft e o tipo da tabela n-gram do `lq` vêm do GGUF (abaixo) e do boot da Etapa B.

## Braços: draft, tabela n-gram e smoke

| braço | peso | draft (boot log) | tabela `per_layer_token_embd` | no SSD | decode a 32K (tok/s) | TTFT frio 32K |
|---|---|---|---|---|---|---|
| `k2k` | Swift-1.5 IQ4_XS | `incoai/Qwen3.8-Flash-Next-DFlash2` | — | 27465 MiB | 106 | 33.1 s |
| `q4h` | UD-Q4_K_M | `RadixArk/Qwen4-35B-A3B-Dflash2` | IQ4_NL | 10986 MiB | 200 | 16.3 s |
| `q8h` | UD-Q8_K_XL | o mesmo | Q8_0 | 20752 MiB | 174 | 16.2 s |
| `q8x` | UD-Q8_K_XL | o mesmo | Q8_0 | 20752 MiB | 177 | 16.2 s |
| `q6h` | UD-Q6_K_XL | o mesmo | Q8_0 | 20752 MiB | 201 | 16.3 s |
| `sph` | Kvark-Sparkle-2.1 Q8_0 | o mesmo | **IQ4_NL** | 10986 MiB | 182 | 16.1 s |
| `lqh` | LeanQwen Q8_0 | o mesmo (fixado no `run-candidate.sh`) | **Q8_0** | — | — | — |

- O tipo da tabela vem do cabeçalho dos GGUF. O `sp` tem a tabela em IQ4_NL, igual ao `UD-Q4_K_M`. Isso explica os 10 GB a menos que o Q8_0 da Unsloth. O `lq` tem a tabela em Q8_0 e nenhum tensor BF16.
- Os quatro GGUF novos têm a cabeça MTP (6 tensores `nextn`). O Splash usa o draft DFlash2 fixado no `run-candidate.sh`.
- O decode de 32K é de um prompt só. A Etapa B mede a velocidade com 2 reps.
- O `q8h` e o `q8x` gravam o mesmo arquivo (`q8k-32768-t1.0-smoke.jsonl`), porque o braço do RC é o mesmo. O valor do `q8h` veio do `.bak` que o RC deixou.

## Esforço

| linha | linhas `Started ·` |
|---|---|
| smoke `k2k` | `effort xhigh` |
| smoke `q4h`, `q8h`, `q6h`, `sph` | `effort high` |
| smoke `q8x` | `effort xhigh` |
| tool `q8h`, `q6h`, `sph` | `effort xhigh → high` (o `tool_loop.py` pede `xhigh`; o servidor aplica `high`) |
| visão `k2` / `q8` | `effort absent → xhigh` / `effort absent → high` |

O `--reasoning-effort` do servidor vence o esforço do request, como diz o help do Splash. Por isso a bateria e os harnesses que fixam `xhigh` no request rodam com o esforço do braço.

## Visão no Splash

O `serve-vision.sh` sobe o Splash com `--model-dir` e `--mmproj`, sem `--language-only`. Os dois braços ficam prontos a 128K, sem a marca `text only`. A visão não precisa do llama.cpp.

| braço | recibos com total certo | item recall | esboços (rótulos) |
|---|---|---|---|
| `k2` | 0 de 6 | 0.114 | 1.0 |
| `q8` | 0 de 6 | 0.114 | 1.0 |

**A nota dos recibos não vale.** O Chrome headless (`--headless=new`) monta a página com pelo menos 500 px de largura, mas a captura tinha 420 px. O recibo fica centrado em 500 px, e a borda direita sai da imagem. Cada preço perdeu o último dígito (2.62 aparece como "2.6"). Os dois modelos tiveram a mesma nota recibo a recibo, sinal do erro na imagem. O `vision_fixtures.py` agora captura com 520 px (commit `dcfdb7d0`), e as imagens em `results/vision-fixtures/` são as novas. A Etapa D gera as imagens de novo antes da sonda.

## Custo da troca (`results/swap-cost.json`)

| rep | `k2` → `q8h` pronto | 1º prompt frio de 32K | `q8h` → `k2` pronto | total |
|---|---|---|---|---|
| 1 | 9.9 s | 16.2 s | 17.4 s | 43.5 s |
| 2 | 10.0 s | 16.2 s | 17.4 s | 43.6 s |
| 3 | 15.0 s | 16.2 s | 17.4 s | 48.6 s |
| mediana | 10.0 s | 16.2 s | 17.4 s | 43.6 s |

O tempo de parada do servidor anterior fica fora dos números. A espera por memória livre conta no boot. Para comparar: o primeiro prompt frio de 32K no `k2k` leva 33.1 s.

## Auditoria de parâmetros (`results/audit/`)

Uma sessão da tarefa `a` por harness, no `k2` (perfil `agente`), pelo `sampling_proxy.py`.

| harness | requests no proxy | sampling tirado | teto de saída | thinking de volta | esforço que o harness manda |
|---|---|---|---|---|---|
| Claude Code 2.1.337 | 6 (`/v1/messages`) | nenhum campo | **128000** | 5 de 6 | `xhigh` |
| OpenCode 2.4.5 | 32 (`/v1/chat/completions`) | nenhum campo | 131072 (31 de 32) | 29 de 32 | nenhum |
| Pi 1.8.0 (re-run, 09/12 18:44) | 10 (`/v1/chat/completions`) | nenhum campo | 131072 (10 de 10) | 9 de 10 | não registrado |
| dsh 0.2.2-rc.5 (re-run, 09/12 18:45) | 14 (`/v1/chat/completions`) | nenhum campo | **128000** (13 de 14); 4096 (1) | 12 de 14 | não registrado |

- **Claude Code e o teto de 131072:** o `harness.py` passa `CLAUDE_CODE_MAX_OUTPUT_TOKENS=131072`, mas o Claude Code manda `max_tokens 128000`. Ele limita o teto ao próprio máximo. A diferença é de 3072 tokens. Os pares `rc2` da Etapa E têm o mesmo limite.
- **Thinking de volta:** o primeiro request de cada sessão não tem turno anterior, então o `false` ali é esperado. O OpenCode tem um request sem `max_tokens` e dois outros sem thinking anterior; não li o corpo deles.
- **Sampling:** nenhum dos dois manda sampling. Então o `--sampling-default` do servidor vale mesmo sem o proxy.
- **Pi e dsh:** o `run_session.py` junta um `--logs` relativo à pasta de trabalho do sandbox. O HOME de cada harness virou um caminho que não existe. O Pi respondeu `Unknown provider "rig"`, e o dsh não achou o `rig.patch.yml`. A linha da auditoria e a linha da matriz da Etapa E agora passam caminhos absolutos (commit `dcfdb7d0`). A auditoria do Pi e do dsh rodou de novo no início da Etapa C (linha `a audit-proxy-pidsh`, rc 0). Os dois terminaram a tarefa `a`. Nenhum manda sampling. O Pi pede 131072 de saída. O dsh pede 128000, como o Claude Code, e um request curto de 4096. O proxy não registra o esforço, mas o servidor aplica o esforço do braço em todo request.
- **Contexto do servidor:** o `rig-server.sh` subia o servidor a 131072 fixo, e a auditoria rodou a 128K. Para a auditoria isso não muda nada. Para a matriz da Etapa E, que pede 262144, a variável nova `RIG_CTX` resolve (commit `48e028eb`).

## Servidor do usuário

A fila religou o servidor do usuário às 16:07:40 (`logs/user-server-1.log`), com o lançador `tools/scripts/serve-flashnext-splash.sh`, que agora usa a 1.7.8 por padrão. O log mostra `Ready · ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS · context 256K`. A Etapa B parou o servidor de novo às 16:07:40, então não conferi o processo do engine na porta 8585. A conferência fica para o fim da campanha (Task 11, Step 3).

## Fora do escopo

- O teste `test_prepare_writes_only_inside_home` da harness-delivery falha no rig. Ele espera o `settings.yaml` do dsh < 0.2, e o rig tem o dsh 0.2.2, que usa o `rig.patch.yml`. O código está certo; o teste está velho.
