# Qualidade do Splash 1.9.2 com o driver Flash-Next — resumo (2026-12-27)

**Veredito: PASS.** O driver Flash-Next Swift 1.5 `IQ4_XS` (slot 1/c, effort `xhigh`) acerta 252 das 264 questões da
bateria no Splash 1.9.2, contra 255 na bateria gravada em 17/12 no Splash 1.8.2. O saldo de 3 a menos está dentro dos
limites fixados antes do run, e a diferença está dentro do ruído (p = 0,55).

As regras e os limites são os do [runbook](../plan.md), escritos antes de qualquer resposta desta bateria.

| regra | limite do PASS | resultado | veredito |
|---|---|---|---|
| Acertos | no máximo 5 a menos no total e 3 a menos por suíte | 3 a menos no total, 3 a menos no GPQA (exatamente no limite) | PASS |
| Respostas cortadas no teto | no máximo 2 a mais que a base | 0 nos dois lados | PASS |
| Tokens de saída | razão de até 1,15, ou intervalo que inclui 1 | 0,90 (IC 95% 0,70 a 1,13) | PASS |

## Acertos por suíte

| suíte | base, Splash 1.8.2 | Splash 1.9.2 | perde | ganha | p (McNemar) | leitura |
|---|---:|---:|---:|---:|---:|---|
| HumanEval | 162 de 164 | 163 de 164 | 1 | 2 | 1,00 | dados insuficientes |
| GPQA Diamond | 43 de 50 | 40 de 50 | 5 | 2 | 0,45 | dentro do ruído |
| LiveCodeBench v6, amostra mista | 50 de 50 | 49 de 50 | 1 | 0 | 1,00 | dados insuficientes |
| **Total** | **255 de 264** | **252 de 264** | **7** | **4** | **0,55** | dentro do ruído |

Os dois lados responderam às mesmas 264 questões, com o mesmo prompt, o mesmo sampling e o mesmo teto de tokens. Nenhuma
questão ficou de fora da comparação. O corretor é o mesmo nos dois lados: as notas da base são as do
[corretor corrigido](../../battery-regrade-2026-12/results/regrade-summary.md).

**O que é ruído e o que pode ser real.** Todas as comparações ficam dentro do ruído ou têm dados insuficientes. Nenhuma
chega perto de p = 0,05, e foram 4 comparações de acertos (3 suítes e o total). Duas rodadas dos mesmos pesos no
HumanEval no Splash 1.8.2 deram 162 e 159, uma diferença igual à desta bateria inteira. No GPQA, dois braços do
driver com notas parecidas diferem em 6 ou 7 questões, contra as 7 daqui. **Um p alto não prova que as duas versões são
iguais:** com 50 questões, o GPQA não distingue uma perda pequena de nenhuma perda.

## As 11 questões que só um lado acerta

Li cada uma contra o enunciado e contra o teste.

**GPQA (5 perdas, 2 ganhos).** São questões de química e biologia de múltipla escolha, e a resposta é uma letra só. Nos
7 casos as duas respostas têm só a letra, sem erro e sem corte: muda a letra escolhida, não o formato. O número de
tokens de raciocínio varia nos dois sentidos — na questão 114 o 1.9.2 pensou 19 155 tokens contra 2 545 da base e errou;
na 71 pensou 36 401 contra 111 704 e errou; na 40 pensou 1 429 contra 20 314 e acertou. Não há um padrão de tema: as
perdas são NOESY, rearranjo de Cope, sequência de bromação, sequência de P53 e rearranjo sigmatrópico.

**HumanEval `order_by_points` (perda).** O 1.9.2 soma os dígitos de `abs(x)`, então `-11` recebe soma 2 em vez de 0. A
base trata o sinal do primeiro dígito e passa. É um erro de leitura do enunciado, não uma quebra de formato.

**HumanEval `choose_num` e `find_zero` (2 ganhos).** No `choose_num`, a base esquece o caso `x > y` e o 1.9.2 o trata. No
`find_zero`, a base falha depois de 40 121 tokens e o 1.9.2 passa com 7 688.

**LiveCodeBench `abc301_b` (perda, nível easy).** O 1.9.2 escreve `a[i]` e depois preenche o intervalo até `a[i+1]`
inclusive, então repete cada valor da entrada. Falha no primeiro teste. A base monta a mesma lista sem a repetição.

Nenhuma das 11 respostas tem erro de requisição, corte no teto ou texto degenerado. As perdas são respostas erradas
comuns, do tipo que o modelo já dava na base.

## Tokens, tempo e memória

| medida | base, Splash 1.8.2 | Splash 1.9.2 | leitura |
|---|---:|---:|---|
| Tokens de saída, total | 997 613 | 898 516 | razão 0,90 (IC 95% 0,70 a 1,13), dentro do ruído |
| Tokens de raciocínio, total | 963 216 | 860 369 | razão 0,89 (IC 95% 0,69 a 1,13), dentro do ruído |
| Respostas cortadas no teto | 0 | 0 | — |
| Pico de memória wired | não gravado por suíte | 87,6 GB (HumanEval), 79,9 GB (GPQA), 82,0 GB (LCB) | inclui as conversas |
| Crescimento de swap | — | 0,00 GB em todas as linhas | — |
| Memória depois da carga | 71,6 GB | 71,1 GB | medida em outra campanha, ver a stack |

**O tempo e a velocidade não são comparáveis.** A base é de 10 dias antes, os dois lados não se alternam, e o serviço de
embedding ficou ligado nesta campanha. Os números de tempo ficam aqui só como registro do custo: HumanEval 40,1 min,
GPQA 37,9 + 44,4 min em duas partes, LiveCodeBench 55,8 min, mais 26,1 min do smoke. A bateria da base levou 160 min.

## O que não foi medido

- **Só o slot 1/c.** O Qwen4 e o slot 3/uc rodam no Splash 1.9.2 desde 27/12 e continuam sem nota de qualidade.
- **O HumanEval e o LiveCodeBench estão quase no máximo** (162 e 50 de 50 na base). Eles mostram uma quebra, não uma
  perda pequena. Só o GPQA tem folga nos dois sentidos, e com 50 questões.
- **Uma rodada por lado.** O ruído desta bateria não foi medido aqui; a referência vem de rodadas anteriores do driver.
- Velocidade, prefill, tempo de turno e contexto longo: fora desta campanha. A [troca de versão](../../splash192-quick-2026-12/results/summary.md)
  mediu esses itens.

## Como o run aconteceu

- **Fila:** 3 linhas no Splash 1.9.2, porta 8591, com o lançador oficial do slot 1/c e `--text-only`. O smoke de 3
  problemas difíceis não conta na decisão.
- **O GPQA rodou em duas partes.** O usuário pediu o rig às 14:45, depois da resposta 21, para instalar a página ao vivo
  das campanhas. A fila voltou às 14:46 e o `bench2.py --resume` perguntou só as 29 questões que faltavam. As duas
  partes têm o mesmo comando de servidor, as mesmas questões, o mesmo sampling, o mesmo effort e o mesmo teto; comparei
  o comando à mão e o `bench2.py` recusaria a retomada se um dos outros mudasse. A resposta 22 foi conferida uma a uma.
- **A primeira fila, que comparava o 1.8.2 com o 1.9.2, foi parada em 13:18 com 15 respostas**, depois de o usuário
  decidir comparar com os valores gravados. Esse registro fica em `runs.jsonl` com exit 143, e as respostas ficam em
  `logs/`, fora da contagem.
- **A página ao vivo** leu os arquivos da campanha durante a parte 2 do GPQA e o LiveCodeBench. Ela não envia requisições
  ao modelo. Um teste de velocidade de outra sessão usou o driver só depois do fim da fila e da devolução do rig.
- **Nenhuma linha falhou** e nenhuma rodou duas vezes. O disco ficou em 1114 GB livres e o swap não cresceu.
- **Devolução do rig:** `rig release` às 16:35, `flashnext-concise` carregado pelo painel na porta 8585 como processo
  53965, com um pedido curto de teste respondido. Depois disso, e fora desta campanha, outra sessão trocou o modelo com o
  sim do usuário para um teste de oMLX e recarregou o driver às 17:19: o processo atual é 59623.

Arquivos: `results/decision.md` e `results/decision.json` (as regras aplicadas), `results/s192-humaneval.jsonl`,
`results/s192-gpqa.jsonl`, `results/s192-livecodebench.jsonl` (uma linha por questão, com a resposta) e
`results/runs.jsonl` (um registro por start de servidor).

## Stack completa

Os dois lados só diferem na versão do motor.

### Qwen3.8-Flash-Next (Qwen)

125B no total, 6B ativos, mais 51B de embedding n-gram e 4B de MTP. 512 experts, 10 ativos mais 1 compartilhado, 48
camadas, contexto nativo 262K, licença Qwen Community 1.0.

| item | valor |
|---|---|
| Pesos | Swift 1.5 fine-tune · `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` @ `0142554` |
| Quantização | GGUF `IQ4_XS`, tabela n-gram `Q8_0` (pacote local) |
| Tamanho em disco | 123,3 GB, dos quais 54,4 GB são a tabela n-gram |
| Memória depois da carga | 71,6 GB no Splash 1.8.2, 71,1 GB no Splash 1.9.2 |
| LoRA ou adaptador | nenhum |
| Draft | DFlash2 · `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174` |
| Effort de raciocínio | `xhigh` nos dois lados |

| teste | motor | effort |
|---|---|---|
| Bateria gravada em 17/12, braço `t8k` da [flashnext-ngram-q8-2026-12](../../flashnext-ngram-q8-2026-12/results/summary.md) | Splash 1.8.2 | `xhigh` |
| Esta bateria, braço `s192` | Splash 1.9.2 | `xhigh` |

**Sampling, igual nos dois lados** (padrão do fabricante, fixado no lançador): `temperature` 1.0, `top_p` 0.95, `top_k`
20, `min_p` 0, `presence_penalty` 0, `frequency_penalty` 0, `repetition_penalty` 1.0. Contexto 262144, teto de 131072
tokens por resposta, só texto, uma requisição por vez.

**Ferramentas de teste:** `tools/local-llm-bench-m4-32gb/scripts/bench2.py` deste repositório, com as suítes `humaneval`
(164), `gpqa` (50) e `livecodebench --lcb-version release_v6` (50, amostra mista). Orquestração por
`tools/bench/with_server.py` e `tools/bench/run_queue.py`. Commits das ferramentas: `13cb0fe7` (HumanEval e parte 1 do
GPQA) e `8a146362` (parte 2 do GPQA e LiveCodeBench); nenhuma mudança não comitada em `tools/` nos dois casos.
Estatística por `tools/bench/stats.py` (McNemar exato e bootstrap de 95% sobre as questões).

**Máquina:** Mac Studio M4 Max, 40 núcleos de GPU, 128 GB.
