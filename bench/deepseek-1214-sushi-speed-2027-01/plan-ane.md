> Current status: see the part "plan-ane.md" in [campaign.yaml](campaign.yaml). The main plan is [plan.md](plan.md).

# DeepSeek-V4.1-Flash-1214 no Sushi 2.0.0: ler o prompt com a GPU e o Neural Engine — runbook (2027-01-02)

**Pergunta:** o Neural Engine do M4 Max reduz o tempo de leitura de um prompt longo do DeepSeek-V4.1-Flash-1214?

**Origem:** pedido do usuário de 2027-01-02: "Crie um plano para testarmos nessa campanha as hipóteses de implementação, bem como uma margem para adicionar
variações". O usuário aprovou este desenho em 2027-01-02.

**O limite, mudado pelo usuário em 2027-01-02, antes de qualquer run:** "Aceitamos melhoras de tempo menor que 10% tbm, qualquer melhora de tempo é valida". A
primeira versão pedia 10% no fim, 15% na etapa 2 e metade do ganho calculado em cada hipótese. Agora um ganho vale quando o intervalo de 95% da razão fica
inteiro abaixo de 1.

**A ideia:** a GPU calcula os experts de um bloco do prompt enquanto o Neural Engine calcula, de outro bloco, as projeções da atenção e o expert
compartilhado. Essas contas têm pesos fixos, e o Neural Engine exige pesos fixos.

## O que já se sabe

| Fato | Valor | Origem |
|---|---|---|
| Leitura de 126 mil tokens | 186 s | `base-turn-1` e `base-turn-2` desta campanha |
| 16.384 tokens, 20 camadas | 23,7 s: atenção 11,3 s, experts 12,3 s | log do Sushi, média de 10 trechos |
| Mesma ideia no mesmo chip | 663 para 1.156 tok/s a 32K, NemoChonk-Nano. Só a parte intercalada deu +35% | [oMLX 7324](https://github.com/jundot/omlx/pull/7324), aberto, medido pelo autor |
| Conta dividida no mesmo chip | 1,77x a 14K, Qwen3.8-27B | [Splash 260](https://github.com/incoai/splash/pull/260), medido por um usuário |
| Estudo do Sushi | rejeitou o Neural Engine no M5 Max | `docs/ane_research.md`. A GPU do M5 Max tem unidades de matriz, e a do M4 Max não tem |

**O que ninguém mostrou:** o ganho no DeepSeek, ou com experts lidos do SSD.

**Estimativa do tempo de cada conta,** por 16.384 tokens. É um cálculo, não uma medida: usa as dimensões do modelo e supõe 13,2 trilhões de operações por
segundo na GPU, que é a velocidade dos experts. A etapa 1 troca estes números por medidas.

| Conta | Dimensões | Tempo |
|---|---|---|
| Projeção de entrada da atenção (`wq_a`, `wq_b`) | 5.120 → 1.280 → 32.768 | 2,4 s |
| Projeção de saída da atenção (`wo_a`, `wo_b`) | 32.768 → 8.192 em 8 grupos, depois → 5.120 | 3,7 s |
| Expert compartilhado | 5.120 → 2.304 → 5.120 | 1,8 s |
| **Total que pode sair da GPU** | | **7,9 s de 23,7 s (33%)** |

## Hipóteses

"Teto" é a razão calculada do tempo de leitura, com sobreposição perfeita e o Neural Engine entre 6 e 16 trilhões de operações por segundo.

| Nº | Nome (código) | O que vai para o Neural Engine | Teto | O que muda no Sushi |
|---|---|---|---|---|
| 1 | Expert compartilhado (`ane-shared`) | o expert compartilhado, enquanto a GPU calcula os outros experts do mesmo bloco | 0,93x | `stqRoutedEarly` sem o expert compartilhado, e uma soma no fim. A ordem não muda |
| 2 | Mais a entrada da atenção (`ane-input`) | a hipótese 1, e a projeção de entrada do bloco `k` na camada seguinte, enquanto a GPU calcula os experts do bloco `k+1` | 0,82x | os experts rodam bloco a bloco, e a atenção recebe a projeção pronta |
| 3 | Mais a saída da atenção (`ane-all`) | a hipótese 2, e a projeção de saída do bloco `k`, enquanto a GPU calcula a atenção do bloco `k+1` | 0,67x a 0,74x | o roteador do bloco `k` espera o resultado |
| 4 | Conta dividida (`ane-split`) | uma parte das colunas de `wq_b`, `wo_b` e do expert compartilhado. A GPU calcula o resto ao mesmo tempo | 0,86x a 0,92x | nenhuma mudança de ordem. É a alternativa se a 2 ou a 3 falhar |

- As hipóteses 1 a 3 somam. Cada uma vale sozinha, e a soma tem o maior ganho.
- **Por que o Sushi serve para isso:** `dsv41_macro.zig` lê 16.384 tokens por vez, em 4 blocos de 4.096, uma camada por vez.
- **Fica na GPU:** os 384 experts roteados, a atenção, o índice, o roteador e as hyper-connections. O Sushi exige precisão de 32 bits nos quatro últimos.
- **Fora do plano:** a escrita. O rascunho ocupa 4,4 ms de uma rodada de 45 ms, e cada chamada ao Neural Engine custa cerca de
  [0,095 ms](https://arxiv.org/pdf/2603.06728).

## Etapas e regras (fixadas antes do run)

As etapas 1 e 2 custam 1 hora de rig e não mudam o Sushi. Só a etapa 2 pode encerrar o plano antes do código.

### Etapa 1: quanto tempo as projeções ocupam

- **Teste:** leitura fria de 32K. Um start normal (`plain`), um com `SUSHI_ENGINE_KERNEL_PROF=all` (`prof`) e um com `SUSHI_ENGINE_KERNEL_DOUBLE` no kernel
  das projeções (`double`). Os dois métodos conferem um ao outro. Filas `queue-6-profile.txt` e 7: a 7 nasce do resultado da 6, que dá o nome do kernel.
- **Binário, mudado antes do run:** os três starts usam o nosso build com os símbolos e os patches desligados, e não o Sushi oficial. O log dá só o endereço de cada
  chamada, e sem os símbolos o endereço não diz qual projeção a fez.
- **Fila 7, fixada em 2027-01-02 depois da fila 6 e antes do run** (`queue-7-double.txt`): duas leituras, e não uma. A primeira repete `gemm_simdmat_64`, que o perfil mede
  em 11,0 s (projeções da atenção e do Engram). A segunda repete `gemm_simdmat_32`, que ele mede em 2,7 s (expert compartilhado). Os métodos concordam se a leitura
  cresce perto desses valores, contra a média de `plain` 1, 2 e 3. A diferença entre os `plain` é o ruído.
- **Sem limite para parar.** O resultado troca os tempos calculados por medidos e define a ordem das hipóteses: a de maior ganho por menos mudança vem primeiro.

### Etapa 2: o Neural Engine dá conta, ao lado da GPU

- **Programa:** um teste separado do Sushi, com o cliente do Neural Engine do Splash 1.9.3 (`runtime/ane/`, licença Apache 2.0). Ele é escrito e compilado no
  MacBook, e está em [scripts/ane-bench/](scripts/ane-bench/). O Splash não é alterado.
- **Mede:** cada conta da tabela, com 1.024, 2.048 e 4.096 tokens, em INT8 e FP16. Primeiro sozinha, depois com o Sushi lendo um prompt de 32K na GPU.
- **Como roda, fixado em 2027-01-02, antes do run no rig:** fila `queue-8-ane.txt`.
  - Os pesos são constantes do programa, com uma camada em cada programa. Uma matriz larga roda como soma de partes de 2.048 entradas. A fila mede também outros
    tamanhos de parte.
  - Ao lado do Sushi, o Neural Engine repete as cinco contas de uma camada, em FP16, sem parar. No uso real ele trabalha só uma parte do tempo, portanto a
    lentidão medida na GPU é um limite superior. São 2 leituras com ele e 2 sem ele, na ordem sem, com, com, sem.
  - A entrada tem valores sorteados, porque os valores de um prompt real só existem dentro do Sushi. A etapa 3 compara com valores reais.
- **Ensaio no MacBook (M5 Pro), 2027-01-02, sem valor para a regra:** em FP16, as cinco contas de 16.384 tokens em 20 camadas somam 7,0 s. O erro com os pesos
  reais das camadas 5, 20 e 35 vai de 0,04% a 0,12%. Em INT8 a soma é 6,2 s, e o erro do expert compartilhado é 1,5%, acima do limite.
- **Pontos de atenção:**
  - `wq_b` tem 32.768 saídas, e alguns compiladores aceitam até 16.384. O teste usa duas metades.
  - A entrada e a saída da atenção movem cerca de 45 GB por 16.384 tokens. A banda de dados do Neural Engine no M4 Max não tem medida publicada: há
    [24 GB/s no M5 Pro e 10 GB/s no M4](https://arxiv.org/pdf/2611.19101).
- **Passa se as duas condições valem:**
  - o tempo calculado com estas medidas é **menor que 1x** em pelo menos uma hipótese, já com a espera de cada entrega;
  - o erro relativo de cada conta é ≤ **1%**, com pesos reais de 3 camadas, contra o cálculo em 32 bits.
- **Cálculo:** maior valor entre o tempo que fica na GPU, com a lentidão medida, e o tempo do Neural Engine. Soma a espera de cada entrega.
  [scripts/ane_calc.py](scripts/ane_calc.py) o aplica, e foi escrito antes dos resultados da etapa 1 e da etapa 2:
  - a lentidão é a leitura com o Neural Engine dividida pela leitura sem ele, e vale só enquanto os dois trabalham;
  - cada entrega espera 0,17 ms, o maior valor que o Splash registra para um buffer da GPU que espera a CPU;
  - na hipótese 3, a saída da atenção do último bloco de cada camada não tem outra atenção ao lado. Ela soma um quarto do tempo dessas contas;
  - a hipótese 4 só é calculada se a 2 ou a 3 falhar.
- **Uma hipótese com tempo calculado de 1x ou mais não roda.** Se todas ficam assim, o plano termina, e nenhum código entra no Sushi.

**Resultado, 2027-01-02:** passam as três. Tempo calculado de 0,931x, 0,835x e 0,735x, e erro máximo de 0,13% em FP16. INT8 passa do limite de erro em duas contas,
portanto a etapa 3 usa FP16 ([resultado](results/summary.md#the-neural-engine-beside-the-gpu-stages-1-and-2)).

### Etapa 3: as hipóteses no Sushi

- **Binário:** um só, com uma variável de ambiente por hipótese. A referência é o mesmo binário com tudo desligado (`ane-off`).
- **Antes do rig:** os testes do Sushi no MacBook, sem falha nova, e um teste novo que compara cada conta com a da GPU.
  - **Parado em 2027-01-02:** às 14:36 o MacBook (M5 Pro, macOS 26.6.2, build 25G83) teve um kernel panic no driver da GPU. O processo era `test-trellis-experts`, da bateria completa do
    Sushi, no nosso commit sem o código do Neural Engine. Nenhum teste de GPU roda no MacBook desde então.
  - **No rig, aprovado pelo usuário em 2027-01-02 ("Pode pausar e testar"):** os 9 testes do código novo, um por vez, com `ane_code_test.py`. A bateria completa não roda.
  - **Consequência:** nenhum dos dois lados tem um resultado da bateria do Sushi.
- **Código da hipótese 1:** [patches/sushi-2.0.0-ane-shared.patch](patches/sushi-2.0.0-ane-shared.patch), sobre o patch `sushi-2.0.0-speed.patch`. Liga com `SUSHI_DSV41_ANE=shared`. Ele compila, e a parte do
  Neural Engine rodou sozinha com os pesos reais de três camadas. A leitura completa de um prompt ainda não rodou. Os pesos ocupam 1,42 GB (cálculo), que o orçamento do Sushi não conta.
- **Teste:** smoke de 32K, depois `cache_probe.py` a 128K, com 2 starts da hipótese e 2 da referência, alternados. A fila é [queue-9-ane-shared.txt](scripts/queue-9-ane-shared.txt).
  Cada fase só começa quando a anterior passa. Um bloco que volta para a GPU reprova a hipótese.
- **Cada hipótese e cada variação** também tem o tempo do turno e o tempo total da sessão, pelo mesmo `decide.py`.
- **Memória igual nos dois lados:** os pesos do Neural Engine ocupam cerca de 3,2 GB em INT8 (cálculo). A hipótese roda com 93 GiB de orçamento, e a referência
  com 96 GiB. A hipótese 1 usa 1,42 GB em FP16 e mantém os 93 GiB: a margem fica contra ela.

| Resultado da hipótese | Próximo passo |
|---|---|
| leitura fria mais rápida que a melhor configuração até ali, com o intervalo de 95% abaixo de 1 | ela fica, e a próxima hipótese soma sobre ela |
| ela fica, mas rende menos da metade do calculado | uma variação da reserva pode procurar a causa |
| sem ganho | a hipótese sai. A seguinte soma sobre a melhor configuração, ou a hipótese 4 entra no lugar |
| `tool_turn` > 1,03x, swap Δ > 0,5 GB, wired > 118 GB ou erro do Neural Engine | a hipótese sai |

### Etapa 4: confirmação da melhor

Starts novos, porque escolher a melhor entre várias aumenta o resultado dela por acaso.

| Medida | Teste | Limite |
|---|---|---|
| **Leitura fria a 128K** | `cache_probe.py`, 3 starts de cada lado | **< 1x, com o intervalo de 95% inteiro abaixo de 1** |
| Turno de agente | o mesmo | `tool_turn` ≤ 1,03x |
| Tempo do turno e tempo total da sessão | calculados dos mesmos starts | sem limite: informam ([definição](plan.md#time-of-a-turn-and-total-time)) |
| Escrita a 32K | `decode_probe.py`, 2 starts de cada lado | ≥ 0,98x |
| Memória | todos os starts | swap Δ ≤ 0,5 GB e wired ≤ 118 GB |
| Probabilidades do próximo token | 60 textos de 8 mil tokens, viés do cache desligado | divergência KL média ≤ 0,0066 |
| Tool calls | tool-eval-bench, seed 42, contra o [registro do mesmo pack](https://github.com/snagnever/macstudio-local-llm/tree/bench/deepseek-1214-sushi-2026-12/bench/deepseek-1214-sushi-2026-12) | a [regra do padrão](../../docs/standard-benchmarks.md#tool-eval-bench-the-standard-test-of-tool-calls) |

- **Por que 0,0066:** é 5% da divergência que a quantização já causa neste pack, 0,1311 no card. O viés fica desligado para que a diferença venha só do
  Neural Engine. Uma terceira execução, na GPU com blocos de outro tamanho, mostra o ruído.
- **Por que não HumanEval:** os prompts dele são curtos, e o Neural Engine só trabalha em prompts com pelo menos 512 a 2.048 tokens novos. O teste não veria
  a mudança.
- **Ruído, medido nos 12 starts a 128K desta campanha:** o desvio entre starts iguais é 0,02% na leitura fria e 0,5% no `tool_turn`. Com 3 starts de cada lado, o
  intervalo fica em ±0,05% e ±1,1%. Um ganho de 1% na leitura aparece com folga. Os starts iguais rodaram no mesmo dia, e a variação entre dias não foi medida.
- **Os limites de piora continuam:** o ganho na leitura não pode vir de uma perda no turno, na escrita, na memória ou no texto.
- **Se passa:** o resultado vai para o usuário. Nenhum driver muda.

## Reserva para variações

**3 horas de rig e no máximo 5 variações,** com cerca de 35 minutos cada uma. A reserva não usada volta para o rig.

| Nº | Variação | Valores | Quando vale a pena |
|---|---|---|---|
| V1 | Precisão dos pesos | INT8, FP16 | erro alto, ou INT8 sem ganho de velocidade |
| V2 | Tokens por entrega | 1.024, 2.048, 4.096 | o Neural Engine espera a GPU, ou passa dos 32 MB da memória interna |
| V3 | Parte do Neural Engine na conta dividida | 0,35, 0,50, 0,60 | um dos dois lados espera o outro |
| V4 | Conjunto de contas | tirar a que tem mais dados por operação (`wo_a`) | a banda de dados limita |
| V5 | Trecho lido por vez (`SUSHI_DSV41_MACRO_MAX`) | 8.192, 32.768 | poucos blocos para intercalar, ou memória curta |
| V6 | Memória dos pesos | todas as camadas, ou uma camada convertida por vez | swap, ou menos experts em memória |
| V7 | Retomada a cada 16.384 tokens (`cp16`) e leitura antecipada (`ahead`) junto | ligadas | sempre, se sobrar tempo: são as mudanças que já têm ganho |
| V8 | Serviço de embeddings ativo | indexação durante a leitura | sempre, se sobrar tempo: ele usa o mesmo Neural Engine |

**Regras da reserva:**

- Uma variação muda uma só coisa, a partir da melhor configuração até ali.
- A linha dela entra no [registro](#registro-das-variações) antes do run, com o motivo e o resultado previsto.
- Os limites não mudam durante os runs. Uma variação escolhida passa pela etapa 4 com starts novos.
- Uma variação da lista não precisa de outra aprovação. Uma ideia fora da lista precisa do sim do usuário e usa as mesmas 3 horas.
- O resumo diz quantas comparações foram feitas.

### Registro das variações

| Nº | O que muda | Motivo | Previsto | Leitura fria | Turno | Sessão | Decisão |
|---|---|---|---|---|---|---|---|

## Tempo

| Etapa | Rig | Base da conta |
|---|---|---|
| 1 | 15 min | 3 starts a 32K, 2,3 min cada um mais a pausa |
| 2 | 45 min | estimativa |
| 3 | 2 h 10 | 4 hipóteses, 4 starts de 4,9 min mais 2 min de pausa, e os smokes |
| 4 | 3 h | 6 starts a 128K, 4 de escrita (8,3 min), tool-eval-bench (43 min), probabilidades (cerca de 45 min, estimativa) |
| Correção de erros no rig | 1 h | o MacBook não tem memória para o modelo inteiro |
| Reserva | 3 h | 5 variações |
| **Teto** | **cerca de 10 h** | em janelas separadas. Sem driver e sem embeddings em cada uma |

**Lugar:** etapas 1 e 2 em uma janela curta depois das filas 4 e 5. Etapas 3 e 4 quando o código estiver pronto.

**Prioridade, mudada pelo usuário em 2027-01-02:** "Fale com a outra campanha que a prioridade é dessa aqui". Esta campanha não espera mais o fim de
deepseek-1214-sushi-2026-12. Quando esta campanha não tem um teste pronto, a outra usa o rig, e as duas sessões combinam cada troca.

## Limites do teste

- O patch é só para este rig. Ele usa uma interface privada da Apple, e uma versão nova do macOS pode quebrá-lo.
- O ganho aparece em prompts longos. No turno com 1.081 tokens novos, o SSD ocupa cerca de 2,3 s de 4,1 s.
- Muitos testes do Sushi precisam de modelos pequenos que não vêm no repositório dele. O teste completo do patch só acontece no rig.
- Não medidos: 256K, imagens, pedidos paralelos, energia e calor em uso longo.
- A divergência KL usa só as probabilidades que o servidor devolve. O smoke confirma quantas são.

## Configurações

Iguais às de [plan.md](plan.md#recommended-settings): pack STQ 1.75bpw `46af6eb`, Sushi 2.0.0, viés 0,35, effort `high`, temperature 1.0, contexto de 262.144. As
exceções são o orçamento de memória da etapa 3 e o viés desligado no teste de probabilidades.

## Aprovações

| O que precisa do sim | Estado |
|---|---|
| Este desenho: hipóteses, limites e reserva | aprovado em 2027-01-02: "Sim" |
| Até 10 h de rig, e o lugar das janelas | aprovado em 2027-01-02: "Sim" |
| Patch no Sushi e programa de teste, compilados no MacBook e instalados em uma pasta nova no rig | aprovado em 2027-01-02: "Sim" |

Não há download de modelo nem `sudo`. **Não faz parte do pedido:** mudança de slot, mudança no Docker, pull request ou comentário nos repositórios do Sushi, do
Splash e do oMLX.

## Tarefas

- [x] **1. Etapa 1:** o perfil rodou (`ane_profile.py`), e a fila 7 o confirma: 10,91 s contra 10,96 s, e 2,71 s contra 2,74 s
- [x] **2. Etapa 2:** rodou, e `ane_calc.py` aplica a regra: as três hipóteses passam
- [ ] **3. Hipótese 1:** o patch está escrito. Faltam os testes do código, o smoke e o run
- [ ] **4. Hipóteses 2 e 3,** uma por vez. A hipótese 4, se uma delas falhar
- [ ] **5. Variações** da reserva, com o registro preenchido antes de cada run
- [ ] **6. Etapa 4:** script das probabilidades, com testes, e a confirmação
- [ ] **7. Fechar:** resumo, `campaign.yaml` e o patch em `patches/`
