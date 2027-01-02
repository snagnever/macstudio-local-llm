# Pré-voo (2027-01-01)

## Sistema e engine, às 20:37

| item | valor |
|---|---|
| engine | Sushi 2.0.0, git `c9c2d70`, em `~/.local/opt/qwen38/sushi-v2.0.0/` |
| SHA-256 do arquivo da release | `4ee4dacff0fc7102850c4c641fe9422008044fa18f343a94cc9b879164ab0652`, conferido na instalação e igual ao do plano |
| SHA-256 do binário `sushi` | `22f22edabeac68c07885565609559cb31bab28f92ce80ec034f135458a3518f7` |
| aceleradores neurais | o Sushi informa `nax off (requires M5-class GPU)` |
| computador | Mac Studio M4 Max, 128 GB, macOS 26.7.5 (25G450) |
| `iogpu.wired_limit_mb` | 0 (padrão do macOS) |
| `vm.global_user_wire_limit` e `vm.user_wire_limit` | 116,8 GB (padrão do macOS) |
| swap em uso | 0,81 MB |
| disco livre | 1.050 GB, com 35 GB do pacote já baixados |
| memória wired, com o driver | 74,8 GB |
| kernel panic nos últimos 10 dias | nenhum registro |
| modelo antes da campanha | `flashnext-concise`, porta 8585, ligado pelo painel |
| outra campanha | nenhum processo e nenhum `hold` |
| serviço de embeddings e roteador | respondem |

## Processos que não são da campanha

- **Docker:** a máquina virtual (processo 1478) ocupa 24 GB, com 11 contêineres de cerca de 0,15 GB cada um. Ela tem limite de
  27,3 GB. A campanha não para o Docker.
- **Aplicativos abertos:** Claude, Chrome e Hermes. A análise de fotos do macOS também tem processos ativos.

## Ferramentas de teste

| item | valor |
|---|---|
| `campaign.py ready` | nada falta |
| `macmon` | 0.7.2 |
| tool-eval-bench | commit `6092b2e5`, o que o `tool_eval.py` exige |
| registros de referência | as 3 listas `*-lcb-25-r1.jsonl` e as 2 rodadas do driver no tool-eval-bench existem |
| LiveCodeBench | o dataset está no disco; o teste roda sem rede |

## Pacote, às 21:24

| item | valor |
|---|---|
| repositório | `beamster/DeepSeek-V4.1-Flash-1214-Sushi-STQ-1.75bpw` |
| revisão | `46af6eb13ef4033b1b698fcd4b743772dbb64562` |
| pasta | `~/.cache/local-llms/deepseek-1214-sushi-2026-12/stq-1.75bpw` |
| arquivos | 98, com 332.122.259.655 bytes (332,1 GB) |
| pesos sem as tabelas Engram | 129,0 GB |
| tabelas Engram | 203,1 GB, em 2 arquivos (61% do total) |
| hashes | 98 de 98 iguais aos publicados: SHA-256 nos arquivos LFS e hash de blob do git nos pequenos |
| download | 20:31 a 21:23, com saída 0 |
| disco livre depois do download | 749 GB (697 GiB) |
| memória livre sem modelo | 88,8 GB às 21:07, durante o download. O plano previa cerca de 96 GB |

- **Quem conferiu os hashes:** a sessão do MacBook, com o `verify_pack.py`. Esta sessão conferiu a saída do download, a revisão e o
  tamanho de cada arquivo.
- **Restos:** oito arquivos `.incomplete` (3,5 GB) de um primeiro download interrompido foram para a Lixeira. O espaço deles só volta quando
  a Lixeira for esvaziada.
- **Memória:** o orçamento do Sushi é de 103 GB, 14 GB acima da memória livre medida. O `with_server.py` pede 82 GB livres para
  começar. O smoke mostra se o macOS usa swap.
