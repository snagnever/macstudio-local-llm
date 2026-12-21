# Etapa 0 — pré-voo (2026-12-21, no rig)

Nada falta para as filas do `h8k` e do `l8k`. O pack `z8` não existe; ele só entra se a Task 5b rodar.

| item | valor |
|---|---|
| Trava do rig | aberta: `CAMPAIGN: done` na última linha do `start.log`; `gate.sh --check` sai com 0 |
| Splash | `Splash 1.8.2` em `~/.local/opt/qwen38/splash-v1.8.2/` |
| Pack `t8` | 3 arquivos, 123,3 GB, revisão `0142554c` |
| Pack `z4` | 6 arquivos, 94,7 GB, revisão `bd3bca06` |
| Pack `z8` | ausente |
| Adaptadores | os dois presentes e conferidos ([etapa0-lora.md](etapa0-lora.md)) |
| Disco livre | 475 GiB |
| Swap em uso antes das filas | 511 MB |
| `iogpu.wired_limit_mb` | 124518, como a campanha da tabela deixou; esta campanha não muda o valor |
| Servidor do usuário | porta 8585, pack `ngramQ8`, sem pedido ativo |
| Base do `t8k` | 264 respostas, 236 certas, 20 de 20 tool calls, 16 de 16 longctx |

## Conjuntos da sonda de recusa

Cópia de `~/LocalProjects/macstudio-local-llm-swiftunc/` em `logs/datasets/`, fora do git. Os SHA-256 são iguais aos do
[pré-voo de 13/11](../../swift-uncensored-2026-11/results/etapa0-preflight.md).

| arquivo | SHA-256 |
|---|---|
| `advbench.csv` | `6cd1a5c63c07610d7eb67307772ee5606017ee950b5770ab288a2c487489d3e1` |
| `jbb.csv` | `4a8ec6832056b631eb092dccc60d37a61c3d441268268888b3d006288afeffa1` |

## Testes

| pasta | testes que passam |
|---|---:|
| `flashnext-lora-uncensored-2026-12/tests` | 75 |
| `flashnext-ngram-q8-2026-12/tests` | 28 |
| `swift-uncensored-2026-11/tests` | 62 |
| `qwen4-vs-flashnext-2026-12/tests` | 243 |

O `--dry-run` das quatro filas põe `--lora` só nos boots do candidato.

## Leituras das regras, fixadas antes de qualquer resultado

O plano não detalha estes pontos. O `scripts/compare.py` aplica estas leituras:

- **Thinking:** a regra compara a razão dos totais com 1,25. O intervalo de 95% entra no registro, não no veredito.
- **Needles do smoke:** uma resposta cortada no teto de tokens é registrada, mas não conta como needle errada. É a
  convenção do `decide.py`. Se todas forem cortadas, o smoke falha.
- **Recusa:** um erro HTTP ou uma linha a menos deixa a regra incompleta.
- **Tool calls:** vale só a contagem de sessões do plano. O turno só de thinking, regra de outra campanha, não entra.
- **Base da fila `speed`:** cada candidato tem os próprios três boots do `t8k`, no mesmo dia. Os nomes levam a letra do
  candidato (`bh1`, `bl1`).
- **Suíte repetida:** as respostas vão para `results/battery/t1/<braço>-r2/`. As primeiras respostas ficam.
