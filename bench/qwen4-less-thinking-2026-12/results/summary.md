# Qwen4-35B-A3B com menos thinking no Splash 1.8.2 — resumo (2026-12-16)

**Resposta:** só o Kvark-Sparkle-2.1 passa nas três regras. Ele gasta 0,52 do thinking da base (IC 95% 0,34–0,70) e acerta 237 de 264 questões, contra 241 da base. O ThinkingCap economiza o mesmo e falha em qualidade. O Swift em `high` mantém a qualidade e não economiza.

Tabelas completas: [tables.md](tables.md). Regras: [plan.md](../plan.md).

| | Base `q8h` | Kvark `sph` | ThinkingCap `tch` | Swift `swh` |
|---|---:|---:|---:|---:|
| GPQA | 43/50 | 43/50 | 41/50 | 40/50 |
| LiveCodeBench | 41/50 | 39/50 | 35/50 | 41/50 |
| HumanEval | 157/164 | 155/164 | 154/164 | 156/164 |
| Total de acertos | 241/264 | 237/264 | 230/264 | 237/264 |
| Tokens de thinking | 983.739 | 513.033 | 487.554 | 932.180 |
| Razão de thinking (IC 95%) | 1 | 0,52 (0,34–0,70) | 0,50 (0,32–0,73) | 0,95 (0,66–1,37) |
| Tempo de geração (min) | 123 | 56 | 57 | 112 |
| Perdeu / ganhou (p de McNemar) | — | 14 / 10 (0,54) | 18 / 7 (0,04) | 13 / 9 (0,52) |
| Tool calls | 20/20 | 20/20 | 20/20 | 20/20 |
| Veredito | referência | **passa** | falha em qualidade | falha em tokens |

O Kvark repete o resultado de 12/2026 no Splash 1.7.8, que tinha razão de 0,63 (0,39–0,92) com as mesmas questões.

## Limites

- **Poucas questões concentram o thinking.** As 5 mais longas somam de 49% a 62% do total de cada braço. Por isso os intervalos são largos.
- **Uma resposta por questão.** O teste detecta só uma perda grande de qualidade.
- **Quantização do Kvark.** A tabela n-gram dele vem em IQ4_NL (11,5 GB); a dos outros vem em Q8_0 (21,8 GB). A Egzakta não publica um Q8 com a tabela em Q8_0. O efeito do treino não fica isolado.
- **Quantização do ThinkingCap.** O pack é `Q8_0`; a base e o Swift guardam a atenção e tensores pequenos em BF16.
- **Swift fora do effort recomendado.** A UkisAI recomenda `xhigh`. A etapa x foi interrompida pelo usuário em 16/12 e não dá veredito (seção abaixo).
- **Campo `reasoning_effort` das sondas de tool call.** Os registros mostram `xhigh`, o valor que o cliente pediu. O log do servidor mostra `effort xhigh → high` em todos os requests dos quatro braços.
- **Fora do teste:** agente de código, contexto longo e vazamento de idioma em pt-BR. O Kvark já falhou na guarda de idioma em 12/2026.

## Etapa x: Swift em `xhigh`, interrompida

O usuário parou a etapa durante o HumanEval. GPQA e LiveCodeBench não rodaram em `xhigh`. O log confirma `effort xhigh` nas sondas.

| As mesmas 129 questões do HumanEval | Base `high` | Swift `high` | Swift `xhigh` |
|---|---:|---:|---:|
| Tokens de thinking | 32135 | 22980 | 26576 |
| Mediana por questão | 103 | 84 | 98 |
| Acertos | 125 | 123 | 120 |

Sondas de tool call em `xhigh`: 19/20 sessões, 10893 tokens de saída, contra 3897 do Swift em `high`.

## Diagnóstico: por que o Swift não economizou

- **O teste carregou o peso certo.** O GGUF do Swift tem o mesmo chat template da base e a atenção diferente.
- **O teste detecta economia.** Kvark e ThinkingCap gastaram metade do thinking da base na mesma bateria.
- **O peso publicado não bate com o model card.** A UkisAI diz que cortou tokens nos blocos MoE/MLP e ancorou a atenção. Por amostragem, os blocos MoE/MLP são idênticos aos da base no GGUF (todas as camadas) e no BF16 original (camadas 3, 20 e 33). Só a atenção mudou, cerca de 0,1%. Relato igual: [discussão 8](https://huggingface.co/ukisai/Swift-Qwen4-35B-A3B/discussions/8).
- **Isso não prova a causa.** ThinkingCap e Kvark também têm os experts da base na camada 20 e economizam.
- **O intervalo é largo.** A razão de 0,66 a 1,37 não exclui uma economia de até 34%. Por suíte, a razão é 1,18 no GPQA, 0,79 no LiveCodeBench e 0,61 no HumanEval. Só mais respostas por questão resolvem a dúvida.

## Decisão

O Kvark é candidato a um teste de agente. Ele não substitui o modelo do servidor diário com estes dados.
