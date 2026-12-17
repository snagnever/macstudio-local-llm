# Troca do driver para o `t8k` no Splash 1.8.2 (2026-12-17)

**A troca passa em toda a verificação, e nenhuma medida de velocidade piora contra o driver antigo.** O usuário decidiu
pela troca em 2026-12-17. O driver antigo era o Splash 1.7.8 com o pack `IQ4_XS` da ukisai (tabela `IQ4_NL`).

## Configuração no ar

```text
splash-v1.8.2/bin/splash serve --model rig-local/Swift-1.5-Qwen3.8-Flash-Next-GGUF-ngramQ8:IQ4_XS --host 0.0.0.0 --port 8585
  --max-context 262144 --revision 0142554c963a8653912c0c8283f05f13f63653f3 --idle-release off --language-only --no-webui
  --offline --verify-rows auto --served-model-name ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS
```

- O pack tem 123,28 GB em 3 shards. A tabela `Q8_0` tem 54.400.261.120 bytes (51.880 MiB) e fica no SSD.
- `--served-model-name` é a única flag nova. O Splash responde 404 a um id desconhecido, e os clientes já
  configurados usam o id antigo. O `/v1/models` lista os dois ids, e as respostas trazem o id novo.
- O esforço padrão continua `xhigh`, lido em `/v1/models`. A campanha passou o esforço e a amostragem por flag; o driver
  usa os padrões do Splash, como antes.
- `iogpu.wired_limit_mb` estava em 124518 durante a verificação. O `t8k` não precisa dele, mas o driver não foi testado com 0.

## Verificação

| item | resultado |
|---|---|
| Requisições ativas antes da parada | 0 ativas, 0 em espera |
| Tempo do início até o `/health` responder | 18 s |
| Conta curta (`17*23`), com o id novo e com o antigo | 391 nos dois |
| Tool call e segundo turno com o resultado | correta; 384 de 433 tokens vieram do cache |
| Rota `/v1/messages` (Anthropic), com thinking | responde |
| Needles, 128K e 256K (3 posições por pedido) | 20 de 20 pedidos corretos, 0 erros |
| Cache em `append` e `tool_turn` | 0,991 a 128K e 0,996 a 256K, no mínimo |
| Swap | 808,62 MB do início ao fim |
| Tabela n-gram | 0 erros de leitura, 0 descartes |

## Comparação com os números antigos

O driver novo tem um boot, com 1 prompt frio e 9 turnos quentes por contexto. Não há controle do mesmo dia. A versão e a tabela
mudaram juntas, então a comparação não separa o efeito de cada uma.

| contexto | medida | driver antigo | driver novo | razão |
|---|---|---:|---:|---:|
| 128K | `T_turno` | 5,92 s (1.7.8) | 5,51 s | 0,93 |
| 128K | cold TTFT | 160,8 s (1.7.8) | 158,1 s | 0,98 |
| 128K | TTFT do `tool_turn` | 1,53 s (1.7.8) | 1,47 s | 0,96 |
| 128K | decode quente, mediana | 116,5 tok/s (1.7.8) | 126,7 tok/s | 1,09 |
| 256K | `T_turno` | 6,2 s (1.7.7) | 5,85 s | 0,94 |
| 256K | cold TTFT | 337,9 s (1.7.7) | 332,2 s | 0,98 |
| 256K | decode quente, mediana | 111,3 tok/s (1.7.7) | 118,5 tok/s | 1,06 |

Fontes: 1.7.8 em [`k2c1-131072`](../../splash178-parallel-2026-12/results/v178/k2c1-131072-p1-s1.jsonl), servida com contexto de
131072; 1.7.7 em [etapa2-splash](../../stack-updates-2026-12/results/etapa2-splash.md), porque a 1.7.8 não tem medida de uma
sessão a 256K; driver novo em [`driver-swap/`](driver-swap/).

**Memória:** o pico de wired foi 81,7 GB na parte de 128K e 92,8 GB na de 256K. O segundo valor não se compara com os 81,2 GB
da campanha: aqui o mesmo boot serviu os dois contextos, e o cache guardava 15,2 GB de KV no fim. O `/status` marcava
pressão de memória normal, e o log não tem pausa de crescimento.

## Não medido

512K, 1M, sessões paralelas, carga longa de agente e Terminal-Bench na 1.8.2.

## Rollback

Pare o servidor da porta 8585 e rode:

```bash
FLASHNEXT_SPLASH_BIN=$HOME/.local/opt/qwen38/splash-v1.7.8/bin/splash FLASHNEXT_SPLASH_MODEL=ukisai/Swift-1.5-Qwen3.8-Flash-Next-GGUF:IQ4_XS tools/scripts/serve-flashnext-splash.sh
```

O Splash 1.7.8 e o pack antigo continuam no disco. Um teste confere que esse comando é igual ao do driver antigo. O
rollback não foi executado.
