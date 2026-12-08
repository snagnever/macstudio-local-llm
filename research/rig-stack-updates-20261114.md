# Stacks do rig: o que mudou entre 11/11 e 14/11/2026, e o Strata contra o Splash

**Nenhuma release nova toca o servidor do rig.** O Splash continua na 1.6.1, que já roda na porta 8585 desde 12/11. O mlx-serve, o MLX, o mlx-lm e o MTPLX não mudaram. As novidades são o oMLX 0.8.0rc1, o OpenCode 2.3.0 e o Claude Code 2.1.325. **O Strata não justifica uma campanha.** O [smoke de 14/11](../bench/strata-smoke-2026-11/results/summary.md) mediu os dois engines no rig com o mesmo GGUF. O Strata 0.2.13 decodifica a ~61 tok/s, contra 105–108 tok/s do Splash, e o prefill frio dele leva 20% mais tempo. O cache de conversa do Strata funciona, mas o Splash responde antes em todos os cenários.

**Procedência.** Buscas de 14/11 pela API do GitHub (`gh api`), por busca web e pelos docs do repo do Strata. A linha de base é [`rig-stack-updates-20261111.md`](rig-stack-updates-20261111.md) e a campanha [splash161](../bench/splash161-2026-11/results/summary.md). As marcas: **terceiro** = release, docs, issue ou blog; **medido-no-rig** = campanha deste repo. Só o smoke do Strata rodou no rig para esta nota.

## Resumo por stack

| Stack | Último em 11/11 | Último em 14/11 | Impacto no rig |
|---|---|---|---|
| Splash | 1.6.1 | 1.6.1; nenhum commit na `main` desde 11/11 | Nenhum |
| mlx-serve | 26.11.2 | 26.11.2 | Nenhum |
| oMLX | 0.7.3 | **0.8.0rc1** (12/11) | Prefill Accelerator: outra máquina roda as primeiras camadas do prefill |
| llama.cpp | b12284 | b12381 | Não lido em detalhe |
| MLX core e mlx-lm | 0.32.4 e 0.32.2 | sem mudança | Nenhum |
| MTPLX | 2.12.3 | sem mudança | Nenhum |
| Ollama | 0.40.16 | 0.40.17-rc0 (10/11) | Não lido |
| Claude Code | 2.1.322 | **2.1.325** (13/11) | Corrige o erro de contexto em gateways de terceiros (ver abaixo) |
| OpenCode | 2.2.7 | **2.3.0** (13/11) | Descoberta de modelo local espera 15 s; streams interrompidos mantêm o trabalho |
| Hermes | 0.23.1 | 0.23.1 (só canaries) | Nenhum |
| Strata | não acompanhado | 0.2.13 (09/11) | Ver a seção do Strata |

## Itens que tocam o rig

**Claude Code 2.1.325.** A nota diz: sessões em gateways de terceiros paravam com erro de contexto em todo turno, em vez de compactar. A correção pode tocar o Claude Code apontado para o Splash por `ANTHROPIC_BASE_URL`. A nota não conferiu se o Splash entra no caso. O 2.1.323 corrige requests sem streaming que falhavam em erros que o streaming recupera.

**OpenCode 2.3.0.** A descoberta de modelos locais espera até 15 s por request, contra 1 s antes. Isso ajuda um endpoint por Tailscale. Um stream interrompido que o provider repete não perde mais o trabalho já feito. Uma chave salva volta a entrar na descoberta de modelo local.

**oMLX 0.8.0rc1.** O Prefill Accelerator divide o prefill: um PC NVIDIA, um DGX Spark ou um segundo Mac roda as primeiras camadas de cada chunk, e o Mac decodifica e guarda o KV. Num M3 Ultra com Flash-Next oQ4e, o prefill a 64K vai de 1 370 para 2 715 tok/s com um DGX Spark [terceiro]. O rig não tem uma segunda máquina com GPU, então o recurso não se aplica.

## Strata

[Niko1221/Strata](https://github.com/Niko1221/Strata), MIT, criado em 24/09/2026, 44 mil estrelas e 1 427 issues abertas em 14/11. É um engine próprio para o Flash-Next, com kernels CUDA, HIP, SYCL e Metal. Ele também roda o Qwen3.6-35B-A3B e o DeepSeek V4.1-Flash com um engine separado. O foco é placa de 12 a 24 GB com experts no SSD ou na RAM.

### O que o Strata faz no Mac

Fonte: [`docs/MAC.md`](https://github.com/Niko1221/Strata/blob/main/docs/MAC.md) e as notas da 0.2.11 a 0.2.13 [terceiro].

- Engine Metal próprio desde a 0.1.44 (13/10). O servidor é o mesmo do PC: API OpenAI em `/v1` e API Anthropic em `/v1/messages`.
- Carrega GGUF: ISTA-DASLab GSQ-RCO (Q2_0 a IQ3_S), Unsloth UD-IQ4_XS a Q8_0, Gyro e Swift 1.5. Os GGUF da Unsloth em muitos shards precisam do repack do instalador de código-fonte.
- A tabela de n-gram (PLE) de 28.8 GB fica no SSD, como no `--ple-memory auto` do Splash 1.6.1.
- Drafting: MTP com `--spec 2` ou `--spec 3`. Desde a 0.2.12, o padrão no Mac para UD-Q4_K_XL e UD-IQ4_XS-v31 é o DFlash2, uma cópia ajustada do `incoai/Qwen3.8-Flash-Next-DFlash2`, o drafter da equipe do Splash.
- Medido só em três Macs: M5 Max 128 GB, M4 Mac mini 32 GB e M1 Max 34 GB. **Nenhum M4 Max.**
- **Contexto medido só até 32K.** O docs diz que 262K pode ser configurado, mas não foi medido.
- `--parallel N` existe. No M5 Max com IQ3_S, 4 requests somam 119–125 tok/s, e cada stream cai para 32–40 tok/s.

Issues de Metal ainda abertas: a [#4730](https://github.com/Niko1221/Strata/issues/4730) (o cache de conversa do Metal 0.1.54 nunca guarda uma conversa média) e a [#4950](https://github.com/Niko1221/Strata/issues/4950) (DeepSeek num M3 Ultra). A [#2715](https://github.com/Niko1221/Strata/issues/2715), fechada, era um crash do `--batch` no Metal com duas sequências.

### Números: Strata no M5 Max, Splash no M4 Max do rig

| Medida | Strata, M5 Max 128 GB [terceiro] | Splash 1.6.1, M4 Max 128 GB, `k2h` [medido-no-rig] |
|---|---|---|
| Pack | IQ3_S (54.8 GB) e UD-Q4_K_XL (82.6 GB) | Swift 1.5 `IQ4_XS` `0142554` |
| Decode, 1 stream | IQ3_S 94.7 tok/s; UD-Q4_K_XL 73.7 tok/s (história, MTP, 0.2.11); a 0.2.12 declara +10 a +13% | 109 a 112 tok/s a 32K–256K |
| Prefill | ~1 320 tok/s a 4K; ~1 140–1 190 a 32K (IQ3_S) | ~990 tok/s a 32K (33.1 s); ~780 tok/s a 256K (337 s) |
| Contexto medido | 32K | 1M |
| Concorrência | 4 requests: 119–125 tok/s no total | duas sessões de 256K e 20 sessões do Claude Code passam ([splash161](../bench/splash161-2026-11/results/summary.md)) |

As colunas não são comparáveis direto. O M5 Max tem aceleradores de matriz na GPU, que o M4 Max não tem, e o prefill do Strata depende deles. Os packs e os prompts também diferem.

### Comparação direta: só a do Splash

O README do Splash compara os dois com o mesmo GGUF (`ISTA-DASLab …:Q2_0`) num M5 Pro de 64 GB [terceiro, fabricante do Splash]:

| Medida | Splash | Razão Splash / Strata |
|---|---:|---:|
| Decode, prompt curto | 95 tok/s | 1.3× |
| Prefill, 32K | 1 312 tok/s | 1.3× |
| TTFT com cache, replay de 32K | 171 ms | 212× |
| Decode agregado, 4 prompts curtos | 171 tok/s | 2.4× |

O 212× é coerente com a #4730: o cache de conversa do Strata no Metal não serve um replay. Nenhuma fonte independente mediu os dois na mesma máquina.

### Faz sentido testar?

**Uma campanha completa, não.** O uso do rig é agente de código com sessões de 128K a 256K e prefix cache. Nesse uso o Strata tem três lacunas: contexto medido só até 32K, cache de conversa com bug aberto no Metal, e concorrência com queda forte por stream. O próprio Strata mede menos decode no M5 Max do que o Splash mede no M4 Max do rig.

### Smoke no rig, 14/11 [medido-no-rig]

O [smoke](../bench/strata-smoke-2026-11/results/summary.md) roda o Strata 0.2.13 (`s6`) e o Splash 1.6.1 (`k6h`) com o mesmo Unsloth `UD-IQ4_XS` V3.1, em ABBA a 32K e 128K, 3 reps por braço. Os SHA-256 do snapshot `084c631` do rig são iguais aos que o Strata fixa, então nada foi baixado. O setup e o repack levaram 12 min.

| medida | `k6h` 32K | `s6` 32K | `k6h` 128K | `s6` 128K |
|---|---:|---:|---:|---:|
| Decode | 105.4 tok/s | 61.2 tok/s | 108.2 tok/s | 60.9 tok/s |
| Cold TTFT | 33.6 s | 40.1 s | 162.2 s | 194.1 s |
| `identical` TTFT | 0.05 s | 0.08 s | 0.09 s | 0.16 s |
| `tool_turn` TTFT | 1.46 s | 1.87 s | 1.54 s | 2.17 s |

A regra do smoke pedia decode ou prefill ≥ 10% melhor e `tool_turn` < 2 s. O Strata falha as três. Gates passam: zero erros HTTP, needles 13/13, swap Δ 0.

Três pontos corrigem a seção acima:

- O Strata usa o DFlash2 no boot, apesar do `--spec 2 --mtp` do config.
- O cache de conversa do Strata serve o replay. A razão no `identical` é 1.6×, não os 212× do README do Splash. A #4730 não aparece nesta build.
- No M4 Max, a vantagem de decode do Splash é 1.7× a 1.8×, maior que o 1.3× do M5 Pro.

## O que não foi verificado

- Nenhum número do Strata em M3 Ultra. O smoke mediu o M4 Max só com o `UD-IQ4_XS` V3.1 e o DFlash2.
- Se o Strata aceita o Swift 1.5 `IQ4_XS` da UkisAI (`k2`). Os docs só citam os tamanhos GSQ-RCO do Swift.
- O texto das builds do llama.cpp b12285 a b12381 e do Ollama 0.40.17-rc0.
- Se a correção do Claude Code 2.1.325 atinge o Splash.

## Fontes

- https://github.com/Niko1221/Strata, /blob/main/docs/MAC.md, /blob/main/docs/MODELS.md, /releases/tag/v0.2.11, /releases/tag/v0.2.12, /releases/tag/v0.2.13, /issues/4730, /issues/4950, /issues/2715
- https://github.com/incoai/splash/blob/main/README.md
- https://modelfit.io/blog/strata-qwen38-flash-next-mac/
- https://github.com/jundot/omlx/releases/tag/v0.8.0rc1
- https://github.com/anthropics/claude-code/releases/tag/v2.1.323, /releases/tag/v2.1.325
- https://github.com/anomalyco/opencode/releases/tag/v2.3.0
- https://github.com/ollama/ollama/releases/tag/v0.40.17-rc0
- https://github.com/ggml-org/llama.cpp/releases/tag/b12381
