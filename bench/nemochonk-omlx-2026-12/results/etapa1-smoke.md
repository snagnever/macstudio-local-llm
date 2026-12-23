# Etapa 1: smoke do `ncx` a 262144

Data: 22/12/2026. Arquivo de dados: [`smoke-ncx.json`](smoke-ncx.json). O smoke rodou como a linha `a-smoke-ncx` da
fila, com o driver da porta 8585 parado e o Docker Desktop fechado.

## Resultado

A regra "Carga" passa: `decide.py load ncx` devolve `{"pass": true, "failed": [], "unverified": ["effort_max",
"sampling_forced"]}`.

| # | item | resultado |
|---|---|---|
| 1 | `GET /health` devolve `healthy`, sem API key | passa |
| 2 | `max_context_window` é 262144; `reasoning_levels` é `["low", "high", "max"]` | passa |
| 3 | agulha a 32K (26 508 tokens de prompt): resposta `amber-7391`; o `usage` tem `cached_tokens` | passa |
| 4a | o `server.log` tem linhas `MTP[` | passa, 6 linhas, aceitação de 62,7% a 82,1% |
| 4b | o sampling do servidor vence o da requisição (`sampling_forced`) | não conferido |
| 4c | o log cita o effort `max` (`effort_max`) | não conferido |
| 5 | `tool_choice: "required"` devolve uma tool call com JSON válido | passa, `read_file {"path": "README.md"}` |
| 6 | a segunda requisição com o mesmo prefixo reusa o cache | passa, 24 576 de 26 505 tokens (0,927) |

O `config.json` do pack tem `model_type` `mistral_large5`. O campo de thinking no stream é `reasoning_content`.

## Medidas do smoke

Uma amostra por medida. Elas não entram nas regras.

| medida | valor |
|---|---:|
| tempo da linha, com boot e parada do servidor | 211 s |
| carga do modelo (`model_load_duration`) | 16,6 s |
| prefill frio de 26 508 tokens | 30,1 s, 880 tok/s |
| TTFT do follow-up com cache | 2,44 s |
| decode em 3 respostas de 79 tokens, effort `low` | 85 a 92 tok/s |
| wired no pico (guard da fila) | 63,71 GB |
| swap | 512 MB, sem mudança |

## Itens não conferidos

- **`sampling_forced`.** O teste envia uma requisição com o sampling das sondas e duas sem sampling, todas com
  `seed 7`. As duas respostas sem sampling diferem entre si. O servidor não repete a saída com `seed` fixo, então a
  comparação não conclui nada. A evidência indireta é o `model_settings.json` do boot: a chave do modelo é igual ao id
  servido e tem `force_sampling: true`, `temperature 1.0`, `top_p 1.0` e `min_p 0.005`. A leitura do código na
  [etapa 0](etapa0-omlx-08-schema.md) diz que essa chave faz o servidor ignorar `temperature`, `top_p` e `top_k` da
  requisição. O log não tem a linha `Sampling params`, que só sai no nível `debug`.
- **`effort_max`.** O `server.log` no nível padrão não cita o effort de nenhuma requisição. As três requisições do item
  4 usam `low`. A fase `b` envia `xhigh`; a contagem de tokens de thinking do `ncx` contra a do `nch` (effort `high`)
  é a conferência possível.

## Eventos

- **Primeira partida da fila, 21:58.** O smoke saiu com o código 66 em 0 s, antes de subir o servidor. O
  `run-candidate.sh` ainda procurava a pasta da revisão `764746f` do pack. O commit `371304481` corrige a linha. A
  fila religou o driver do usuário às 22:10:53. Os logs dessa partida estão em `logs/attempt1/`.
- **Segunda partida, 22:11.** O smoke rodou de 22:21:09 a 22:24:40.
- O `/health` lista 5 modelos na pasta de modelos e `Dankpaws-Swift1.5-...` como `default_model`. Só o pack do
  NemoChonk carregou.
