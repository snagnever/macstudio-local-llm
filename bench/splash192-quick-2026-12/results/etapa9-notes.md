# Etapa 9: notas do run (2026-12-27, 10:04 a 10:34)

O veredito está em [switch.md](switch.md). As 10 linhas de `queue-switch.txt` terminaram com exit 0, sem repetição e sem
crescimento de swap. Nenhum slot deu o erro "the installed model changed during preparation".

**Memória depois do carregamento, com o projetor de imagem, na 1.9.2.** É o crescimento da memória wired antes do primeiro
pedido (`memory_after_load.py --starts`). Cada slot tem um boot.

| slot | memória depois do carregamento | pico wired da máquina no run |
|---|---:|---:|
| Flash-Next 1/c, Swift 1.5 | 73,0 GB | 75,8 GB |
| Flash-Next 3/uc, Swift 1.5 + LoRA Heretic v2 | 73,0 GB | 75,8 GB |
| Qwen4 0/o, base | 41,8 GB | 45,4 GB |
| Qwen4 1/c, Kvark Sparkle 2.1 | 40,7 GB | 43,5 GB |
| Qwen4 3/uc, Heretic v3 + LoRA Kvark | 41,6 GB | 45,0 GB |

- **Limite da medida:** as amostras têm 5 s entre si. O último valor antes do primeiro pedido pode ficar abaixo do final do
  carregamento. Nestes cinco runs, o pico menos a primeira amostra passa o valor da tabela em no máximo 0,8 GB.
- **Não usar 27,6 GB para o Qwen4 1/c só texto.** `memory_after_load.py` dá essa mediana para a 1.9.2, mas três dos quatro boots
  carregam em cerca de 7,5 s, e a última amostra é do meio do carregamento. O boot com carregamento de 15,8 s dá 39,6 GB.
- **Revisão dos pesos:** um servidor com projetor não recebe `--revision`. Os logs mostram que os cinco slots carregaram a
  revisão do launcher.
- **Imagens:** o registro guarda o que está errado em cada resposta, não a resposta inteira. As 50 respostas estão certas.
