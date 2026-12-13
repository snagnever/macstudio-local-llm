# Etapa L — LoRA de idioma (llama.cpp) e as 4 tarefas `stunt-car` do SVGBench

Fila de 11/12, 00:27 a 01:08. Linhas: `download` rc 0, `lora-chosen` rc 69, `svgbench-stunt-chosen` rc 0 e `svgbench-stunt-k2` rc 0.

## LoRA de idioma no llama.cpp: não rodou

O `run-lora.sh q6h` subiu o llama.cpp b11609, que parou no carregamento:

```
error loading model vocabulary: unknown pre-tokenizer type: 'qwen4'
```

O b11609 é de 14/10 e conhece a arquitetura `qwen4exp`, mas não o tokenizer do Qwen4. O suporte ao Qwen4 entrou no llama.cpp em 03/12 (PR #33626), e o primeiro build que carrega o GGUF é o b12969. Antes da fila, eu conferi só a arquitetura, não o tokenizer.

**O que mudou:** a Splash 1.8.1 (12/12) aplica um adaptador PEFT com `--lora DIR`, no `lm_head` inclusive. O adaptador do LPFchan tem a pasta `peft/`, que altera só o `lm_head`. Com a aprovação do usuário, a Etapa M instalou a 1.8.1 e testa o LoRA lá, com e sem o adaptador, no mesmo runtime. Ver `etapa-m.md`.

## As 4 tarefas `stunt-car` do SVGBench

A Etapa D pediu o slug `stunt-car-fire-ring`, que não casa com nenhuma pergunta. Esta etapa rodou as 4 tarefas com o slug `stunt-car` (pergunta 6, "a stunt car jumping through a circle of fire") no Flash-Next e no Qwen4 Q6, como na Etapa D: OpenCode, perfil `agente`, servidor de 262144.

Os pares cegos ficam num conjunto à parte, `results/specialist/pairs-stunt/` (chave em `logs/pairs-key-stunt.json`, semente 1213), para não renumerar os 36 pares da Etapa D. Um subagente Opus julgou os 4 pares às cegas, com as mesmas regras do SVGBench da Etapa D. O commit `a2dd7feb` gravou os vereditos antes da leitura da chave.

| par | tarefa | requisitos A / B (de 8) | veredito | vencedor |
|---|---|---|---|---|
| 01 | `stunt-car` | 2 / 2 | B (pela imagem) | Flash-Next |
| 02 | `stunt-car-animated` | 5 / 3 | A | Flash-Next |
| 03 | `stunt-car-v2` | 3 / 4 | B | Qwen4 Q6 |
| 04 | `stunt-car-v3` | 2 / 5 | B | Flash-Next |

- **Requisitos:** Flash-Next 15/32, Qwen4 Q6 11/32.
- Nenhum lado pôs o carro na metade do anel, as rodas traseiras saindo da rampa ou as faíscas laranja.
- Só o lado A do par 02 é animado: o carro sai da rampa, passa pelo anel e pousa.

### SVGBench completo (25 perguntas, Etapas D e L)

| braço | requisitos cumpridos | taxa | pares vencidos |
|---|---:|---:|---|
| Flash-Next | 121/221 | 0.548 | 16 |
| Qwen4 Q6 | 106/221 | 0.480 | 8 (e 1 empate) |

As 4 tarefas novas reforçam o resultado da Etapa D: em SVG, o Flash-Next vence. A regra "ganha na categoria" de animação já falhava sem elas.
