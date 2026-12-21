# Task 6: qualidade do `t5k` (2026-12-17)

**Veredito: "Tool calls", "Contexto longo", "Qualidade" e "Memória" passam.** O `compare_quality.py` imprimiu
`VERDICT: quality pass, toolcall pass`. Esta fila só rodou porque o usuário mudou a regra de decode depois do resultado
da velocidade ([etapa 5](etapa5-q5-velocidade.md)).

Fila: `logs/chain-q5-quality.log`, 10:19 a 13:39, 3 sondas com `rc=0`, sem a espera fixa de 10 min. As respostas do `t8k`
vêm da etapa 1. Tabela do script: [quality-q5.md](quality-q5.md).

| regra | condição | `t8k` | `t5k` | veredito |
|---|---|---:|---:|---|
| Tool calls | ≥ base − 1, sem turno só de thinking | 20/20 | 20/20, 0 respostas vazias | passa |
| Contexto longo | 16/16 | 16/16 | 8/8 a 131072 e 8/8 a 262144 | passa |
| Qualidade, total | no máximo 5 acertos a menos em 264 | 236 | 239 | passa (+3) |
| Qualidade, por suíte | no máximo 3 a menos | — | GPQA +3, LiveCodeBench −2, HumanEval +2 | passa |
| Memória | swap Δ ≤ 0,5 GB | 0,0 GB | 0,0 GB | passa |

## Bateria

| braço | GPQA (50) | LiveCodeBench (50) | HumanEval (164) | HumanEval com imports | tokens de saída | minutos | tok/s, mediana | cortes no teto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `t8k` | 43 | 48 | 145 | 159 | 997.613 | 160 | 112,2 | 0 |
| `t5k` | 46 | 46 | 147 | 158 | 829.102 | 137 | 98,6 | 1 |

- **A bateria não prova um ganho.** O `t5k` perde 11 questões e ganha 14 (McNemar p = 0,69). Com os imports do prompt no
  HumanEval (`battery/humaneval-regrade-t5k.json`), os dois braços somam 250 de 264.
- **Corte:** uma questão do HumanEval (número 142) gastou 131072 tokens em thinking sem resposta. O `t8k` não teve cortes.
- **Tokens:** a razão `t5k`/`t8k` é 0,83, com intervalo de 0,59 a 1,26. A amostra não prova que o `t5k` gasta menos tokens.
- **Velocidade:** a mediana por questão é 0,88 × a do `t8k`. É uma medida de outra fila e de outra hora, e não entra em regra.

## Memória

| medida na bateria | `t8k` | `t5k` |
|---|---:|---:|
| pico de wired | 108,51 GB | 120,17 GB |
| fora de wired e do compressor, mínimo | 26,8 GB | 12,9 GB |
| pico do compressor | 2,14 GB | 6,66 GB |
| "Pages free", mínimo | 0,06 GB | 0,06 GB |
| swap | 0,79 GB do início ao fim | 0,79 GB do início ao fim |
| pausas `growth paused` no log do Splash | 0 | 78 |

**A regra passa, mas a folga é pequena.** O wired do `t5k` ficou acima de 115 GB em 1.642 de 2.100 amostras. O macOS comprimiu
memória de outros processos, e o Splash pausou 78 vezes o crescimento da memória dele. Nenhuma pausa deixou uma requisição em espera.
A fila rodou com o Docker Desktop fechado e uma requisição por vez. O `t5k` com outros programas pesados ou sessões
paralelas não foi medido.

## Observação

O `run-candidate.sh` imprimiu o mesmo `FileNotFoundError` da etapa 1 depois da bateria. Ele não afeta as respostas nem a nota.
