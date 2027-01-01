> Current status: see [campaign.yaml](campaign.yaml).

# NemoChonk-Nano no Splash 1.9.3: duas mudanças no código para o M4 Max — runbook (2027-01-01)

**Pergunta:** no M4 Max de 40 núcleos, alguma de duas mudanças no código do Splash 1.9.3 faz o NemoChonk-Nano original (effort `high`) escrever pelo menos 3% mais rápido que o mesmo código sem mudança?

**Origem:** pedido do usuário de 01/01: "Vamos começar a baixar o código do splash [...] para tornar o nemochonk mais rápido". A campanha substitui a ideia `nemochonk-splash-kernels` do backlog. Ela parte da configuração que vence a [nemochonk-speed-2026-12](../nemochonk-speed-2026-12/plan.md).

## Arms

Os quatro braços usam o mesmo pack, o mesmo draft e as mesmas opções. Só o código do motor muda.

| | Nome (código) | O que muda no código | Medida dos autores | Roda |
|---|---|---|---|---|
| Referência | Splash 1.9.3 sem mudança (`base`) | nada: `0f6074d4`, a tag 1.9.3, compilada no MacBook | | sim |
| 1 | experts ao lado da atenção (`paired`) | a GPU calcula os experts e a atenção de uma camada ao mesmo tempo. A 1.9.3 só faz isso no M5. A mudança liga o caminho também no M4: [paired-experts.patch](scripts/paired-experts.patch), 4 arquivos | 7% menos tempo por ciclo, em um M5 Max com um pedido. Nenhuma no M4 | sim |
| 2 | menos linhas verificadas (`floor`) | [PR 1465](https://github.com/incoai/splash/pull/1465), aberta, @ `792cdeee`: depois do draft, o motor deixa de verificar os tokens pouco prováveis | com NemoChonk em um M3 Ultra: código −0,4%, prosa +0,8%, raciocínio +6,4% de tok/s | sim |
| 3 | as duas mudanças (`both`) | `paired` e `floor` juntas | | só se `paired` passar na etapa 2 |

| Item comum | Valor |
|---|---|
| Pack | `ISTA-DASLab/NemoChonk-Nano-95B-A7B-Preview-GSQ-RCO-GGUF` @ `e914438`, IQ3_XXS, 37,0 GB. Já está no rig |
| Draft | `tlwu/NemoChonk-Nano-95B-A7B-DFlash2` @ `9ab9d4a`, 1,12 GB. Já está no rig |
| Compilador | Metal 32023.928, Xcode 27.3, macOS 26.6.2, no MacBook M5 Pro |

- **Only this differs between the arms:** o arquivo `engine/splash`. O `splash.metallib` dos quatro é o mesmo (SHA-256 `c59007c7…`).
- **Por que a referência é compilada:** o `splash.metallib` da versão oficial tem outro SHA-256 (`965cb667…`). Comparar com ela mistura a mudança do código com a mudança do compilador.
- **Not in the test, and why:**
  - [PR 1616](https://github.com/incoai/splash/pull/1616) (decodificação do formato MXFP4): só age no pack oQ4e. Os experts do GSQ-RCO não são MXFP4. O autor mede −1,5% de tempo de GPU, com outro modelo em um M5 Pro. Ela volta para a lista se o slot ficar com o oQ4e.
  - [PR 1453](https://github.com/incoai/splash/pull/1453) (escolha de kernels do M4 Pro e Max): o autor mede nenhuma mudança com um pedido de cada vez.

## Recommended settings

Lidos de novo em 01/01.

| Setting | Value | Source |
|---|---|---|
| Sampling: temperature, top_p, top_k, min_p | 1.0, 1.0, 0 (desligado), 0.005 | [card da Mistral](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview). O card não cita o top_k; 0 é o padrão do Splash para a família |
| Thinking effort | `high` | card da Mistral: o padrão, "for most workloads" |
| `--verify-rows` | `auto` nos textos | padrão do [Splash](https://github.com/incoai/splash/blob/1.9.3/docs/server.md), e é como o slot roda |
| Linhas fixas (`--step-rows`) na etapa 2 | 4 e 8 | o [guia de validação](https://github.com/incoai/splash/blob/1.9.3/docs/validate.md) pede passos iguais para comparar duas versões. Com `auto`, cada versão escolhe outro número de linhas |
| KV e estado | `int8` e `fp32` | padrões do Splash |
| `--idle-release off`, `--max-context 262144`, `--language-only`, `--offline` | escolhas do teste, iguais em todos | as da nemochonk-speed-2026-12 |

## Measures

| Step | Content | Rig time |
|---|---|---|
| 1. Correção | teste `nemochonk-target ... bitwise` do Splash, com `MTL_SHADER_VALIDATION=1`, nos quatro motores, um de cada vez. Depois, um start do servidor a 32K por motor | 15 min |
| 2. Tempo por ciclo | `decode-profile` com `base` e `paired`: contexto de 32K, 4 e 8 linhas fixas, semente fixa, `--attribute off`, 4 execuções por lado, intercaladas | 30 min |
| 3. Textos | `decode_probe.py`: 8 tipos de texto a 32K e a 128K, 2 respostas por texto, 3 starts por braço, intercalados | 2 h com 4 braços; 1 h com `base` e `floor` |

**Rig time in total:** cerca de 3 h com os quatro braços e 2 h se `paired` sair na etapa 2. Limite: 4 h.

- A etapa 3 vem dos tempos gravados em `runs.jsonl` da nemochonk-speed-2026-12: 8,2 min por start com este pack, mais 2 min de pausa.
- As etapas 1 e 2 são estimativas: nenhum registro tem o tempo do `decode-profile` neste rig.

**Por que `floor` não passa pela etapa 2:** a mudança dele é o número de linhas. Com linhas fixas, ela não age.

## Reading and rule (fixed before the run)

- **Statistic:** razão das médias geométricas com IC 95%, de `tools/bench/stats.py` e `tools/bench/speed.py`. A etapa 3 tem dois intervalos: um sobre os 16 pares de texto e contexto, outro sobre os 3 starts.
- **Noise:** seis starts da mesma configuração, com a versão oficial, deram de 97,1 a 98,5 tok/s na média dos 16 pares (desvio de 0,5%; os 15 pares de starts ficam entre 0,988× e 1,015×). Com 3 starts por lado, o intervalo esperado é de ±1,2% sobre starts e de cerca de ±1,6% sobre textos. O limite de 3% fica acima dos dois.
- **Base:** ela deve ficar a menos de 2% dos 98,0 tok/s gravados. Se não ficar, o resumo diz que a compilação muda a velocidade. A comparação entre os braços continua válida.
- **A run is valid when:** zero erro, todos os textos com pelo menos 256 tokens por resposta, e a versão do motor igual à do braço.

**Etapa 1:** um motor que falha no teste de correção sai da campanha. Se `base` falhar, a campanha para.

**Etapa 2, só para `paired`:**

| Result | Condition | Next step |
|---|---|---|
| passa | tempo médio de relógio por ciclo ≤ 0,98× da base na média de 4 e 8 linhas, com o IC inteiro abaixo de 1, e o mesmo `output digest` | `paired` e `both` entram na etapa 3 |
| sai | qualquer outro resultado válido | a etapa 3 roda só com `base` e `floor` |

O resumo mostra também o tempo de GPU. Ele não decide.

Um `output digest` diferente significa que a mudança altera o texto. `paired` então sai, mesmo se for mais rápido.

**Etapa 3, cada braço contra `base`:**

| Result | Condition | Next step |
|---|---|---|
| `propose the build` | velocidade média ≥ 1,03×, com os dois intervalos inteiros acima de 1 | propor ao usuário este motor para o NemoChonk |
| `small gain` | os dois intervalos acima de 1, e média abaixo de 1,03× | não manter um motor próprio. Esperar a mudança em uma versão oficial |
| `no gain` | qualquer outro resultado válido | a versão oficial fica |
| `incomplete` | dados ausentes ou inválidos | repetir a linha uma vez |

Se mais de um braço passar, vale o mais rápido. Com menos de 1% entre eles, vale o que tem uma só mudança.

**Etapa 4, pedida pelo usuário em 01/01, depois do resultado das etapas 2 e 3:** a velocidade de escrita de `paired` e `both`, que o filtro da etapa 2 tirou.

- **Arms:** `base`, `paired` e `both`, intercalados, com 5 starts cada (números 4 a 8). `base` roda de novo, porque a comparação pede medidas do mesmo período. `floor` não roda de novo.
- **Settings:** os mesmos da etapa 3.
- **Rule:** a tabela da etapa 3, sem mudança, só com os starts 4 a 8. Os starts 1 a 3 de `base` não entram.
- **Por que 5 starts:** os starts da etapa 3 variaram mais que o previsto (desvio de 1,3%). Com 3 por lado, o intervalo esperado é de ±3,0%, igual ao limite. Com 5, ele é de ±1,9%.
- **Both verdicts:** o resumo dá o veredito da regra original, em que o filtro tira os dois motores, e o da etapa 4, com a data do pedido.
- **Comparisons:** a campanha passa a ter quatro comparações. Um resultado perto do limite pode ser acaso.

## Limits of the test

- **O primeiro start de cada motor mede o custo de cada número de linhas, e os outros reutilizam essa medida.** O Splash guarda os custos por compilação. Uma medida ruim no smoke pode pesar nos 3 starts daquele motor.
- **São até 3 comparações na etapa 3.** Um resultado perto do limite pode ser acaso.
- **Uma vitória não muda o slot.** O pack GSQ-RCO ainda precisa do teste de qualidade (ideia `nemochonk-gsq-quality`), e o slot 0/o roda no oMLX.
- **Um motor próprio tem custo:** cada versão nova do Splash pede outra compilação e outro teste.
- **`floor` não muda a distribuição do texto:** o motor sorteia cada token pela semente, pela posição e pelos tokens anteriores. A campanha não mede a qualidade.
- **Não medidos:** tempo do turno de agente, pedidos paralelos, 256K, imagens e outros modelos. As duas mudanças agem só na escrita, e não na leitura do prompt.

## State before the run

Feito no MacBook em 01/01, fora do rig:

- Os quatro motores estão compilados. SHA-256 de `engine/splash`: `base` `7d43f32b…`, `paired` `16e1dded…`, `floor` `8eba93fe…`, `both` `8d5a8062…`.
- Cinco testes de CPU do Splash e o teste `nemochonk-target` passam nos quatro, no M5 Pro. O M4 usa outros kernels, por isso a etapa 1 repete o teste no rig. A suíte completa do Splash não rodou.
- [`chat-tokens.txt`](scripts/chat-tokens.txt) tem o prompt do `decode-profile` com os tokens do NemoChonk, feito pelo script `chat_prompts` do Splash.

A etapa 1 verifica o que o MacBook não prova: se os motores funcionam no rig, e se o `decode-profile` abre o modelo preparado em `~/Library/Application Support/Splash/models/.selections/`.

## Approvals

| What the user approved | Date | Words of the user |
|---|---|---|
| The Metal Toolchain and the builds on the MacBook | 2027-01-01 | "Pode instalar" |
| This plan, as a text | 2027-01-01 | "Escreva o plano" |
| The design: arms, settings, rule and rig time | 2027-01-01 | "pode tocar no rig, parece que ja vai estar livre", em resposta ao cartão |
| The execution: the build of `both`, the Python packages on the MacBook, the engines on the rig, up to 4 h without the driver and the embeddings, running before `embed-anerun`, `deepseek-1214-sushi` and `muse-glimmer`, and commit, push and pull request in this repository | 2027-01-01 | as mesmas |
| Stages 2 and 3 on the same day, with up to 2 h 30 min more without the driver, counted from the new hold, and going on if `mediaanalysisd` comes back | 2027-01-01 | "Sim", na sessão do MacBook, em resposta a "Posso pedir à sessão do rig que comece agora, com até 2 h 30 min a mais sem o driver, e que continue se o `mediaanalysisd` voltar?" |
| Stage 4: `base`, `paired` and `both` on the 8 texts, 5 starts each, up to 3 h 15 min without the driver and the embeddings, going on with `mediaanalysisd` active, and commit and push in pull request 295 | 2027-01-01 | "Execute os testes com isso também", e depois "Sim", em resposta a "Posso começar agora no rig a medida de `base`, `paired` e `both`, com 5 inicializações de cada e até 3 h 15 min sem o driver?" |

**Not approved:** `sudo`, a change of slot, a pull request or a comment in the repository of Splash, another candidate, and more time on the rig than the table says.

## Execution

- **Quem executa:** uma [sessão do app do Claude na conexão SSH `macstudio`](../../AGENTS.md#long-work-on-the-rig-a-desktop-session-on-the-rig-not-a-headless-agent), no worktree `~/LocalProjects/macstudio-local-llm-splash-kernels`.
- **Condição para começar:** a nemochonk-speed-2026-12 terminou e devolveu o rig.
- **Motores no rig:** quatro cópias de `~/.local/opt/qwen38/splash-v1.9.3`, com o nome `splash-v1.9.3-<código>`, com o conteúdo de `engine/` trocado. O `release.json` de cada cópia recebe a versão `1.9.3+<código>`, e `--expect-version` recusa o motor errado. São cerca de 1,6 GB. A versão oficial não muda. [`deploy-engines.sh`](scripts/deploy-engines.sh) faz a cópia, a partir do MacBook.
- **Before the first queue:** `rig hold nemochonk-splash-kernels-2027-01` e `~/rig-drivers/embed-service.sh stop`.
- **After `rig pause --now`:** a linha interrompida roda de novo, do início. A maior perda é de cerca de 10 min.
- **`--live-text`:** não, porque a campanha mede velocidade.
- **Stop before the end when:** `base` falhar na etapa 1, a mesma linha falhar duas vezes, o swap crescer mais de 2 GB, o wired passar de 118 GB, ou o tempo chegar a 4 h.
- **After the last queue, with any result:** `rig release nemochonk-splash-kernels-2027-01`, `~/rig-drivers/embed-service.sh` e `rig load flashnext-concise`. Conferir que o driver responde.
- **Nunca alterar `~/rig-drivers/`.**

- **Etapa 1:**

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-splash-kernels-2027-01 --idle-min 0 --gap-s 10 bench/nemochonk-splash-kernels-2027-01/scripts/queue-smoke.txt
  ```

- **Etapa 2,** e depois a decisão. `decide.py gate` sai com 0 se `paired` passa, 3 se sai e 65 se faltam dados:

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-splash-kernels-2027-01 --idle-min 2 bench/nemochonk-splash-kernels-2027-01/scripts/queue-profile.txt
  ```

  ```bash
  python3 bench/nemochonk-splash-kernels-2027-01/scripts/decide.py gate
  ```

- **Etapa 3:** `queue-texts-4.txt` se `paired` passou, `queue-texts-2.txt` se saiu, com `--idle-min 2`. Depois, `decide.py texts`.

- **Etapa 4,** e depois `decide.py extra`, que escreve `results/comparison-extra.{md,json}`. `cpu-load.sh` grava o uso de CPU durante a fila. Limite de 3 h 15 min, contado do hold:

  ```bash
  python3 tools/bench/run_queue.py --campaign bench/nemochonk-splash-kernels-2027-01 --idle-min 2 bench/nemochonk-splash-kernels-2027-01/scripts/queue-texts-extra.txt
  ```

## Progress

**2027-01-01, 01:09 to 03:20: stage 1 ran, and stages 2 and 3 did not start.**

- **Etapa 1:** os quatro motores passam no teste de correção, com e sem `MTL_SHADER_VALIDATION=1`. Os quatro carregam o modelo e respondem a 32K sem erro. O `decode-profile` abre o modelo: `output digest 5e69d20315678106`, 2,62 tokens por ciclo e 8,30 ms por token, com 2.048 tokens de contexto e 8 ciclos. Nada disso é uma medida de velocidade.
- **Por que parou:** o processo `mediaanalysisd` do macOS usou de 180% a 400% de CPU na maior parte do tempo, e a CPU não ficou livre por um minuto inteiro. A espera foi de 01:15 a 03:20, e não só os 45 minutos previstos, porque a pergunta ao usuário ficou sem resposta. Às 02:01 ele ocupava só os núcleos de eficiência (93%; os de desempenho, 1%), com 0,7 W e sem usar a GPU.
- **Por que não seguir assim mesmo:** a nemochonk-speed-2026-12, que tem os 98,0 tok/s de referência, rodou com 1% de CPU.
- **Custos por número de linhas:** `base` não mediu os seus. Ela reutilizou os que a versão oficial 1.9.3, com o mesmo código, mediu em 31/12. Os de `floor`, medidos nesta campanha, ficam até 2% abaixo deles.
- **Para continuar:** `rig hold`, a etapa 2 e a etapa 3. A etapa 1 não precisa rodar de novo.

**2027-01-01, 13:11: stages 2 and 3 start, after the approval above.** O `mediaanalysisd` está parado. [`cpu-load.sh`](scripts/cpu-load.sh) grava o uso de CPU dele e do processo mais ocupado em `results/cpu-load.jsonl`, a cada 20 s.

**2027-01-01, 13:14 to 14:32: stages 2 and 3 ran, with no failed line.** A etapa 2 levou 16 minutos, com os 64 ciclos previstos. `paired` saiu (1,015× do tempo por ciclo), e a etapa 3 rodou com `base` e `floor`. O veredito é `keep the release`: [summary.md](results/summary.md). O driver voltou às 14:33.

**2027-01-01, 16:11 to 18:46: stage 4 ran, with no failed line.** Os 15 starts rodaram das 16:14 às 18:45, em 2 h 35 min sem o driver. `paired` escreve 1,051× mais rápido (1,041 a 1,060 sobre textos; 1,033 a 1,069 sobre starts): `propose the build`. `both` fica em 0,986×: `no gain`.

- **Por que o filtro da etapa 2 errou:** ele mediu só ciclos de 4 e 8 linhas. Na tabela de custos do Splash, a mudança ganha com 1 e 2 linhas. Uma próxima campanha com esse filtro deve medir também 1 e 2 linhas.
- **Carga:** o `mediaanalysisd` atingiu o start 5 de `paired` e o start 7 de `base`. Sem os dois, a razão é 1,042 (1,026 a 1,058).
- **Devolução:** o driver voltou às 18:46, na segunda tentativa. Na primeira, o launcher viu o texto `splash serve` na linha de comando da própria sessão e recusou iniciar.

## Tasks

- [x] **1. MacBook:** compilar `both`, rodar os mesmos testes nele e gerar o arquivo `--chat-tokens`
- [x] **2. Scripts:** `run-arm.sh`, o script do `decode-profile`, as filas e `decide.py`, com testes, sem o rig
- [x] **3. `campaign.py ready`** e a sessão no rig
- [x] **4. Etapas 1, 2 e 3**
- [x] **5. `results/summary.md`**, fechamento e `rig save`
- [x] **6. Etapa 4,** o resumo com os dois vereditos e o novo fechamento
