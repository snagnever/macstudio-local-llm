# Benchmarks padrão do repositório — resumo (2026-12-29)

**O LiveCodeBench v6 difícil (`lcb-hard`, 100 problemas) vira padrão. O tool-eval-bench vira teste de regressão.** O piloto do DeepSWE
não rodou.

**O veredito do `lcb-hard` é posterior aos resultados.** A primeira decisão foi "não entra", porque o avaliador errava em 9 itens. O usuário
aprovou a correção, e as mesmas respostas foram avaliadas e decididas de novo, com as mesmas regras e os mesmos limites. Nenhum modelo rodou de
novo.

O Flash-Next Swift 1.5 (driver) rodou com effort `xhigh`, e o Qwen4-35B-A3B base Q8, com effort `high`. Os dois rodaram no Splash 1.9.2. A
[página dos benchmarks padrão](../../../docs/standard-benchmarks.md) diz quando e como usar cada um.

## Decisões

| benchmark | primeira decisão ([arquivo](decision.md)) | decisão com o avaliador corrigido ([arquivo](regraded/decision.md)) |
|---|---|---|
| `lcb-hard` | não entra: falha em "Avaliador" (9 itens inválidos, limite de 5) | **padrão:** passa nas cinco regras |
| tool-eval-bench | **regressão:** falha em "Teto e piso" e em "Separação" | não muda |

| regra do `lcb-hard` | limite | resultado com o avaliador corrigido |
|---|---|---|
| Teto e piso | de 10% a 90% | 88% e 66% |
| Separação | intervalo de 95% sem o zero | +22 pontos para o driver (12 a 32) |
| Repetição | até 15% dos itens mudam | 11% |
| Custo | até 8 h por rodada | 7,88 h na rodada mais lenta |
| Avaliador | até 5 itens inválidos | 0 |

**Duas regras passam por pouco:**

- **Teto:** a regra lê a rodada 1 (88%). A rodada 2 deu 91%, e a média é 89,5%, com teto de 90%. Um modelo melhor que o driver tem só de 9 a
  12 pontos para mostrar a diferença.
- **Custo:** a rodada 2 do driver levou 7,88 h, com limite de 8 h.

## Notas

| | Flash-Next Swift 1.5, `xhigh`, rodada 1 | Flash-Next Swift 1.5, `xhigh`, rodada 2 | Qwen4-35B-A3B base Q8, `high`, rodada 1 |
|---|---:|---:|---:|
| `lcb-hard`, avaliador antigo | 80 de 100 | 82 de 100 | 58 de 100 |
| **`lcb-hard`, avaliador corrigido** | **88 de 100** | **91 de 100** | **66 de 100** |
| Tempo dos problemas | 7,45 h | 7,88 h | 7,58 h |
| Tokens de saída | 2,68 milhões | 2,85 milhões | 4,11 milhões |
| Respostas cortadas em 131.072 tokens | 2 | 4 | 9 |
| Pico de memória wired, com as conversas | 115,4 GB | 115,3 GB | 94,0 GB |

| | Flash-Next Swift 1.5, `xhigh` | Qwen4-35B-A3B base Q8, `high` |
|---|---:|---:|
| tool-eval-bench, rodadas 1 e 2 | 200 e 203 de 224 pontos | 203 e 204 de 224 pontos |
| Tempo dos cenários, rodadas 1 e 2 | 0,23 h e 0,24 h | 0,13 h e 0,13 h |

**O que é ruído e o que pode ser real:**

| comparação | número | leitura |
|---|---|---|
| `lcb-hard`, driver (rodada 1) contra Qwen4 | só o driver resolve 27, só o Qwen4 resolve 5, p = 0,0001 | provavelmente real |
| `lcb-hard`, driver, rodada 2 contra rodada 1 | 7 ganhos, 4 perdas, p = 0,55 | dentro do ruído |
| Tokens de saída, driver (rodada 1) sobre Qwen4 | 0,65 (95%: 0,55 a 0,77) | provavelmente real: o driver usa menos |
| Tempo, driver (rodada 1) sobre Qwen4 | 0,98 (95%: 0,83 a 1,17) | dentro do ruído |
| tool-eval-bench, driver contra Qwen4, sem o item inválido | -0,9 ponto percentual (95%: -5,2 a +3,4) | dentro do ruído |

São cinco comparações. O Qwen4 tem uma só rodada no `lcb-hard`, então o ruído dele não foi medido.

## O que a correção mudou

O avaliador novo aceita toda resposta certa pelo enunciado em 7 problemas e pula 6 testes que violam o enunciado. As
[300 linhas novas](regraded/) têm o resultado antigo e o novo. As respostas originais não mudaram.

**25 dos 300 resultados mudaram, todos de errado para certo e todos nos 9 itens inválidos.** Nenhum item fora dessa lista mudou.

| item | problema do avaliador antigo | driver, rodada 1 | driver, rodada 2 | Qwen4 |
|---|---|---|---|---|
| `abc315_e` | aceita qualquer ordem válida | passa a certo | passa a certo | passa a certo |
| `abc324_f` | aceita erro de 1e-9 | passa a certo | passa a certo | passa a certo |
| `abc396_e` | aceita qualquer sequência de soma mínima | passa a certo | passa a certo | passa a certo |
| `arc181_c` | aceita qualquer grade válida | passa a certo | passa a certo | continua errado |
| `arc185_c` | aceita qualquer trio válido | passa a certo | passa a certo | passa a certo |
| `arc190_a` | aceita qualquer plano de custo mínimo; o teste 14 está errado | passa a certo | passa a certo | passa a certo |
| `arc191_c` | aceita qualquer par válido | passa a certo | passa a certo | passa a certo |
| `3344` | os testes 6, 14 e 19 violam as restrições | continua errado | passa a certo | passa a certo |
| `abc392_f` | os testes 16 e 25 violam as restrições | passa a certo | passa a certo | passa a certo |

**Itens que nenhuma rodada acerta:** `abc398_g`, `arc184_c`, `arc190_c` e `arc193_d`. Li os quatro de novo, e cada um tem uma só resposta
certa. Uma busca direta confirmou os testes pequenos: 31 de 43, 28 de 42, 36 de 42, e 26 dos 63 casos do `arc193_d`. Os testes maiores não têm
essa confirmação.

**Limite:** as respostas dos outros itens não foram lidas uma a uma. A sessão que pediu a correção procurou nos outros 91 enunciados mais de uma
resposta aceita e não achou nenhuma.

## Efeito nas campanhas antigas

**Nenhuma nota publicada muda.** Procurei os 9 problemas em todos os arquivos de resultados do repositório, e só esta campanha os tem. As 50
questões mistas das campanhas antigas não incluem nenhum deles.

Fora dos resultados, a fila parada da [splash192-quality-2026-12](../../splash192-quality-2026-12/plan.md) deixou em `logs/` 15 respostas do driver a essa lista,
com o Splash 1.8.2. Elas passariam de 13 para 14 certas (`abc315_e`). Aquela campanha não as conta.

## O que não foi medido

- O DeepSWE (filas 5 e 6). Ele espera a decisão do usuário.
- Uma segunda rodada do Qwen4 no `lcb-hard`.
- Outro modelo perto do nível do driver. O teste separa o driver de um modelo 22 pontos abaixo.

## Stack completa

### Qwen3.8-Flash-Next (Qwen)

125B no total, 6B ativos, mais 51B de embedding n-gram e 4B de MTP. 512 experts, 10 ativos mais 1 compartilhado, 48 camadas, contexto nativo
262K, licença Qwen Community 1.0.

| item | valor |
|---|---|
| Pesos | Swift 1.5 fine-tune · `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` @ `0142554` (slot 1/c) |
| Quantização | GGUF `IQ4_XS`, tabela n-gram `Q8_0` (pacote local) |
| Tamanho em disco | 123,3 GB, dos quais 54,4 GB são a tabela n-gram |
| Memória depois da carga | 71,1 GB no Splash 1.9.2, também no maior dos 5 starts desta campanha |
| LoRA ou adaptador | nenhum |
| Draft | DFlash2 · `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174` |
| `lcb-hard` e tool-eval-bench, duas rodadas cada | Splash 1.9.2, effort `xhigh` |

### Qwen4-35B-A3B (Qwen)

35B no total, 3B ativos, mais 20B de embedding n-gram e 2B de MTP. 256 experts, 8 ativos mais 1 compartilhado, 40 camadas, contexto nativo 1M,
licença Apache-2.0.

| item | valor |
|---|---|
| Pesos | Base · `unsloth/Qwen4-35B-A3B-GGUF` @ `3260a77` (slot 0/o) |
| Quantização | GGUF `UD-Q8_K_XL` |
| Tamanho em disco | 62,3 GB, dos quais 21,8 GB são a tabela n-gram |
| Memória depois da carga | 41,8 GB no Splash 1.9.2, medida com o projetor de visão. Esta campanha rodou só texto: 40,8 GB no maior dos 4 starts |
| LoRA ou adaptador | nenhum |
| Draft | DFlash2 · `RadixArk/Qwen4-35B-A3B-Dflash2` @ `cb9d9b2` |
| `lcb-hard`, uma rodada, e tool-eval-bench, duas rodadas | Splash 1.9.2, effort `high` |

A memória e os drafts vêm dos [slots oficiais](../../../docs/official-drivers.md), com o mesmo pacote e o mesmo motor.

**Sampling, igual nos dois modelos:** `temperature` 1.0, `top_p` 0.95, `top_k` 20, `min_p` 0, sem penalidades. Contexto de 262144, até 131072
tokens por resposta, só texto, uma requisição por vez.

**Ferramentas de teste:**

- **`lcb-hard`:** `bench2.py` deste repositório, com o dataset `livecodebench/code_generation_lite` @ `0fe84c3`. As respostas saíram com os commits
  `d567c313` (rodada 1 do driver) e `e1bf3366` (as outras duas). O avaliador corrigido é o commit `8287b937`.
- **tool-eval-bench:** `3.3.1.dev71+g6092b2e53`, rubrica 24, sementes 42 e 43.
- **Estatística:** `tools/bench/stats.py`.

**Máquina:** Mac Studio M4 Max, 40 núcleos de GPU, 128 GB.
