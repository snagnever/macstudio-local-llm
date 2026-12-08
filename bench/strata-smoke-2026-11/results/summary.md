# Strata 0.2.13 contra Splash 1.6.1 no M4 Max — resumo do smoke (2026-11-14)

**Veredito: o Strata fica fora.** Com o mesmo GGUF, o Strata decodifica a ~61 tok/s, e o Splash a 105–108 tok/s. O prefill frio do Strata leva 20% mais tempo. A 128K, o warm TTFT do `tool_turn` passa de 2 s. As três medidas falham a regra do [plano](../plan.md). Os gates passam nos dois braços.

**Procedência.** Medido no rig (Mac Studio M4 Max 128 GB, macOS 26.6.2) em 14/11, 12:07 a 13:51, pela fila [`run-queue.sh`](../scripts/run-queue.sh). Ordem ABBA `s6 k6h k6h s6 s6 k6h` por banda, 3 reps por braço. A tabela do `decide.py` está em [`decide.md`](decide.md). Os JSONL estão nesta pasta.

## Resultado

Medianas das 3 reps. O decode é a mediana de todos os cenários de cada banda. O hit é o do `tool_turn`.

| braço | banda | cold TTFT | decode | `identical` TTFT | `append` TTFT | `tool_turn` TTFT | hit | T_turno |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `k6h` Splash | 32K | 33.6 s | 105.4 tok/s | 0.05 s | 1.42 s | 1.46 s | 0.96 | 6.3 s |
| `s6` Strata | 32K | 40.1 s | 61.2 tok/s | 0.08 s | 1.83 s | 1.87 s | 0.96 | 10.2 s |
| `k6h` Splash | 128K | 162.2 s | 108.2 tok/s | 0.09 s | 1.49 s | 1.54 s | 0.99 | 6.3 s |
| `s6` Strata | 128K | 194.1 s | 60.9 tok/s | 0.16 s | 2.11 s | 2.17 s | 0.99 | 10.6 s |

| medida | 32K | 128K | regra para uma campanha |
|---|---:|---:|---|
| decode `s6` / `k6h` | 0.58 | 0.56 | ≥ 1.10 numa banda |
| cold TTFT `s6` / `k6h` | 1.19 | 1.20 | ≤ 0.90 numa banda |
| `tool_turn` TTFT do `s6` | 1.87 s | 2.17 s | < 2 s |
| T_turno `s6` / `k6h` | 1.62 | 1.68 | — |

**Gates.** Zero erros HTTP e needles 13/13 nos dois braços, nas duas bandas. Pico wired de 74 a 76 GB, swap Δ 0.

**Dispersão.** O cold TTFT varia menos de 0.05 s entre reps nos dois braços. O decode por cenário do `s6` fica entre 57 e 64 tok/s. O do `k6h` fica entre 98 e 141 tok/s.

## Observações

- **O Strata reusa o cache de conversa.** O `identical` responde em 80 ms a 32K e 160 ms a 128K, com hit 1.00. O README do Splash declara 212× de vantagem no replay de 32K num M5 Pro. Aqui a razão é 1.6× no `identical` e 1.3× a 1.4× no `tool_turn`. A [#4730](https://github.com/Niko1221/Strata/issues/4730) não aparece nesta build.
- **O `middle_mutation` do Strata reusa parte do prefixo.** A 128K ele leva 170.7 s com hit 0.13, contra 194.1 s do cold. O Splash leva 162.3 s com hit 0. Mesmo assim o Splash termina antes.
- **O Strata usa o DFlash2.** Os 6 boots do `s6` escrevem `drafting: DFlash2 alone (--draft dflash2, --draft-conf 0.7)`, apesar do `--spec 2 --mtp` do config. O Strata não registra a taxa de aceitação, então o smoke não explica a diferença de decode.
- **A diferença no M4 Max é maior que a do README do Splash.** No M5 Pro com Q2_0, o README dá 1.3× de decode e 1.3× de prefill. Aqui o Splash faz 1.7× a 1.8× de decode e 1.2× de prefill.

## Limites

- Uma build (0.2.13 `d2f0964`), um pack (`UD-IQ4_XS` V3.1) e o drafting padrão do Strata. O smoke não testou o MTP com `--spec 2` sem o DFlash2, nem outros packs.
- `--repeat 1` por boot e 3 boots por braço. A diferença de decode (~40%) é muito maior que a dispersão.
- O `s6` conta os tokens com o tokenizer HF do pack `IQDIR`, porque o Strata não tem o `/tokenize`. O hash da fixture é igual ao do `k6h`.
- Fora do escopo: qualidade, concorrência, Claude Code, 256K e imagens.

## Estado do rig

- O Splash do usuário voltou à porta 8585 às 14:03 (Swift 1.5 `IQ4_XS`, contexto 256K).
- O Strata ocupa 68 GB em `~/.local/share/strata` (repack, MTP e DFlash2), além do checkout em `~/.local/opt/qwen38/strata-v0.2.13`. Nada foi apagado.
