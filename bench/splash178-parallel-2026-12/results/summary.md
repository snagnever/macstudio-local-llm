# Sessões paralelas no Splash 1.7.8 — resumo (2026-12-08/09)

## Conclusão

- **2 sessões funcionam na 1.7.8.** O par termina em 258,3 s, contra 331,9 s das duas tarefas em sequência: 22,2% menos tempo, com 6 de 6 tarefas cumpridas. No controle do mesmo dia, a 1.5.0 perde 26,7% (384,7 s contra 303,6 s) e o mlx-serve ganha 14,2% (351,0 s contra 409,1 s).
- **2 sessões com subagentes não compensam em nenhuma célula.** Na 1.7.8, o par leva 575,4 s, contra 331,9 s em sequência.
- **3 ou 4 sessões: não.** Na 1.7.8, o pior stream fica entre 2,34× e 2,84× o de 1 stream, a 32K e a 128K. A regra pede ≤ 2,0×.
- **O limite de 8 requests não ajuda.** O par com subagentes leva 584,9 s com 8 e 575,4 s com 4. A regra pede uma queda de 10% ou mais.
- **A 1.7.8 passa todos os critérios do launcher contra a 1.7.7.** A margem mais curta é o wall do `rc2s`: 1,094, para um limite de 1,10. A troca do launcher fica com o usuário. O servidor do usuário voltou na 1.7.7.

Fila: 58 braços de 08/12 20:42 a 09/12 14:21, e uma rep extra até 14:46. Claude Code 2.1.337 em todas as células, contexto 131072, esforço `xhigh`, tarefas c e d. Nenhum erro HTTP. As linhas `Done` do servidor e as requests do proxy são iguais em todos os boots `rc*`, então nenhum outro cliente usou o servidor. O snapshot ficou em 96 278 696 KiB nos 59 braços.

Números: [`section9.json`](section9.json), gerado por `scripts/section9.py --results results --logs logs --out results/section9.json`.

## Sessões do Claude Code

| cenário | métrica | 1.7.8 | 1.7.7 | 1.5.0 | mlx-serve 26.10.3 |
|---|---|---:|---:|---:|---:|
| 1 sessão | tok/s, mediana | 129,1 | não roda | 134,6 | 91,7 |
| | tok/s, turno mais lento | 83,2 | | 84,8 | 55,0 |
| | início da resposta, p50 / p90 | 0,4 / 0,6 s | | 1,1 / 1,5 s | 0,3 / 0,9 s |
| 2 sessões | tok/s, mediana | 107,9 | 114,9 | 85,8 | 42,7 |
| | tok/s, turno mais lento | 47,3 | 38,7 | 41,8 | 20,8 |
| | início da resposta, p50 / p90 | 0,4 / 0,9 s | 0,4 / 0,7 s | 1,6 / 5,2 s | 0,4 / 1,1 s |
| 2 sessões + subagentes | tok/s, mediana | 96,1 | 75,9 | 79,4 | 40,0 |
| | tok/s, turno mais lento | 11,4 | 14,9 | 15,2 | 6,6 |
| | início da resposta, p50 / p90 | 0,5 / 3,7 s | 0,5 / 3,9 s | 2,4 / 7,5 s | 0,5 / 14,2 s |
| | streams simultâneos, máximo | 6 | 5 | 6 | 6 |
| tempo das duas tarefas | em sequência (soma dos solos) | 331,9 s | não roda | 303,6 s | 409,1 s |
| | em par | 258,3 s | 317,9 s | 384,7 s | 351,0 s |
| | em par com subagentes | 575,4 s | 525,9 s | 861,4 s | 787,6 s |
| tarefas cumpridas | solo / par / subagentes | 4/4, 6/6, 6/6 | —, 6/6, 7/8 | 4/4, 6/6, 6/6 | 4/4, 6/6, 6/6 |

O plano não tem `rc1` na 1.7.7, então essa célula não tem soma dos solos. Na 1.7.7 com subagentes, a rep r1 deixou a tarefa d sem cumprir (595 s, `task_done false`). Essa rep não tem tempo de par, e a média de 525,9 s vem das reps r2, r3 e r4.

Os números de outubro (Claude Code 2.1.292) na 1.5.0 eram: 126,1 tok/s solo, soma dos solos de 416,0 s, par de 390,8 s e par com subagentes de 860,9 s. No mesmo rig, com o Claude Code 2.1.337, a soma dos solos caiu para 303,6 s. A campanha não mediu a causa.

## Streams sintéticos (pior stream)

| streams | 1.7.8, 32K | 1.7.8, 128K | 1.7.7, 128K | 1.5.0, 128K | 1.7.8 com limite 8, 128K |
|---:|---:|---:|---:|---:|---:|
| 1 | 5,8 s (1,00×) | 5,9 s (1,00×) | 6,0 s (1,00×) | 6,1 s (1,00×) | |
| 2 | 9,0 s (1,55×) | 13,9 s (2,36×) | 16,2 s (2,70×) | 15,0 s (2,46×) | |
| 3 | 13,6 s (2,34×) | 14,8 s (2,51×) | | 18,6 s (3,05×) | |
| 4 | 16,5 s (2,84×) | 16,6 s (2,81×) | | 22,2 s (3,64×) | 16,4 s |

| streams | chamada curta, p95: 1.7.8, 32K | 1.7.8, 128K | 1.5.0, 128K | needles certos: 1.7.8, 32K | 1.7.8, 128K | 1.5.0, 128K |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 4,0 s | 4,3 s | 4,4 s | 26/26 | 25/26 | 25/26 |
| 3 | 4,0 s | 5,4 s | 13,2 s | 39/39 | 39/39 | 38/39 |
| 4 | 7,2 s | 88,3 s | 153,9 s | 51/52 | 49/52 | 49/52 |

Com 4 streams a 128K, a chamada curta fica presa: p95 de 88,3 s na 1.7.8 e de 153,9 s na 1.5.0. Com o limite de 8, o mesmo braço dá 4,4 s e 52/52 needles. A célula `v178c8` não tem `k2c1`, então ela não tem razão.

## Duas sessões a 256K (`k2c2LL`)

| célula | pior stream | reps | memória wired | `claim_wait` máximo |
|---|---:|---|---:|---:|
| 1.7.8 | 16,5 s | 16,2 e 16,9 s | 89,6 GB | 0 s |
| 1.7.7 | 16,1 s | 16,0 e 16,3 s | 89,5 GB | 0 s |

## Limite de 8 requests

| | limite 4 (`v178`) | limite 8 (`v178c8`) |
|---|---:|---:|
| par com subagentes, wall | 575,4 s | 584,9 s |
| streams simultâneos, máximo | 6 | 5 |
| espera por vaga no `/status`, máximo | 2,8 s | 0 s |
| contexto servido | 131072 | 131072 |
| erros HTTP | 0 | 0 |

A espera por vaga vem das amostras do `/status` a cada 10 s, então ela é um piso. Com o limite de 8, nenhuma request esperou vaga, mas o wall subiu 1,6%.

## Veredito de cada regra

| regra | valores | veredito |
|---|---|---|
| Card "2 sessions" | 258,3 s < 331,9 s; 6/6 tarefas | **works** |
| Card "2 sessions + subagents" | 575,4 s > 331,9 s | **not worth it** |
| Card "3 or 4 sessions" | 3 streams: 2,34× (32K) e 2,51× (128K); 4 streams: 2,84× e 2,81× | **no**, um card só, porque 3 e 4 dão o mesmo veredito |
| Limite de 8 | 584,9 s contra 575,4 s (+1,6%) | **não recomendar** |
| Launcher, `k2c1` a 128K | 5,9 ÷ 6,0 = 0,983 (≤ 1,03) | passa |
| Launcher, `k2c2LL` | 16,55 ÷ 16,15 = 1,025 (≤ 1,10) | passa |
| Launcher, wall do `rc2` | 258,3 ÷ 317,9 = 0,813 (≤ 1,10) | passa |
| Launcher, wall do `rc2s` | 575,4 ÷ 525,9 = 1,094 (≤ 1,10) | passa |
| Launcher, `claim_wait` | 0 s (≤ 5 s) | passa |
| Launcher, erros HTTP | 0 | passa |

**Recomendação:** a 1.7.8 pode substituir a 1.7.7 no launcher diário. A decisão fica com o usuário.

## Desvios do plano

- A espera em segundo plano também termina com `QUEUE: stopped`. O `grep` do plano não acordaria a sessão numa parada da guarda.
- Cada boot usa um `CLAUDE_PAIR_WORK` novo. Antes, células com a mesma tag reusavam a configuração do Claude Code (memória e histórico). Os números de outubro usaram um diretório reusado.
- O `run-arm.sh` limpa as variáveis `CLAUDE*`, `ANTHROPIC*` e `FLASHNEXT_SPLASH_*`, e a fila começa com `env -i`, desacoplada da sessão.
- A guarda da fila também para com disco livre < 150 GB ou swap Δ > 2 GB (condição de parada 3 do plano). Nenhuma das duas disparou: disco livre entre 410 e 460 GB, swap fixo em 816 MB.
- O `su_helpers.py` da stack-updates-2026-12 mapeia o caminho do clone da fixture para o checkout atual. Quatro testes falhavam fora do clone principal.
- O `strip_text.py` tira o campo `result` e o texto das permissões negadas dos `cc-*.json`. As respostas finais ficam só no diretório de trabalho do rig.
- Os braços `rc*` amostram o `/status` a cada 10 s, para a regra do limite de 8 e para o `claim_wait`.
- O mlx-serve roda sem `--max-concurrent` (`/props` com `max_concurrent` 1), a mesma configuração de outubro.
- A 1.7.7 ganhou a rep extra `r4` no `rc2s`, porque a r1 deixou a tarefa d sem cumprir e a célula ficou com 2 pares com tempo.
- Os scripts `attach_memory.py` e `attach_mtp.py` imprimem um `FileNotFoundError` depois dos braços `rc*` e `rm*`. Os braços terminam com rc=0, a não ser a r1 da 1.7.7 citada acima.

## O que não rodou

- `rc1` na 1.7.7 e na `v178c8`, e `rc2` na `v178c8`: fora do plano.
- `k2c1` na `v178c8`: fora do plano. Por isso o braço de 4 streams com limite 8 não tem razão.
- Streams sintéticos no mlx-serve: a sonda não usa o Claude Code, então a página mantém os números de outubro (9,0 / 15,6 / 20,3 / 33,1 s).
- `--strict-thinking`, bateria de qualidade, Terminal-Bench, 512K e 1M: fora do escopo.

O clone de segurança do peso continua em `~/.cache/hf-keep/models--ukisai--Swift-1.5-Qwen3.8-Flash-Next-GGUF`. Não apagar.
