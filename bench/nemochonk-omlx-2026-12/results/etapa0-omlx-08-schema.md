# Etapa 0: schema do oMLX 0.8.8

Fonte: `omlx/model_settings.py`, `omlx/settings.py`, `omlx/cli.py` e `omlx/server.py` na tag `v0.8.8` do `jundot/omlx`, lidos em 22/12/2026. Nada rodou no rig.

| item | valor na 0.8.8 |
|---|---|
| `SETTINGS_VERSION` de `model_settings.json` | `4` (as linhas 0.6 e 0.7 usam `1`) |
| `SETTINGS_VERSION` de `settings.json` | `"1.0"`, igual ao que o `omlx_config.py` já grava |
| formato de `model_settings.json` | `{"version": 4, "models": {"<id do modelo>": {...}}}`, igual ao das linhas antigas |
| chaves por modelo | `mtp_enabled`, `skip_vision_encoder`, `max_context_window`, `temperature`, `top_p`, `min_p`, `force_sampling`; todas existem com esses nomes |
| inferência sem API key | `auth.skip_api_key_verification` em `settings.json`; o `omlx_config.py --skip-auth` já grava essa chave |
| flags do `serve` | `--host`, `--port`, `--headless`, `--no-hf-cache` (`--hf-cache` com `BooleanOptionalAction`), `--max-concurrent-requests`, `--memory-guard {off,safe,balanced,aggressive}`, `--paged-ssd-cache-max-size`, `--base-path`; todas existem |

## Comportamento conferido no código

- **Versão diferente no arquivo:** o `ModelSettingsManager` só registra um aviso e lê o arquivo. Um arquivo com `version` menor que 4 perde os valores de DFlash gravados pela UI. Por isso o gerador grava `4` para a linha 0.8.
- **Chave desconhecida:** `ModelSettings.from_dict` descarta em silêncio toda chave que não é campo da classe. Um nome errado não gera erro; o smoke confere o efeito de cada chave.
- **`force_sampling`:** com `force_sampling: true`, o `get_sampling_params` ignora `temperature`, `top_p` e `top_k` da requisição. Ele usa o valor do modelo e, se o modelo não define a chave, o valor global. O `top_k` global padrão é `0`, então o `top_k 20` das sondas não entra.

## O que não foi conferido

- O `min_p` e as penalidades no modo forçado; só li o trecho de `temperature`, `top_p` e `top_k`.
- Se o `skip_api_key_verification` é necessário em `127.0.0.1` quando não existe API key. Os braços novos gravam a chave de qualquer modo.
- Nenhuma chave foi testada contra um servidor real. O smoke (Task 3) faz isso.
