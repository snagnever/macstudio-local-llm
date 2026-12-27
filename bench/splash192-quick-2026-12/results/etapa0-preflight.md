# Pré-voo (2026-12-26, 23:02 a 23:15)

| item | valor |
|---|---|
| Splash novo | 1.9.2, instalado em `~/.local/opt/qwen38/splash-v1.9.2/` |
| SHA-256 do pacote | `1fd96f5e4d5b213935544f7e42aefe32bd24be57c0cc1a780292638e532b419c`, igual ao do plano |
| Splash atual | 1.8.2, sem mudança |
| macOS | 26.7.5 (25G450). O plano diz 26.6.2 |
| `iogpu.wired_limit_mb` | 0 |
| disco livre | 1044 GiB |
| swap em uso | 0,25 MB |
| memória wired, com o driver | 76,5 GB |
| estado térmico | `nominal`, sem aviso |
| modelo antes da campanha | `flashnext-concise`, porta 8585, processo 48002, ligado pelo painel |
| pedidos do driver | 14 enviados e 14 concluídos; nenhum ativo |
| outra campanha | nenhuma |
| serviço de embedding | porta 8589, processo 1364 |

**Comandos.** `run-arm.sh fn1c <versão> speed 131072 1 --print` dá 41 palavras nos dois braços, e só o caminho do binário muda.
Fora do comando do servidor, mudam o nome do run e a versão esperada. O `splash serve --help` da 1.9.2 tem todas as flags dos
comandos, `--decode-gap` incluída. O da 1.8.2 tem todas as flags dos quatro slots.

**Bloqueio do painel.** O painel só aceita o bloqueio com a chave dele, e o `rig.py` não tem esse comando. A campanha segue sem
o bloqueio. O `with_server.py` e a fila recusam começar quando outro servidor de modelo executa.

**macOS.** A pasta `flashnext-ngram-q8-2026-12` não registra a versão do macOS das medidas antigas do driver. A parte A não depende delas: os dois braços rodam
no mesmo dia e no mesmo sistema.
