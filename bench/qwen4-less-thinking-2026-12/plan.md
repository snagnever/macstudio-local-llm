> Current status: see [campaign.yaml](campaign.yaml).

# Qwen4-35B-A3B com menos thinking no Splash 1.8.2 — runbook da campanha (2026-12-16)

**Pergunta:** com os parâmetros que a Qwen recomenda, o ThinkingCap, o Kvark-Sparkle-2.1 e o Swift gastam menos thinking tokens que o Qwen4-35B-A3B base, sem perder qualidade?

**Origem:** pedido do usuário de 16/12. Branch `bench/qwen4-less-thinking-2026-12`, a partir da `bench/qwen4-vs-flashnext-2026-12` (que tem os packs, a fila e a bateria, ainda sem merge) com a `main` por merge.

## O que já se sabe

A [qwen4-vs-flashnext](../qwen4-vs-flashnext-2026-12/results/etapa-c.md) mediu a base e o Kvark em Q8 no Splash 1.7.8, com as mesmas 264 questões. O `summarize.py` desta campanha, sobre aqueles dados, dá:

| braço | GPQA | LiveCodeBench | HumanEval | razão de thinking (IC 95%) | perdeu / ganhou |
|---|---:|---:|---:|---:|---:|
| base `q8h` | 41/50 | 41/50 | 156/164 | 1 | — |
| Kvark `sph` | 42/50 | 38/50 | 155/164 | 0.63 (0.39–0.92) | 17 / 14 |

Aquela campanha reprovou o Kvark, porque exigia no máximo 1 questão a menos por suíte. O resumo dela diz que essa margem é menor que o ruído: 31 questões mudaram de resultado entre os dois braços, quase na mesma proporção. O ThinkingCap e o Swift do Qwen4 nunca rodaram no rig.

## Braços

Todos no Splash 1.8.2, com o draft `RadixArk/Qwen4-35B-A3B-Dflash2` `cb9d9b2`, porta 8585 e um modelo por vez.

| braço | peso | revisão | tabela n-gram | no rig |
|---|---|---|---|---|
| `q8h` (base) | `unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL` (62.3 GB) | `3260a77` | Q8_0 | sim |
| `tch` | `bottlecapai/ThinkingCap-Qwen4-35B-A3B-GGUF:Q8_0` (60.0 GB) | `1bb8faf` | a conferir no boot | baixar |
| `swh` | `ukisai/Swift-Qwen4-35B-A3B-GGUF:Q8_K_XL` (62.3 GB) | `660ec6c` | a conferir no boot | baixar |
| `sph` | `Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF:Q8_0` (49.9 GB) | `306a273` | IQ4_NL | sim |
| `swx` (opcional) | o peso do `swh`, em `xhigh` | `660ec6c` | — | — |

O Q8 reduz o efeito da quantização na comparação. A tabela n-gram do Kvark é menor que a da base; essa diferença não fica isolada.

**Parâmetros (Qwen, modo thinking):** `reasoning_effort high` (o padrão da Qwen), `temperature 1.0`, `top_p 0.95`, `top_k 20`, `min_p 0`, penalidades neutras, teto de 131072 tokens de resposta e contexto de 262144. Os mesmos valores valem para os quatro braços.

**Swift em `high`:** a UkisAI recomenda só `xhigh`. O `swh` mede o Swift no padrão da Qwen, como pedido. A etapa x mede o `swx` contra a base em `high`. Ela não roda sem decisão do usuário.

## Etapas

| etapa | conteúdo | medida | tempo |
|---|---|---|---:|
| download | ThinkingCap e Swift, 122 GB | tamanho de cada pack (±1%) | conforme a rede |
| a | smoke a 32K; conferência do esforço; 20 sessões de tool call por braço | boot, agulha, sessões certas, turnos só de thinking | ~1 h |
| b | GPQA-Diamond (50), LiveCodeBench (50) e HumanEval (164), 1 resposta por questão | tokens de thinking e de saída, acertos, tempo | 8 a 11 h |
| x (opcional) | tool calls e bateria do `swx` | iguais às de a e b | ~3 h |

O tempo da etapa b vem da bateria de 12/2026: 2.8 h no `q8h` e 1.9 h no `sph`.

## Regras de decisão (fixadas antes do run)

Cada braço contra o `q8h`, questão a questão:

| regra | passa se |
|---|---|
| **Tokens** | total de thinking ≤ 0.80 × o da base, e o limite superior do IC 95% (bootstrap pareado) < 1.00 |
| **Qualidade** | no máximo 5 acertos a menos no total de 264, e no máximo 3 a menos em cada suíte |
| **Tool calls** | sessões certas ≥ base − 1, e zero turnos só de thinking |
| **Menos thinking com a mesma qualidade** | passa nas três |

Estas margens foram escritas com os dados de 12/2026 do Kvark à vista, e ele passaria nelas. O run novo decide.

**Limite do teste:** a regra de qualidade só detecta uma perda grande. Poucas questões longas concentram o thinking, por isso a tabela traz também a razão sem as questões truncadas. Um braço que passa é candidato a um teste de agente, não a driver.

**Fora do escopo:** velocidade a 128K e 256K, harnesses, visão, o vazamento de idioma em pt-BR (a base e o Kvark já falharam nessa guarda), LoRA e outros quants.

## Execução

No rig, num worktree próprio deste branch:

```bash
cd bench/qwen4-less-thinking-2026-12 && mkdir -p logs && nohup caffeinate -i bash scripts/start.sh > logs/start.log 2>&1 < /dev/null &
```

- O `start.sh` baixa os pesos, espera outra fila do rig terminar e roda a `queue.txt`.
- A fila para o servidor do usuário na porta 8585 e o religa no fim, numa falha ou num sinal.
- `touch logs/STOP` para a fila depois da linha atual. Apagar o arquivo e rodar de novo continua na primeira linha sem marcador.
- Um braço que não sobe perde as linhas seguintes dele; os outros seguem. Um esforço errado no log para a fila.
- A fila para sozinha com menos de 150 GB livres ou com mais de 2 GB de swap novo.
- Etapa x: `bash scripts/start.sh scripts/queue-x.txt`, com o mesmo `nohup`.

**Antes de iniciar:** conferir se a etapa P da qwen4-vs-flashnext não está em uso no rig. O `start.sh` só espera por `queue.sh` e `campaign.sh`; um run do harbor pelo MacBook não aparece ali.

**Ao fechar:** `results/summary.md`, `campaign.yaml` em `done` com `verdict` e `metrics`, o card `docs/models/qwen4-35b-a3b.md`, e os comandos do tracker (`runtime.py --write`, `build.py`).

Testes, sem o rig:

```bash
uv run --no-project --with pytest python -m pytest --import-mode=importlib bench/qwen4-less-thinking-2026-12/tests -q
```

## Arquivos

| arquivo | papel |
|---|---|
| `scripts/start.sh`, `download.sh`, `queue.txt`, `queue-x.txt` | entrada, downloads com revisão fixa e filas |
| `scripts/run-arm.sh`, `battery.sh`, `toolcall.sh` | braço → Splash 1.8.2 com os parâmetros da Qwen; bateria; tool calls |
| `scripts/summarize.py` | tabelas e regras, em `results/tables.md` e `results/rules.json` |
| `../qwen38-flashnext-daily-driver-2026-09/scripts/run-candidate.sh` | packs `tc` e `sw`, braços `tck` e `swk` |
| `../qwen4-vs-flashnext-2026-12/scripts/queue.sh` | `QUEUE_CAMPAIGN_DIR`, para rodar a fila desta campanha |
