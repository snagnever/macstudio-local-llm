# NemoChonk-Nano 95B-A7B no oMLX 0.8.8: resumo (2026-12-22/23)

## Conclusão

- **O `ncx` é candidato a segundo modelo, não a driver.** Ele passa em sete regras e falha só em "Velocidade". O `T_turno` é 1,278 × o do `t8k` a 128K e 1,416 × a 256K.
- **A qualidade empata com a do driver.** O `ncx` acerta 235 de 264 e o `t8k` 236. O `nch` acerta 236.
- **O effort `high` (`nch`) é o ajuste melhor.** Ele dá a mesma nota com 0,41 × os tokens de thinking e 0,41 × o tempo de geração do `ncx`. Contra o `t8k`, ele gasta 0,70 × o thinking (IC 95% 0,51–0,94) e 0,81 × o tempo de geração.
- **O modelo cabe com folga.** O wired no pico é 71,4 GB a 256K, contra 81,2 GB do `t8k`. O swap não muda em nenhuma fase.
- **O driver Flash-Next (`t8k`, Splash 1.8.2) continua.** O `t8k` é o Swift 1.5 `IQ4_XS` com a tabela n-gram `Q8_0`, um ajuste com menos thinking, e não o Flash-Next base.

Braços: `ncx` é o pack `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` (revisão `a4c320e9`) no oMLX 0.8.8, contexto 262144, effort `xhigh` (o oMLX converte em `max`), Lightning MTP ligada, uma requisição por vez. `nch` muda só o effort para `high`. `t8k` é o driver, medido em [flashnext-ngram-q8-2026-12](../../flashnext-ngram-q8-2026-12/results/summary.md), e não roda de novo.

## Regras: `ncx` contra `t8k`

| regra | condição | `t8k` (Swift 1.5, `xhigh`) | `ncx` (`max`) | veredito |
|---|---|---:|---:|---|
| Carga | sobe a 262144, agulha, cache, tool call, MTP no log | — | 8 itens passam, 2 sem conferência direta | passa |
| Memória: pico de wired | ≤ 110 GB | 81,2 GB | 71,4 GB | passa |
| Memória: swap Δ | ≤ 0,5 GB | 0,0 GB | 0,0 GB | passa |
| Velocidade: `T_turno` a 128K | ≤ 5,8 s | 5,8 s | 7,41 s (1,278) | falha |
| Velocidade: `T_turno` a 256K | ≤ 5,9 s | 5,9 s | 8,35 s (1,416) | falha |
| Tool calls | ≥ 19/20, sem turno só de thinking | 20/20 | 20/20, 0 turnos | passa |
| Contexto longo, 128K e 256K | 16/16 | 16/16 | 16/16 | passa |
| Qualidade: GPQA | no máximo 3 a menos | 43/50 | 45/50 | passa |
| Qualidade: LiveCodeBench | no máximo 3 a menos | 48/50 | 47/50 | passa |
| Qualidade: HumanEval | no máximo 3 a menos | 145/164 | 143/164 | passa |
| Qualidade: total | no máximo 5 a menos | 236/264 | 235/264 | passa |
| HumanEval com os imports do prompt, fora da regra | — | 159/164 | 159/164 | — |
| Idioma | ≤ 1/30 com vazamento | — | 0/30 | passa |
| Claude Code | tarefas `a` e `b` feitas | — | 59,7 s e 53,6 s | passa |

## Velocidade

| contexto | `T_turno` `ncx` | `T_turno` `t8k` | cold TTFT `ncx` | cold TTFT `t8k` | razão cold TTFT | decode quente `ncx` | decode `t8k` | prefill frio `ncx` |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 32768 | 6,60 s | sem medida | 28,2 s | sem medida | | 96,1 tok/s | sem medida | 965 tok/s |
| 131072 | 7,41 s | 5,8 s | 136,0 s | 158,1 s | 0,860 | 88,0 tok/s | 119,3 tok/s | 923 tok/s |
| 262144 | 8,35 s | 5,9 s | 294,4 s | 332,2 s | 0,886 | 80,6 tok/s | 126,3 tok/s | 872 tok/s |

O `ncx` perde no decode e ganha no cold TTFT. O cache de prefixo reusa de 0,94 a 0,996 do prompt em `append` e `tool_turn`. Detalhes em [etapa2-velocidade.md](etapa2-velocidade.md).

## Custo do effort: `nch` contra `ncx`

| medida | `ncx` (`max`) | `nch` (`high`) | razão `nch`/`ncx` |
|---|---:|---:|---:|
| GPQA | 45/50 | 44/50 | |
| LiveCodeBench | 47/50 | 47/50 | |
| HumanEval, estrita / com imports | 143 / 159 | 145 / 157 | |
| Total (estrita) | 235/264 | 236/264 | |
| Tokens de thinking na bateria | 1.656.243 | 671.601 | 0,405 |
| Tempo de geração da bateria | 311 min | 129 min | 0,415 |
| Tempo da fila da bateria | 354 min | 172 min | 0,486 |
| Respostas com `finish_reason: length` | 2 | 0 | |
| Tool calls | 20/20 | 20/20 | |

Em tempo de geração, o `t8k` leva 160 min, o `nch` 129 min e o `ncx` 311 min. A fila soma cerca de 40 min de intervalos nos três braços.

**Correção de 2026-12-23:** a primeira versão comparava o tempo da fila do `ncx` e do `nch` (354 e 172 min) com o tempo de geração do `t8k` (160 min). Os dois tempos não são comparáveis.

## Comparação questão a questão

| par | só o primeiro acerta | só o segundo acerta | p de McNemar | razão de thinking (IC 95%) |
|---|---:|---:|---:|---:|
| `ncx` contra `t8k` | 5 | 6 | 1,00 | 1,72 (1,29–2,29) |
| `nch` contra `t8k` | 10 | 10 | 1,00 | 0,70 (0,51–0,94) |
| `nch` contra `ncx` | 7 | 6 | 1,00 | 0,41 (0,36–0,45) |

## Não conferido

- **Sampling forçado.** O servidor não repete a saída com `seed` fixo, então o teste do smoke não conclui. A evidência é o `model_settings.json` do boot, com `force_sampling: true`, `temperature 1.0`, `top_p 1.0` e `min_p 0.005`.
- **Effort `max` no log.** O log não cita o effort. A evidência indireta é a razão de thinking: o `ncx` gasta 2,47 × os tokens de thinking do `nch`.

## Limites do teste

- O controle é de outro dia e de outro runtime (Splash 1.8.2). As razões de `T_turno` ficam acima da margem de 5% do plano.
- Uma resposta por questão, com temperatura 1.0. Diferenças de 1 a 3 questões em 264 não são conclusão.
- Uma requisição por vez. As jundot/omlx#6613 e #6617 seguem abertas, e os subagentes do Claude Code ficam fora.
- O `nch` não tem medida de `T_turno`, de contexto longo nem de Claude Code.
- A sonda de velocidade usa effort `xhigh`. O cenário `middle_mutation` terminou só com thinking a 32K e a 128K (4096 tokens), fora dos gates.

## Eventos

- A primeira partida da fila falhou em 0 s: o `run-candidate.sh` ainda apontava para a revisão curta antiga do pack. Corrigido no commit `371304481`.
- O `decide.py` esperava 16 perguntas de contexto longo por faixa. A sonda tem 8 por faixa. Corrigido no commit `b1e30d2ba`.
- O `attach_mtp.py` falha com `FileNotFoundError` depois das fases sem arquivo de velocidade. O erro não afeta as medidas.
- As jundot/omlx#6638 e #6895 não apareceram. O oMLX não ficou ligado entre as filas.

## Próximos passos possíveis

- Medir o `nch` na velocidade e no Claude Code, porque ele é o ajuste de uso.
- Repetir com o oMLX depois do jundot/omlx#6834 (decode +9% relatado com `min_p`). Esse ganho não fecha a diferença: 88,0 tok/s viram 95,9, contra 119,3.
- Repetir no Splash se o incoai/splash#1312 entrar.
- Matriz de harnesses e Terminal-Bench, que o plano deixa para outra campanha.

## Stack completa

**[NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview)** (Mistral): 95,2B de parâmetros, 6,7B ativos · MoE, 512 experts, 10 + 1 compartilhado ativos por token · 40 camadas · contexto nativo de 1M · Mistral 5 Ecosystem Open-Weight

- Base: `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e` · MLX oQ4e: experts em MXFP4, tronco em 8 bits · Lightning MTP, a cabeça do pack; 58,4 GB em disco · na memória 55,6 GB (oMLX 0.8.8). **NemoChonk-Nano, effort max (`ncx`)**: oMLX 0.8.8, effort `max`; **NemoChonk-Nano, effort high (`nch`)**: oMLX 0.8.8, effort `high`.

**[Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next)** (Qwen): 125B de parâmetros, 6B ativos, mais 51B de tabela n-gram e 4B de MTP · MoE, 512 experts, 10 + 1 compartilhado ativos por token · 48 camadas · contexto nativo de 262K · Qwen Community 1.0

- Fine-tune Swift 1.5: `ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF` @ `0142554` · GGUF `IQ4_XS`, tabela n-gram `Q8_0` (pack local) · DFlash2; 123,3 GB em disco (54,4 GB são a tabela n-gram) · na memória 71,6 GB (Splash 1.8.2). **Flash-Next Swift 1.5, driver e controle (`t8k`)**: Splash 1.8.2, effort `xhigh`.

**Tamanho:** o disco é a soma dos arquivos de pesos, sem um draft separado e sem o projetor de visão. A memória é o aumento da memória wired desde antes do início do servidor até o fim da carga, antes do primeiro prompt. Ela inclui o draft e os buffers do engine, e não inclui a conversa nem uma tabela n-gram lida do SSD. **Drafts DFlash2:** `incoai/Qwen3.8-Flash-Next-DFlash2` @ `a22a174`. **Sampling:** NemoChonk: temperature 1.0, top_p 1.0, min_p 0.005. Driver: temperature 1.0, top_p 0.95, top_k 20. **Agentes e ferramentas:** Claude Code 2.1.353 nas tarefas a e b. A versão é a do binário instalado, lida depois do run. **Máquina:** Mac Studio M4 Max, 40 núcleos de GPU, 128 GB. **Nota:** As sondas enviam `xhigh`, e o oMLX 0.8.7 ou mais novo converte esse valor em `max` neste modelo. O ambiente do oMLX tem mlx 0.32.5, mlx-lm 0.32.3.dev8 e mlx-vlm 0.8.1.
