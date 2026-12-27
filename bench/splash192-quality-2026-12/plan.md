> Current status: see [campaign.yaml](campaign.yaml).

# Qualidade do Splash 1.9.2 com o driver Flash-Next — runbook (2026-12-27)

**Pergunta:** o driver Flash-Next Swift 1.5 (slot 1/c) responde tão bem no Splash 1.9.2 quanto no 1.8.2?

**Origem:** ideia `splash192-quality` do backlog. Os slots do Splash rodam a 1.9.2 desde 27/12 ([resumo da troca](../splash192-quick-2026-12/results/summary.md)). A release avisa que a saída pode mudar, e a qualidade não foi medida. O usuário pediu o run em 27/12.

## Braços

| braço | Splash | igual nos dois |
|---|---|---|
| `s182` | 1.8.2 | pesos `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS` (`0142554`), tabela n-gram `Q8_0`, DFlash2 |
| `s192` | 1.9.2 | effort `xhigh`, contexto 262144, só texto, sampling do fabricante, teto de 131072 tokens |

O comando do servidor vem do launcher oficial. Só o binário muda (há um teste para isso).

## Suítes

| suíte | questões | por que |
|---|---:|---|
| `lcb-hard`: LiveCodeBench v6, só problemas difíceis | 100 de 350 | O driver faz 50 de 50 na amostra mista. Esta é a lista fixa da [campanha do padrão](../benchmark-standard-2026-12/plan.md): [`lcb-hard-100.json`](../../tools/local-llm-bench-m4-32gb/benchmarks/lcb-hard-100.json) |
| GPQA Diamond | 50 | Não está saturada: 41 a 46 de 50. A amostra é a das baterias anteriores |

- **HumanEval fica de fora:** 156 a 163 de 164 em todos os braços.
- **O tool-eval-bench fica de fora.** Ele exige instalar um pacote de terceiros, e a campanha do padrão ainda não o conferiu. As tool calls na 1.9.2 já deram 20 de 20.

## Fila

Uma requisição por vez. Os braços alternam, e o primeiro muda a cada bloco: `s182 s192`, `s192 s182`, `s182 s192`.

| linha | conteúdo | tempo previsto |
|---|---|---:|
| smoke | 3 problemas difíceis na 1.9.2 | 15 min |
| `lcba`, `lcbb` | 2 blocos de 50 problemas por braço | 4 × 3 h |
| `gpqa` | 50 questões por braço | 2 × 1,4 h |

O total previsto é de 12 a 16 h. A base é a bateria do `t8k`: 210 s por problema difícil e 85 min no GPQA.

## Regras (fixadas antes do run)

| regra | PASS | FAIL |
|---|---|---|
| **Acertos**, 150 questões | saldo de no máximo 7 questões a menos | saldo negativo com p < 0,05 no McNemar |
| **Respostas cortadas** no teto | no máximo 2 a mais | 3 ou mais |
| **Tokens de saída** | razão de até 1,15, ou intervalo que inclui 1 | razão acima de 1,15 com intervalo acima de 1 |

- Um saldo de 8 ou mais com p ≥ 0,05 é **INCONCLUSIVE**: a decisão pede uma segunda rodada, com o sim do usuário.
- **Validade:** 150 respostas por braço, a mesma lista, nenhum erro de requisição, swap de no máximo 2 GB a mais. Uma linha inválida se repete inteira.
- **Ruído de referência:** dois braços do driver com notas parecidas diferem em 6 ou 7 das 50 questões do GPQA.
- **Limite do teste:** com cerca de 30 resultados diferentes, a regra só detecta uma perda de 12 questões (21 contra 9). PASS não prova que as versões são iguais.

| veredito | o que acontece |
|---|---|
| PASS | os slots ficam na 1.9.2 |
| FAIL | a sessão avisa o usuário e propõe a volta para a 1.8.2. O usuário decide |
| INCONCLUSIVE | a sessão propõe a segunda rodada |

O teste cobre o slot 1/c. O Qwen4 e o slot 3/uc na 1.9.2 continuam sem nota de qualidade.

## Execução

- **Dataset:** o LiveCodeBench (4,2 GB, revisão `0fe84c3`) vai do MacBook para o cache do Hugging Face do rig. O run é offline.
- **Python do runner:** `~/LocalProjects/local-llms/tools/local-llm-bench-m4-32gb/.venv`.
- **Antes:** conferir que nenhum pedido está ativo, travar o painel, `rig.py unload --yes`. O embedding fica ligado: a campanha não mede velocidade.
- **Fila:** `python3 tools/bench/run_queue.py --campaign bench/splash192-quality-2026-12 --idle-min 2 bench/splash192-quality-2026-12/scripts/queue-smoke.txt`, e depois `queue.txt`.
- **Depois:** destravar o painel, carregar `flashnext-concise` e fazer um pedido curto.
- **Parar e avisar o usuário se:** a mesma linha falhar duas vezes, o swap crescer mais de 2 GB, o disco livre cair abaixo de 150 GB ou o driver não voltar.

## Tasks

- [ ] **1. Smoke.** Ler as 3 respostas: texto, tokens, `error`, correção.
- [ ] **2. Fila.** Rodar as 6 linhas e conferir cada saída.
- [ ] **3. Decisão.** `python3 bench/splash192-quality-2026-12/scripts/decide.py`. Ler contra o enunciado os problemas que só um braço acerta.
- [ ] **4. Entrega.** `results/summary.md` com a stack completa, o `campaign.yaml` e os documentos que dizem que a qualidade não foi medida.
