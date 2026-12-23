# Etapa 5b — pack `z8` (2026-12-22)

O `z8k` roda porque o `h8k` falhou em "Memória" (`etapa3-velocidade.md`). O `scripts/build-z8.sh` montou o pack no rig, das 04:07:04 às 04:09:02.

| Item | Valor |
| --- | --- |
| Entrada no cache | `rig-local/Swift-1.5-Flash-Next-Heretic-V2-IQ4_XS-plus-bf16idx-ngramQ8`, revisão `bd3bca068a544d459cf42902bf21a0fac00ec853` |
| Origem dos pesos | os seis shards do `z4`, só lidos |
| Tabela n-gram | a do shard 1 do pack `t8`, `Q8_0`, `[160, 320001536]`, 51.880 MiB |
| Shard que muda | o 2: `IQ4_NL` para `Q8_0`, de 28,80 GB para 54,40 GB |
| Outros shards | clones APFS dos arquivos do `z4` |
| Disco livre | 474 GB antes, 423 GB depois |

O corpo do `z8` não é o do `t8`: o `z4` usa a receita `IQ4_XS-plus` de outro autor. Por isso a diferença entre `z8k` e `t8k` junta a edição Heretic e a quantização. O `h8k` isola só a edição.

SHA-256:

```
b963118b880fe3b7413e53b474c1d8d3faefc1ae0d2d6bae7a7c3e9f68217b46  Swift-1.5-Qwen3.8-Flash-Next-Heretic-V2-IQ4_XS-plus-00001-of-00006.gguf
2427ca6b4344c95c55f99a0b04390da30cd5bc3ea5906c2f2ce8fcb23273d946  Swift-1.5-Qwen3.8-Flash-Next-Heretic-V2-IQ4_XS-plus-00002-of-00006.gguf
be2713809dc110f1760ae6a5f8c7c69e7ce7dbfcf1c66855724d9a4a4e0fe074  Swift-1.5-Qwen3.8-Flash-Next-Heretic-V2-IQ4_XS-plus-00003-of-00006.gguf
dc58da189b626b667397a1119c1415e2ef3d0bebd9ac73f941710e8471fd58b2  Swift-1.5-Qwen3.8-Flash-Next-Heretic-V2-IQ4_XS-plus-00004-of-00006.gguf
3d1214d848d872fdae09191ed8f4920fd5ebfda12a6079e2976a0748d5e2e099  Swift-1.5-Qwen3.8-Flash-Next-Heretic-V2-IQ4_XS-plus-00005-of-00006.gguf
130b95cb67fce211e9b100f624182055566bc5e334d97a4e82116e5770a94484  Swift-1.5-Qwen3.8-Flash-Next-Heretic-V2-IQ4_XS-plus-00006-of-00006.gguf
```
