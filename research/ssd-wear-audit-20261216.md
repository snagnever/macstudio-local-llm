# Desgaste de SSD no Mac Studio e no MacBook (2026-12-16)

**Os dois SSDs estão saudáveis e nenhum exige ação urgente.** O Mac Studio usou 1% da vida útil e o MacBook usou 0%. O MacBook tem um caso do problema descrito no post: o WhatsApp Web, dentro do Chrome, gravou 452 GB em 21 dias para manter um banco de 2.6 GB. Vale corrigir esse caso.

**Procedência.** O ponto de partida é o post [guys - please check your ssd wear](https://www.reddit.com/r/LocalLLaMA/comments/1ykvws2/guys_please_check_your_ssd_wear/) e o [blog do autor](https://carteakey.dev/blog/auditing-my-fleet-for-ssd-wear/). Os números das duas máquinas são medidos, salvo quando o texto diz "estimativa". A auditoria só leu dados. A skill do autor não foi instalada nem executada.

## Saúde dos discos

Os dois discos são `APPLE SSD AP2048Z` de 2 TB. O SMART foi lido pela `NVMeSMARTLib` da Apple, sem sudo.

| Medida | MacBook (M5 Pro, 24 GB) | Mac Studio (M4 Max, 128 GB) |
| --- | --- | --- |
| Vida útil usada | **0%** | **1%** |
| Reserva disponível | 100% | 100% |
| Erros de mídia | 0 | 0 |
| Total gravado | 22.2 TB | 40.3 TB |
| Gravado desde o boot | 7.0 TB em 58 dias | 19.4 TB em 94 dias |
| Média desde o boot | **121 GB/dia** | **206 GB/dia** |
| Taxa numa amostra de 10 min | 1750 MB (252 GB/dia) | 190 MB (27 GB/dia) |
| Espaço usado | 35% | 60% |
| Vida restante (estimativa) | mais de 45 anos | mais de 25 anos |

A Apple não publica a resistência do disco. A estimativa usa o pior arredondamento possível do percentual do SMART, o que dá cerca de 2000 TB no mínimo, e mantém a média atual.

## Os problemas do post nas duas máquinas

| Problema do post | MacBook | Mac Studio |
| --- | --- | --- |
| Antigravity CLI (287 GB em 3.5 h) | Sem `~/.gemini` nem `~/.antigravity` | Igual |
| Codex, log TRACE em SQLite | `logs_2.sqlite` com 63 MB, normal | 45 MB, normal |
| OpenCode, banco cheio de páginas vazias | 952 MB, 0 páginas vazias | 1 MB, 0 páginas vazias |
| Hermes, gravação amplificada | Nenhum processo entre os maiores | **268 GB em 94 dias** |
| App escondido atrás do `cfprefsd` | 1.4 GB em 58 dias, normal | Fora da lista dos maiores |
| Spotlight do usuário (`corespotlightd`) | 14 GB em 58 dias, baixo | Fora da lista dos maiores |
| Disco acima de 90% | Não | Não |

## Quem grava no MacBook

| Origem | Gravado | Avaliação |
| --- | --- | --- |
| Chrome (processo principal e rede) | 2.07 TB em 58 dias, 30% do total | **Anormal** |
| Swap (estimativa: 90 milhões de páginas de 16 KB) | 1.5 TB em 58 dias, 21% do total | Falta de RAM |
| Claude Desktop, atualização da VM | 39 GB hoje, 2 instâncias | Pontual |
| Processos encerrados e processos do root | cerca de metade | Não atribuído |

**WhatsApp Web.** O log do banco IndexedDB registra 452 GB de compactação entre 25/11 e 16/12. Os dias úteis de dezembro passam de 27 GB, com pico de 47 GB em 07/12. O banco ocupa 2.6 GB, e só o arquivo `MANIFEST` tem 371 MB. O valor não inclui o log de escrita, então é um mínimo.

**Swap.** O swap tinha 29.0 GB em uso de 29.7 GB, numa máquina de 24 GB com 58 dias sem reiniciar.

**Claude Desktop.** Cada instância baixa um delta e regrava uma imagem de 10.7 GB quando a versão da VM muda. Cada processo gravou cerca de 20 GB hoje. Os logs mostram downloads da imagem em 15 dias desde 15/09.

## Quem grava no Mac Studio

| Origem | Gravado | Avaliação |
| --- | --- | --- |
| Processos encerrados e processos do root | cerca de 18.8 TB de 19.4 TB | Não atribuído |
| Hermes, 3 processos | 268 GB em 94 dias (2.8 GB/dia) | Alto para bancos de 4 MB e 25 MB |
| Fotos (`photoanalysisd`, `photolibraryd`, `mediaanalysisd`) | 241 GB em 82 dias | Trabalho normal do macOS |
| Swap (estimativa) | 148 GB em 94 dias | Baixo |

A máquina parada grava 27 GB/dia, contra 206 GB/dia de média. A diferença vem de picos de trabalho. Downloads de modelos são a causa provável: os arquivos de modelo ainda em disco somam 362 GB só em dezembro. Os modelos apagados e os caches de KV em SSD das campanhas não deixam registro, então essa causa não está provada.

O Hermes já usa `journal_mode: wal`. Segundo o blog, ele mantém `synchronous=FULL` no macOS de propósito, para proteger o banco. Não mude esse valor.

## Recomendação

1. **MacBook: tirar o WhatsApp Web do Chrome.** Use o app nativo do WhatsApp. Depois, apague os dados do site `web.whatsapp.com` no Chrome, o que encerra a sessão dele ali. Se preferir manter o site, apague os dados e conecte de novo; isso recria o banco, mas o problema pode voltar.
2. **MacBook: reiniciar.** Isso zera o swap. Se ele voltar a passar de 10 GB, feche apps ou abas pesadas.
3. **Mac Studio: não mudar nada agora.** O uso é compatível com a função da máquina. Evite apagar e baixar de novo o mesmo modelo.
4. **Nas duas: medir o SMART uma vez por mês.** Investigue se a média passar de 500 GB/dia ou se a vida usada subir mais de 1 ponto em três meses.

Não vale a pena agora: disco em RAM, exclusões no Spotlight, `VACUUM` nos bancos e mudanças no Hermes. O ganho é pequeno diante da vida restante.

## Limites

- Sem sudo, a medição por processo não vê os processos do root, como `mds_stores` e `kernel_task`.
- Os contadores por processo somem quando o processo termina. Por isso há gravação não atribuída nas duas máquinas.
- A amostra de 10 minutos coincidiu com parte desta auditoria e não representa um dia inteiro.
