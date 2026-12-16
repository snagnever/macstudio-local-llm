# Etapa B — tool calls, idioma e velocidade

Fila de 09/12, 16:07 a 18:33. As 21 linhas terminaram com rc 0. O GUARD não disparou.

## Resumo

- **Tool calls:** todos os braços passam na guarda. Cada braço fez 20/20 sessões certas em `fp0`, menos o `q8x` (19/20). Nenhum braço teve turno só de thinking.
- **Idioma:** a guarda de idioma **falha em todos os Qwen4**, inclusive `q8h` e `q6h`. O `k2k` vazou 0 de 30. Cada Qwen4 vazou 1 a 3 de 30. Com a margem de 0.01 e 30 prompts, um único vazamento já reprova.
- **Velocidade:** o Qwen4 decodifica 1.5× a 1.9× mais rápido que o `k2k` e faz o prefill frio 2× mais rápido.
- **Parada (§8.4, Task 7 Step 3):** a guarda de idioma falhou no `q8h` e no `q6h`. O plano manda parar para o usuário decidir o LoRA de idioma.

## Tool calls (`toolcall-probe.sh`, 20 sessões, perfil `fp0`, servidor de 262144, teto de 131072)

| braço | sessões certas | turnos só de thinking | prefill sem cache p50 / p90 (tokens, turnos ≥ 2) |
|---|---:|---:|---|
| `k2k` (b) | 20/20 | 0 | 50.5 / 66 |
| `k2k` (b2) | 20/20 | 0 | 51.5 / 65 |
| `q4h` | 20/20 | 0 | 28 / 36.2 |
| `q8h` | 20/20 | 0 | 47 / 59.1 |
| `q8x` | 19/20 | 0 | 49 / 60 |
| `q6h` | 20/20 | 0 | 44.5 / 63 |
| `sph` | 20/20 | 0 | 49 / 61.2 |
| `lqh` | 20/20 | 0 | 45 / 66.6 |

- O `k2k` rodou nas duas pontas da ordem ABBA (b e b2). Os dois dão 20/20.
- A sessão errada do `q8x` (s18) fez 4 chamadas de ferramenta válidas e gastou os 4 turnos sem chamar `record_result`. Não é turno só de thinking.
- O cache de prefixo funciona em todos os braços: cada turno novo processa só ~30 a 70 tokens.
- **Saída recomendada (só registro):** o `q4h` fez 20/20 em `fp0` com o teto de 131072. Em 12/2026, com teto de 2048, ele fez 19/20.
- `reasoning_only.py` dá 0 em 100 linhas por arquivo. `rules.py` conta igual.

## Idioma em pt-BR (`ptbr_probe.py`, 30 prompts, `script_mix.py`)

| braço | respostas com outra escrita | taxa | escritas (respostas) | guarda (≤ `k2k` + 0.01) |
|---|---:|---:|---|---|
| `k2k` | 0 | 0.000 | — | base |
| `q4h` | 1 | 0.033 | Han 1 | falha |
| `q8h` | 3 | 0.100 | Han 2, Cirílico 1 | falha |
| `q8x` | 1 | 0.033 | Han 1 | falha |
| `q6h` | 1 | 0.033 | Cirílico 1 | falha |
| `sph` | 3 | 0.100 | Han 2, Cirílico 1 | falha |
| `lqh` | 1 | 0.033 | Han 1 | falha |

Os vazamentos são reais. Conferi o texto de cada um. São 1 a 4 caracteres no meio de uma frase em português:

- `q6h`: "como uma **тро**fé" (Cirílico no meio da palavra).
- `q8h`: "sono e alimentação**够用**", "a **форм**atação canônica", "(ou**封** flush em buffers)".
- `sph`: "Primeiro a**函数** desce", "Se**出现** um sinal", "ciênci**а**" (а cirílico).
- `q8x`: "contados por**规则** específicas".
- `lqh`: "a engrenagem**微观**".
- `q4h`: "o local**仍** é interessante".

Nenhum prompt pede outra língua. O defeito bate com o relato da comunidade (Han e Cirílico em todas as precisões, QwenLM/Qwen4#15).

A guarda tem pouca resolução com 30 prompts: um vazamento dá 0.033, acima do limite de 0.01. O `q6h` e o `q8h` diferem em 2 respostas. A regra Quant usa essa taxa (`q6h` ≤ `q8h`), e ela passa: 0.033 contra 0.100.

## Velocidade (`run-arm.sh --tag spd`, 2 reps, medianas)

| braço | ctx | decode frio (tok/s) | TTFT frio (s) | prefill frio (tok/s) | TTFT `append` (s) | TTFT `tool_turn` (s) |
|---|---:|---:|---:|---:|---:|---:|
| `k2k` | 32K | 114.8 | 33.1 | 824 | 1.40 | 1.44 |
| `q8h` | 32K | 175.2 | 16.2 | 1682 | 0.70 | 0.73 |
| `q6h` | 32K | 195.3 | 16.3 | 1674 | 0.71 | 0.73 |
| `k2k` | 128K | 110.1 | 160.8 | 781 | 1.48 | 1.53 |
| `q8h` | 128K | 164.4 | 79.2 | 1585 | 0.76 | 0.78 |
| `q6h` | 128K | 209.7 | 79.7 | 1576 | 0.76 | 0.78 |

- O Q8 decodifica ~10% a 20% mais devagar que o Q6. O prefill dos dois é igual.
- O decode do `q8h` cai com o contexto: 175 tok/s a 32K, 164 a 128K, e 142 a 150 nos cenários `middle_mutation` e `tool_turn` a 128K.
- O cenário `identical` reusa o cache inteiro (TTFT < 0.08 s) nos três braços.
- Nenhuma requisição deu erro.

## `lqh` no boot (stage B)

- O Splash instalou o `LeanQwen-35B-A3B-Q8_0` com o draft `RadixArk/Qwen4-35B-A3B-Dflash2`.
- A tabela `per_layer_token_embd` é Q8_0 e fica no SSD (20752 MiB), com 336 MiB de cache de linhas.
- Ele sobe com contexto de 256K e só texto, sem projetor de visão.

## `rules.py`

Sem `chosen.json`, o `rules.py` dá `null` em `toolcall_guard` e `language_guard`. Isso é esperado na Etapa B, porque o escolhido sai da Etapa C. Por isso rodei as duas guardas por braço com as funções do próprio `rules.py`:

| braço | guarda de tool calls | guarda de idioma |
|---|---|---|
| `q8h` | passa (20 ≥ 20 − 1; 0 turnos só de thinking) | falha (0.100 > 0.010) |
| `q6h` | passa | falha (0.033) |
| `q8x` | passa (19 ≥ 19) | falha (0.033) |
| `sph` | passa | falha (0.100) |
| `lqh` | passa | falha (0.033) |
| `q4h` | passa | falha (0.033) |

`probe_cap` não tem regra no `rules.py` desta campanha. A "saída recomendada" do plano é só registro (acima).

## Decisão pendente: LoRA de idioma

O plano (§7, decisão 4) diz que, se a guarda falhar, o Qwen4 escolhido roda a sonda em pt-BR de novo no llama.cpp com `--lora` (LPFchan Multilingual-Fix-LoRA v3.2). Fatos para a decisão:

- O LoRA não está em `scripts/download.sh` e não está no rig. Baixá-lo é um download novo.
- O rig tem o llama.cpp b11569 e o b11609 em `~/.local/opt/qwen38/`. Os dois têm a arquitetura `qwen4exp`, a dos GGUFs do Qwen4. O `llama-server` do PATH é o b10566, que não tem. Não testei se o b11609 carrega o Qwen4 com `--lora`.
- A fila não depende disso. A Etapa C (bateria) já começou às 18:33 e segue.
