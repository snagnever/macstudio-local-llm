# oMLX 0.8.9 contra 0.8.8 no NemoChonk-Nano: resumo (2026-12-26)

## Conclusão

- **Veredito `keep`: o NemoChonk-Nano fica no oMLX 0.8.8.** A 0.8.9 passa em cinco das seis regras e falha em Decode.
- **A falha é por margem mínima.** A razão de decode a 128K é 1,02996 e o limite é 1,03. O ganho de cerca de 3% é provavelmente real (IC 95% 1,017 a 1,043), mas pequeno.
- **O ganho fica longe dos 8,6% e 9,5% do [jundot/omlx#6834](https://github.com/jundot/omlx/pull/6834).** O PR mediu um M5 Ultra com packs oQ2e e oQ2h. Este teste usa um M4 Max e o pack oQ4e.
- **O teste não achou piora na 0.8.9.** Memória, prefill, tool calls e contexto longo passam. A troca é segura nessas medidas, se as correções de thinking da 0.8.9 forem necessárias.

Os dois lados são o NemoChonk base com effort `high`: oMLX 0.8.8 (`nch`) e oMLX 0.8.9 (`n89`).

## Regras

| regra | condição | oMLX 0.8.8 | oMLX 0.8.9 | veredito |
|---|---|---:|---:|---|
| Carga | todos os itens do smoke | — | passa; `effort_applied` sem conferência direta | passa |
| Memória: pico de wired | ≤ 110 GB | 66,7 GB (só decode) | 67,3 GB (todas as linhas) | passa |
| Memória: pico nos blocos de decode | no máximo 3 GB a mais | 66,7 GB | 65,5 GB | passa |
| Memória: swap Δ e recusas | ≤ 0,5 GB e zero | 0,0 GB, 0 | 0,0 GB, 0 | passa |
| Decode a 128K | razão ≥ 1,03 e limite inferior do IC > 1,0 | 79,2 tok/s | 81,7 tok/s (1,02996; IC 95% 1,017 a 1,043) | **falha** |
| Prefill: cold TTFT a 128K | no máximo 5% maior | 138,8 s | 138,1 s (0,995) | passa |
| Cache: `cached_tokens` mediano | ≥ 90% do prompt, zero erros | — | 99,9%, zero erros | passa |
| Tool calls | ≥ 19/20, sem turno só de thinking | — | 20/20, 0 turnos | passa |
| Contexto longo, 128K e 256K | 16/16 | — | 16/16 | passa |

"—": o teste não rodou essa sonda na 0.8.8.

## Decode

| contexto | oMLX 0.8.8 | oMLX 0.8.9 | razão | IC 95% | leitura |
|---:|---:|---:|---:|---|---|
| 32K | 82,6 tok/s | 84,0 tok/s | 1,017 | 1,002 a 1,032 | provavelmente real, no limite do ruído |
| 128K | 79,2 tok/s | 81,7 tok/s | 1,030 | 1,017 a 1,043 | provavelmente real |

Cada lado tem 32 respostas de 1024 tokens por contexto. São duas comparações.

**Ruído entre blocos da mesma versão, a 128K:**

| par | razão |
|---|---:|
| 0.8.8, bloco 4 sobre bloco 1 | 0,979 |
| 0.8.9, bloco 3 sobre bloco 2 | 0,990 |

A variação da mesma versão chega a 2%, contra um ganho de 3%. O intervalo de 95% reamostra as respostas, não os blocos, então ele não inclui toda essa variação. A 128K, os quatro pares de blocos entre versões ficam acima de 1,0 (1,014 a 1,046).

## Correção da regra de Decode depois do run

O `scripts/decide.py` arredondava a razão para três casas antes da comparação. Ele transformou 1,02996 em 1,03, e a fila terminou com `adopt`. O limite do `plan.md` não mudou. O script agora compara seis casas, um teste cobre o caso, e o veredito é `keep`.

## Não conferido

- **Effort.** O smoke não confirma que o servidor aplicou o effort `high`. A regra aceita esse item.
- **Correções de thinking** (jundot/omlx#6764 e #6785). O teste não as mede.
- **Qualidade.** A bateria de 264 questões não rodou na 0.8.9.
- **Memória depois da carga na 0.8.9.** O modelo carrega dentro da requisição de aquecimento, e a ferramenta do repositório precisa de uma amostra anterior a ela.

## Limites do teste

- O teste tem dois servidores por versão.
- O Docker ficou ativo nos dois braços. Testes leves de outra tarefa rodaram na máquina durante parte do bloco 2, da 0.8.9. Esse bloco é o mais rápido dos quatro, então não há sinal de perda, mas o efeito não foi medido. Com a razão a 0,00004 do limite, ele poderia mudar o veredito da regra.

## Stack completa

**[NemoChonk-Nano-95B-A7B-Preview](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview)** (Mistral): 95,2B de parâmetros, 6,7B ativos · MoE, 512 experts, 10 + 1 compartilhado ativos por token · 40 camadas · contexto nativo de 1M · Mistral 5 Ecosystem Open-Weight

- Base: `mlx-community/NemoChonk-Nano-95B-A7B-Preview-oQ4e-mtp` @ `a4c320e` · MLX oQ4e: experts em MXFP4, tronco em 8 bits · Lightning MTP, a cabeça do pack; 58,4 GB em disco · na memória 55,6 GB (oMLX 0.8.8, medida anterior); não medida na 0.8.9. Todos os testes: effort `high`, oMLX 0.8.8 e 0.8.9.

**Sampling:** temperature 1.0, top_p 1.0, top_k 0, min_p 0.005. **Ambiente:** mlx 0.32.5, mlx-lm 0.32.3.dev8 e mlx-vlm 0.8.1 nas duas versões. **Máquina:** Mac Studio M4 Max, 40 núcleos de GPU, 128 GB.
