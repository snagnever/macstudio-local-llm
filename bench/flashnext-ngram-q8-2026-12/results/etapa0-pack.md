# Task 0: pack `t8` (2026-12-16)

O pack `t8` está pronto: o shard 1 tem a tabela `Q8_0` e 70,42 GB, e `logs/build.log` termina com `BUILD: done`.

| item | valor | fonte |
|---|---|---|
| Splash | 1.8.2 | `splash --version` |
| tabela baixada | `per_layer_token_embd.weight Q8_0 [160, 320001536] 51880 MiB` | `build.log` |
| troca no shard 1 | `IQ4_NL -> Q8_0`, 51.880 MiB, arquivo de 70.423.043.840 bytes | `build.log` |
| shard 2 e shard 3 | 44.822.625.408 e 8.036.289.376 bytes, os tamanhos do pack do driver | `ls -lL` |
| download | 522,72 s (17:50:51 a 17:59:34) | `build.log` |
| disco livre antes | 782.101.944 KiB (745 GiB) | `build.log`, `disk-before.txt` |
| disco livre depois | 660.169.340 KiB (629 GiB) | `disk-after.txt`, `df` às 18:08 |

A diferença é de 124,9 GB e bate com o download (54,4 GB) mais o shard 1 novo (70,4 GB).

**Dry-run.** A fila `speed --dry-run` mostra 6 boots na 1.8.2, na ordem `c t t c c t`. O repo `rig-local/...ngramQ8:IQ4_XS`
aparece só nos boots `t`. O `build-pack.sh --print` mostra o download, a troca e a cópia do plano. Os 28 testes de
`tests/test_ngram.py` passam no rig. O dry-run rodou depois da montagem, e não antes, como o plano pede.

**Estado do rig.** A VM do Docker está parada. O processo `MLXCore` (PID 86912, aberto há 91 dias) usa 100% de um núcleo
de CPU. A campanha não o criou e não o encerra. Ele está presente nos boots dos dois braços.
