> Current status: see [campaign.yaml](campaign.yaml).

# Qualidade do Splash 1.9.2 com o driver Flash-Next — runbook (2026-12-27)

**Pergunta:** o driver Flash-Next Swift 1.5 (slot 1/c) responde tão bem no Splash 1.9.2 quanto na bateria já gravada?

**Origem:** ideia `splash192-quality` do backlog. Os slots do Splash rodam a 1.9.2 desde 27/12 ([resumo da troca](../splash192-quick-2026-12/results/summary.md)). A release avisa que a saída pode mudar, e a qualidade não foi medida. O usuário pediu o run em 27/12.

## Mudança do desenho em 27/12

O primeiro desenho rodava as duas versões em 100 problemas difíceis do LiveCodeBench e 50 questões do GPQA. O usuário decidiu comparar a 1.9.2 com os valores atuais, sem rodar a 1.8.2 de novo.

- A fila parou no primeiro bloco, com 15 respostas da 1.8.2. Elas ficam em `logs/` e não contam.
- Os 100 problemas difíceis saem, porque o driver só tem resultado gravado em 5 deles.
- As regras abaixo são de antes de qualquer resposta da 1.9.2 nesta bateria. O smoke da 1.9.2 (3 problemas difíceis) não conta na decisão.

## Interrupção do GPQA em 27/12

O GPQA rodou em duas partes. O usuário pediu a pausa para instalar a página ao vivo das campanhas e usá-la já nesta campanha.

- **Parte 1:** das 14:07 às 14:45, questões 1 a 21, com as ferramentas do commit `13cb0fe7`. A fila parou logo após a gravação da 21ª resposta.
- **Parte 2:** questões 22 a 50, com as ferramentas de `main` (`2ef57afd`, merge `9c96777c`). O `bench2.py --resume` pergunta só o que falta.
- **Igual nas duas partes:** o comando do servidor, as questões, o sampling, o effort e o teto de tokens. O `bench2.py` recusa a retomada se um deles muda, menos o comando do servidor, que foi comparado à mão.
- As 21 respostas são válidas, sem erro e sem corte, e contam na decisão. As regras não mudam.
- `runs.jsonl` tem um registro por parte. O da parte 1 tem exit 143. O pico de memória gravado nas linhas do GPQA é o da parte 2.

## Os dois lados

| lado | Splash | respostas |
|---|---|---|
| Base | 1.8.2 | Bateria gravada em 17/12, braço `t8k` da [flashnext-ngram-q8-2026-12](../flashnext-ngram-q8-2026-12/results/summary.md), com as notas do [corretor corrigido](../battery-regrade-2026-12/results/regrade-summary.md) |
| `s192` | 1.9.2 | Esta campanha |

**Igual nos dois:** pesos `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS` (`0142554`), tabela n-gram `Q8_0`, DFlash2, effort `xhigh`, contexto 262144, só texto, sampling do fabricante, teto de 131072 tokens, uma requisição por vez.

## Suítes

| suíte | questões | base |
|---|---:|---:|
| HumanEval | 164 | 162 |
| GPQA Diamond | 50 | 43 |
| LiveCodeBench v6, amostra mista | 50 | 50 |
| **Total** | **264** | **255** |

A bateria da base levou 160 minutos. A previsão é de cerca de 3 h. O HumanEval roda primeiro, porque é curto e mostra um erro de montagem.

## Regras (fixadas antes do run)

| regra | PASS | FAIL |
|---|---|---|
| **Acertos** | no máximo 5 a menos no total e 3 a menos por suíte | saldo negativo com p < 0,05 no McNemar, no total ou numa suíte |
| **Respostas cortadas** no teto | no máximo 2 a mais que a base, que não tem nenhuma | 3 ou mais |
| **Tokens de saída** | razão de até 1,15, ou intervalo que inclui 1 | razão acima de 1,15 com intervalo acima de 1 |

- Os limites de 5 e 3 são os das baterias anteriores do driver. Um saldo pior que eles com p ≥ 0,05 é **INCONCLUSIVE**: a decisão pede uma segunda rodada, com o sim do usuário.
- **Validade:** 264 respostas, as mesmas questões, nenhum erro de requisição, swap de no máximo 2 GB a mais. Uma linha inválida se repete inteira.
- **Ruído de referência:** duas rodadas do driver no HumanEval na 1.8.2 deram 162 e 159. No GPQA, dois braços do driver com notas parecidas diferem em 6 ou 7 questões.

**Limites do teste:**

- O HumanEval e o LiveCodeBench estão quase no máximo. Eles mostram uma quebra, não uma perda pequena. Só o GPQA tem folga nos dois sentidos.
- A base é de 10 dias antes, e os lados não alternam. Isso não afeta os acertos, mas impede comparar tempos e velocidade.
- PASS não prova que as versões são iguais.

| veredito | o que acontece |
|---|---|
| PASS | os slots ficam na 1.9.2 |
| FAIL | a sessão avisa o usuário e propõe a volta para a 1.8.2. O usuário decide |
| INCONCLUSIVE | a sessão propõe a segunda rodada |

O teste cobre o slot 1/c. O Qwen4 e o slot 3/uc na 1.9.2 continuam sem nota de qualidade.

## Execução

- **Python do runner:** `~/LocalProjects/local-llms/tools/local-llm-bench-m4-32gb/.venv`. O run é offline.
- **Antes:** driver descarregado e painel travado. O embedding fica ligado: a campanha não mede velocidade.
- **Reserva do rig:** `rig hold splash192-quality-2026-12` antes da parte 2 e `rig release splash192-quality-2026-12` no fim.
- **Fila:** `python3 tools/bench/run_queue.py --campaign bench/splash192-quality-2026-12 --idle-min 2 bench/splash192-quality-2026-12/scripts/queue.txt`.
- **Depois:** destravar o painel, carregar `flashnext-concise` e fazer um pedido curto.
- **Parar e avisar o usuário se:** a mesma linha falhar duas vezes, o swap crescer mais de 2 GB, o disco livre cair abaixo de 150 GB ou o driver não voltar.

## Tasks

- [x] **1. Smoke.** 3 respostas válidas na 1.9.2, em 27/12.
- [x] **2. Fila.** As 3 linhas rodaram, sem falha. O GPQA em duas partes, com a pausa de 27/12.
- [x] **3. Decisão.** PASS: 252 de 264 contra 255 (p = 0,55). As 11 questões diferentes estão lidas no [resumo](results/summary.md).
- [x] **4. Entrega.** [`results/summary.md`](results/summary.md) com a stack completa. O `campaign.yaml` e os outros documentos ficam para a sessão do MacBook.
