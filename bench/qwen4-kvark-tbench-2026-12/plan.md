# Terminal-Bench 2.1 do Qwen4 em Q8: base, Kvark e Kvark uncensored — plano (2026-12-18)

**Status:** aprovado pelo usuário em 18/12 ("Criar e rodar"). Fila iniciada no rig em 18/12.

## Pergunta

Em trabalho de agente, como ficam três versões do Qwen4-35B-A3B em Q8 no Splash 1.8.2?

1. A base.
2. A versão só com a redução de thinking (Kvark-Sparkle-2.1).
3. A versão uncensored com a redução de thinking (Heretic v3 com o LoRA do Kvark).

A [qwen4-kvark-uncensored-2026-12](../qwen4-kvark-uncensored-2026-12/results/summary.md) mediu as três em 264 questões de uma resposta: 241, 237 e 227 acertos. Ela não cobriu agente.

## Braços

| braço | pesos | LoRA em execução | revisão |
|---|---|---|---|
| `q8h` | `unsloth/Qwen4-35B-A3B-GGUF:UD-Q8_K_XL` (62,3 GB) | não | `3260a77` |
| `sph` | `Egzakta/Kvark-Sparkle-2.1-35B-A3B-GGUF:Q8_0` (49,9 GB) | não, já fundido | `306a273` |
| `hvh` | `OS-Software/Qwen4-35B-A3B-Uncensored-Heretic-v3-GGUF:UD-Q8_K_XL` (62,3 GB) | `Egzakta/Kvark-Sparkle-2.1-35B-A3B-LoRA` `f2e9a2d` | `a31d288` |

- **Runtime:** Splash 1.8.2, contexto 262144, effort `high`, draft `RadixArk/Qwen4-35B-A3B-Dflash2` `cb9d9b2`.
- **Sampling, igual nos três braços:** temperatura 1,0, top_p 0,95, top_k 20, min_p 0, sem penalidades.
- **Braços servidos por** `../qwen4-kvark-uncensored-2026-12/scripts/run-arm.sh`, com `ARM_OUT_DIR` nesta pasta.

## Protocolo

O mesmo da Etapa M da [qwen4-vs-flashnext-2026-12](../qwen4-vs-flashnext-2026-12/results/etapa-m.md), em que o Qwen4 Q6 passou 58 de 89:

- harbor com Docker no próprio Studio, agente `terminus-2`, `-n 1`, timeout do agente 1,0×, build 3,0×, interleaved thinking.
- 89 tarefas, uma tentativa por tarefa.
- Antes de cada braço, um smoke de 5 tarefas. O braço só roda as 89 se o smoke tiver 5 tarefas, ao menos 1 aprovada e nenhum erro além de timeout do agente (`scripts/smoke_ok.py`).
- **Ordem:** `hvh`, `sph`, `q8h`. O par `hvh` e `sph` responde à pergunta do usuário; a base é a referência.
- A fila não fecha o Docker: o rig roda ali contêineres do usuário.

## Leitura do resultado

Fixada antes da execução. O teste é descritivo e não muda nenhuma recomendação sozinho.

- **Comparação:** McNemar exato por tarefa, em cada par de braços completos (`scripts/compare.py`).
- **Diferença:** só afirmo uma diferença entre dois braços com p < 0,05.
- **Poder:** com 89 tarefas e uma tentativa, o desvio padrão de um braço é de cerca de 4,5 tarefas. O teste só detecta uma diferença de 9 tarefas ou mais.
- **Também relatado:** timeouts do agente, outros erros, tempo total, mediana por tarefa e tokens de saída.

## Custo

Cerca de 28 h por braço, pelo tempo do Qwen4 Q6 em dezembro (27,8 h). Os três braços levam cerca de 3,5 dias. A porta 8585 fica fora do ar durante a fila, e a fila restaura o servidor do usuário no fim.

## Limites conhecidos

- **O `sph` não isola a edição uncensored.** Ele é o arquivo com o LoRA fundido e a tabela de n-gram em IQ4_NL. O `hvh` aplica o LoRA em execução sobre pesos com a tabela em Q8_0. O braço `qkh` (base com o LoRA em execução) isola a edição, e a bateria dele roda à parte na qwen4-kvark-uncensored-2026-12.
- **Temperatura.** A Egzakta recomenda 0,6 para agentes de código. Os três braços usam 1,0, para que só o modelo mude.
- **Formato.** O `terminus-2` pede JSON no texto, não tool calls nativas.
- **Referência de dezembro.** O 58/89 do Qwen4 Q6 veio de outro quant e do Splash 1.7.8. Ele não entra nos pares.

## Tarefas

1. Scripts e testes (feito em 18/12): `scripts/run-tbench.sh`, `smoke_ok.py`, `compare.py`, `queue.txt`, `start.sh`, `tests/test_kvark_tbench.py`.
2. Execução no rig:
   `USER_LAUNCHER=$HOME/LocalProjects/macstudio-local-llm-ngramq8/tools/scripts/serve-flashnext-splash.sh nohup caffeinate -i bash scripts/start.sh > logs/start.log 2>&1 < /dev/null &`
   Parar depois da linha atual: `touch logs/STOP`. Um novo início retoma o job do harbor.
3. Resumo em `results/summary.md`, com `results/tables.md`, e fechamento do manifesto (feito em 21/12).
