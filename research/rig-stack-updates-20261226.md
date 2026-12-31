# Stacks do rig: o que mudou entre 21/12 e 26/12/2026, e o que merece teste

**O DeepSeek-V4.1-Flash-1214 cabe no rig com o Sushi, que lê parte dos experts do SSD.** A [nota de 21/12](rig-stack-updates-20261221.md) o listou como grande demais; esta nota corrige isso. O pack de 1,75 bit ocupa 332,1 GB em disco. Nenhuma fonte mostra a velocidade num M4 Max. **O Splash 1.9.2 (25/12) substitui a 1.9.1 como candidato**, e os ganhos grandes que ele anuncia são do M5. **A bateria de qualidade do repositório está saturada**, e três benchmarks são candidatos a padrão.

Três campanhas saem desta nota, todas com status `proposed`:

| campanha | pergunta |
|---|---|
| [splash192-quick-2026-12](../bench/splash192-quick-2026-12/plan.md) | O Splash 1.9.2 mantém a velocidade do driver Flash-Next Swift 1.5? |
| [benchmark-standard-2026-12](../bench/benchmark-standard-2026-12/plan.md) | tool-eval-bench, LiveCodeBench difícil e SWE-sweep viram padrão? |
| [deepseek-1214-sushi-2026-12](../bench/deepseek-1214-sushi-2026-12/plan.md) | O DeepSeek 1214 serve como modelo sob demanda? |

**Procedência.** Buscas de 26/12 pelo sharp-search (web e Reddit), pela API do GitHub e pela API do Hugging Face. **Fabricante** é o autor do modelo ou do engine. **Terceiro** cobre issue, card de pack e Reddit. **Nenhum teste rodou no rig para esta nota.** O estado do rig foi lido no próprio Mac Studio em 26/12: macOS 26.6.2, 1,0 TB livre, `iogpu.wired_limit_mb` em 124518, Splash até a 1.8.2 e oMLX 0.8.8 e 0.8.9 instalados.

## Resumo por stack

| stack | no rig em 26/12 | último em 26/12 | impacto |
|---|---|---|---|
| Splash | 1.8.2 | [1.9.2](https://github.com/incoai/splash/releases/tag/1.9.2) (25/12) | corrige decode no M3 e M4 com `Q6_K`, `Q3_K` e `NVFP4`; cache frio uma vez; `/status` v9 |
| oMLX | 0.8.8 (slot), 0.8.9 instalado | [0.8.9](https://github.com/jundot/omlx/releases/tag/v0.8.9) (23/12) | correções do NemoChonk; a comparação com a 0.8.8 já tem campanha, no branch `bench/nemochonk-omlx089-2026-12` |
| Sushi | não instalado | 1.11.2 (21/12); 2.0.0-preview2 (25/12) | serve o DeepSeek 1214; usar a 1.11.1 |
| mlx-serve | 26.10.3 (rollback) | 26.12.6 | nada novo |
| OpenCode | não lido | 2.6.7 (22/12) | ideia `harness-updates-2026-12` do backlog |
| Pi | não lido | 1.12.0 (25/12) | ideia `harness-updates-2026-12` do backlog |

Não conferidos depois de 21/12: Claude Code, llama.cpp, MTPLX, Strata e `dsh`.

## DeepSeek-V4.1-Flash-1214

- **Modelo (fabricante).** 763B parâmetros, 16B ativos, 1M de contexto, MIT. O [card](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) dá 61,1 no Terminal-Bench 4.1 e 13,1 no SWE-sweep, em precisão cheia.
- **Engine (terceiro).** O [Sushi](https://github.com/beamivalice/sushi) mantém 96 GiB por padrão num Mac de 128 GB, ou 108 GiB com `iogpu.wired_limit_mb` ≥ 120000. O rig já tem esse valor.
- **Pesos (terceiro).** O [beamster 1.75bpw v2](https://huggingface.co/beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw) concorda com o original em 89,8% dos tokens. O [beamster 2.7bpw v2](https://huggingface.co/beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-2.7bpw) concorda em 94,6%, com 399,6 GB. O plano da campanha lista todas as opções com revisão e tamanho.
- **Velocidade (terceiro).** Num M5 Max de 128 GB, o 1.75bpw faz 42 a 57 tok/s a 128K com sampling ([#1145](https://github.com/beamivalice/sushi/issues/1145)). O rig deve ficar abaixo.
- **Versão a evitar (terceiro).** Na 1.11.2, um relato mostra o `serve` falhando em todo load ([#1388](https://github.com/beamivalice/sushi/issues/1388)).

## Splash 1.9.2

O fabricante mede prefill 43% mais rápido no Qwen4 a 128K, num M5 Max. O modo INT8 que dá parte do ganho só roda no M5. Para o rig, o que conta é a correção de decode no M4 com três formatos e o reuso de cache entre turnos. As mudanças que quebram scripts estão nas [notas da versão](https://github.com/incoai/splash/blob/1.9.2/docs/release-notes/1.9.2.md): `timings.prompt_n` sem os tokens em cache e `/status` v9.

## Benchmarks

- **[tool-eval-bench](https://github.com/SeraphimSerapis/tool-eval-bench) 3.3.0.** 112 cenários de tool call com correção fixa. Aceita o Splash. A sonda atual do repositório está em 20 de 20.
- **LiveCodeBench difícil.** 100 problemas da [release v6](https://huggingface.co/datasets/livecodebench/code_generation_lite). O driver faz 50 de 50 na amostra mista.
- **[SWE-sweep](https://github.com/facebookresearch/swe-sweep).** Achar e corrigir bugs em 100 repositórios sem dica. A melhor nota publicada é 12,9% ([site](https://swesweep.com/), [artigo](https://arxiv.org/abs/2611.35250)). A licença atual cobre só a revisão do artigo.
- **Para depois.** O [Terminal-Bench Science 0.1](https://huggingface.co/datasets/harborframework/terminal-bench-science) tem o dataset oficial ainda privado.

## Outro modelo novo

**Hy4.1-Flash** (Tencent, 22/12, 220B). O Sushi 2.0.0-preview2 traz um [pack de 2,25 bits](https://huggingface.co/beamster/Hy4.1-Flash-Sushi-STQ-2.25bpw) de 112,6 GB em disco (corrigido em 31/12: 104,8 era o valor em GiB). Um [guia](https://llmcheck.net/blog/hy4-1-flash-mac/) mede 28,9 tok/s com o GGUF `IQ3_XXS` num M5 Max. Fica sem campanha até o Sushi 2.0 estável.

## O que não foi verificado

- Velocidade do DeepSeek 1214, do Splash 1.9.2 ou do Hy4.1-Flash num M4 Max.
- Se o #1388 tem correção no código do Sushi. O relato foi fechado sem uma correção citada.
- Se os containers do SWE-sweep constroem em ARM.
