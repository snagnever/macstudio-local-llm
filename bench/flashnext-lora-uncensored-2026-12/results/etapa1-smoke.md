# Etapa 1 — smoke a 32K

## `h8k` (2026-12-21): passa na regra "Carga"

**Primeira tentativa (20:52, `rc=69`):** o Splash 1.8.2 recusa o `adapter_config.json` original.

```
Error · LoRA adapter config peft_type must be a string
```

**Correção (Task 2b, Step 6):** a pasta `logs/lora-heretic-v2/peft-splash/` é uma cópia com três campos a mais. Os
pesos são os mesmos (SHA-256 `dcda2efe…ca17e`) e a pasta original não mudou.

```diff
 {
+ "peft_type": "LORA",
+ "bias": "none",
+ "base_model_name_or_path": "Qwen/Qwen3.8-Flash-Next",
  "r": 1,
```

- SHA-256 do config novo: `c27a8c6f56da3bdbe3184400bf888d30194ff9f1304339a874d047ca75eb69b9`.
- O erro só cita `peft_type`. Os outros dois campos são os que o plano lista; não medi se o Splash os exige.
- O `run-arm.sh` usa `peft-splash/` como padrão do `h8k` desde aqui.

**Segunda tentativa (21:03, `rc=0`):** o Splash carrega o adaptador.

| medida | `h8k` | `t8k` (17/12, outra campanha) |
|---|---:|---:|
| needles | 5/5 | 5/5 |
| cold TTFT | 32,5 s | 32,5 s |
| decode no `cold` | 128,6 tok/s | 120,4 tok/s |
| pico de wired | 76,8 GB | 76,5 GB |
| swap Δ | 0,0 GB | 0,0 GB |

O log do Splash não cita o LoRA quando ele carrega. A sonda de recusa mostra se a edição tem efeito.
