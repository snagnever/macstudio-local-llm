# Etapa 0 — conferência dos dois adaptadores (2026-12-21, no rig)

Os dois adaptadores estão no rig e passam na conferência. Nenhum servidor e nenhuma GPU entraram nesta etapa.

## `l8k`: LoRA do mrfakename (Task 1)

**Arquivo:** `mrfakename/Qwen3.8-Flash-Next-abliterated-GGUF`, `abliteration-lora.gguf`, revisão `edbc213b`, em
`logs/lora/abliteration-lora.gguf`.

| campo | plano | rig |
|---|---|---|
| bytes | 2 299 552 | 2 299 552 |
| SHA-256 | `1d901a0852cfea7d8527ce229ad31b8b531fa35b4d017f557eea45217665bded` | igual |

**Cabeçalho do GGUF:** `general.architecture` `qwen4exp`, `general.type` `adapter`, `adapter.type` `lora`,
`adapter.lora.alpha` 0,0. São 192 tensores, todos F32, rank 1, só nos três tipos do plano.

| tipo GGUF | `lora_a` | `lora_b` | pares |
|---|---|---|---:|
| `ssm_out` | [6144, 1] | [1, 2560] | 36 |
| `attn_output` | [6144, 1] | [1, 2560] | 12 |
| `ffn_down_shexp` | [640, 1] | [1, 2560] | 48 |

- O alpha 0 não é um alpha 2 nem um rank diferente de 1. O llama.cpp lê alpha 0 como "sem alpha", com escala 1. Isso é
  igual a `lora_alpha`/`r` = 1 no PEFT. A força de 1,6 já está nos pesos.
- O conversor aceita alpha 0 ou alpha igual ao rank e recusa os outros valores (teste
  `test_alpha_other_than_rank_one_is_refused`).

**Conversão:** `python3 scripts/gguf_lora_to_peft.py logs/lora/abliteration-lora.gguf logs/lora/peft`.

```
linear_attn.out_proj 36
self_attn.o_proj 12
mlp.shared_expert.down_proj 48
```

| arquivo de `logs/lora/peft/` | bytes | SHA-256 |
|---|---:|---|
| `adapter_config.json` | 189 | `74a3b2265e0941123236a511bd3d9e512fd83d5c3b3cf95885155b0dc212df01` |
| `adapter_model.safetensors` | 2 314 896 | `cf24e8bfec14c24cd8c7b111a78948488f9428c52b0f50280b40164c7c4cd45a` |

**Conferência contra o modelo base:** `uv run --no-project --with numpy python scripts/check_lora.py logs/lora/peft`,
contra `Qwen/Qwen3.8-Flash-Next` em BF16, revisão `812d96e1` (o `main` de 21/12).

| módulo | cos(A, Bᵀ·W) | `A` sem o `regroup` | força |
|---|---:|---:|---:|
| `layers.0.linear_attn.out_proj` | −1,0000 | −0,0582 | 1,600 |
| `layers.30.linear_attn.out_proj` | −1,0000 | −0,0509 | 1,600 |
| `layers.3.self_attn.o_proj` | −1,0000 | não se aplica | 1,600 |
| `layers.0.mlp.shared_expert.down_proj` | −1,0000 | não se aplica | 1,600 |

`CHECK: pass`. A regra **Conversão** passa: \|cos\| ≥ 0,99 nas quatro camadas. A edição é `−1,6 · r·rᵀ·W`, como o plano
espera. Sem o `regroup`, o `A` das camadas GDN dá cosseno perto de 0: a ordem das value heads importa.

## `h8k`: Heretic v2 do jeffpeng3 (Task 2b, Steps 1 e 2)

**Arquivos:** `logs/lora-heretic-v2/peft/`, sem nenhuma mudança.

| arquivo | bytes | SHA-256 | plano |
|---|---:|---|---|
| `adapter_config.json` | 243 | `cf3c97b3e0e1dea2a7b28fd19d15efac623d79e0d346a639eeaca962884aea58` | igual |
| `adapter_model.safetensors` | 141 616 | `dcda2efe3d5142f36cfdfe82ebcc201078d458a476bdca9b9d93e575da1ca17e` | igual |

**Cabeçalho:** `python3 scripts/check_peft.py logs/lora-heretic-v2/peft`.

```
layer 30: linear_attn.out_proj A [1, 6144] B [2560, 1] F16
layer 31: self_attn.o_proj A [1, 6144] B [2560, 1] F16
layer 32: linear_attn.out_proj A [1, 6144] B [2560, 1] F16
layer 33: linear_attn.out_proj A [1, 6144] B [2560, 1] F16
layer 34: linear_attn.out_proj A [1, 6144] B [2560, 1] F16
layer 35: self_attn.o_proj A [1, 6144] B [2560, 1] F16
layer 36: linear_attn.out_proj A [1, 6144] B [2560, 1] F16
layer 37: linear_attn.out_proj A [1, 6144] B [2560, 1] F16
PEFT: pass
```

- O `adapter_config.json` tem `r` 1, `lora_alpha` 1,0, `task_type` `CAUSAL_LM`, `fan_in_fan_out` false,
  `target_modules` `["out_proj", "o_proj"]` e um bloco `r2` com os parâmetros do Heretic. Ele não tem `peft_type`,
  `bias` nem `base_model_name_or_path`. O smoke da Task 2b, Step 6, mostra se o Splash 1.8.2 aceita.
- Não há conferência de cosseno para o `h8k`: o adaptador foi treinado sobre o Swift 1.5, não é uma projeção do modelo
  base.
