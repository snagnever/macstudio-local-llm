# Pré-voo (08/12/2026)

| item | valor |
|---|---|
| macOS | 26.6.2 (25G83) |
| disco livre | 460 GB (mínimo 150) |
| swap em uso | 816 MB |
| filas ativas | nenhuma; `pgrep -f chain-` mostra só um `tail` e um laço `until grep` de outubro, que leem logs |
| `CLAUDE_BIN` | `~/.local/opt/harness/claude-2.1.337/claude`, versão 2.1.337 |
| snapshot `0142554` | 96 278 696 KiB (`du -skL`), igual ao esperado, antes e depois da instalação da 1.7.8 |
| pack do mlx-serve | presente, revisão `13839b7`, 104 252 488 KiB |
| servidor do usuário | Splash 1.7.7, porta 8585, contexto 262144 |
| clone de segurança | `~/.cache/hf-keep/models--ukisai--Swift-1.5-Qwen3.8-Flash-Next-GGUF`, clone APFS, mesmo tamanho |

## Splash 1.7.8

O SHA-256 do download confere. `splash --version` mostra `Splash 1.7.8`. O help está em
[`splash-178-help.txt`](splash-178-help.txt). Diferenças contra o
[help da 1.7.7](../../stack-updates-2026-12/results/splash-177-help.txt):

- `--strict-thinking` é novo, desligado por padrão. A campanha não usa essa flag.
- `--loop-adapter` aceita também uma pasta de um repositório do Hub.
- Nenhuma flag saiu. O padrão de `--max-concurrent-requests` continua 4.
