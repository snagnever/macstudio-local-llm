# Task 3: qualidade da etapa 1 (2026-12-16 e 17)

**Veredito: "Tool calls", "Contexto longo" e "Qualidade" passam.** Nenhuma suíte precisa de repetição.

Fila: `logs/chain-quality.log`, 19:42 a 03:06, 5 sondas com `rc=0`. Tabela do `compare_quality.py`: [quality.md](quality.md).

| regra | condição | `k2k` | `t8k` | veredito |
|---|---|---:|---:|---|
| Tool calls | `t8k` ≥ `k2k` − 1, sem turno só de thinking | 20/20 | 20/20, 0 turnos só de thinking | passa |
| Contexto longo | 16/16 | não roda no plano | 8/8 a 131072 e 8/8 a 262144 | passa |
| Qualidade, total | no máximo 5 acertos a menos em 264 | 229 | 236 | passa (+7) |
| Qualidade, por suíte | no máximo 3 a menos | — | GPQA +2, LiveCodeBench +1, HumanEval +4 | passa |

## Bateria

| braço | GPQA (50) | LiveCodeBench (50) | HumanEval (164) | HumanEval com imports | tokens de saída | minutos | cortes no teto |
|---|---:|---:|---:|---:|---:|---:|---:|
| `k2k`, 1.8.2 | 41 | 47 | 141 | 156 | 993.994 | 157 | 1 |
| `t8k`, 1.8.2 | 43 | 48 | 145 | 159 | 997.613 | 160 | 0 |
| referência: `k2k`, 1.7.8 (Etapa C) | 42 | 46 | 144 | 155 | — | 169 | 1 |

- **Diferença entre os braços:** em 264 pares, o `t8k` perde 6 questões e ganha 13 (McNemar p = 0,17). A amostra não
  separa essa diferença do ruído. O resultado mostra que a troca não custa qualidade; ele não prova um ganho.
- **HumanEval com imports** (`battery/humaneval-regrade.json`, `regrade_humaneval.py`): o `k2k` sobe 15 e o `t8k` sobe 14.
  Com essa nota, a regra também passa: 250 contra 244 no total, e +3 no HumanEval.
- **Corte no teto de 131072 tokens:** uma questão do GPQA no `k2k` e nenhuma no `t8k`. O truncamento do `t8k` na Task 2
  (teto de 4096) não se repetiu aqui.
- **Referência da 1.7.8:** a Etapa C usou contexto de 131072, e esta fila usou 262144. Ela não entra em regra.

## Memória durante a bateria

| boot | pico de wired | amostras acima de 100 GB | swap |
|---|---:|---:|---|
| `k2k`, bateria | 108,59 GB | 792 de 2.341 | 0,79 GB do início ao fim |
| `t8k`, bateria | 108,51 GB | 749 de 2.378 | 0,79 GB do início ao fim |

O pico da bateria é ~27 GB maior que o da fila `speed` (81 GB), nos dois braços. O smoke e a fila de velocidade não mostram esse uso.
**Isso pesa na etapa 2:** o corpo do `Q5_K_L` é 27,5 GB maior, e o rig tem 128 GB. A regra "Memória" da etapa 2 vale em
todos os boots, então a fila `q5-quality` precisa da mesma conferência de swap. O `compare_quality.py` não a faz.

## Observações

- O `run-candidate.sh` imprimiu um `FileNotFoundError` depois de cada bateria: ele procura
  `results/<braço>-262144-t1.0-q-battery-<braço>.jsonl` para anexar a memória, e a bateria não cria esse arquivo. As
  respostas e a nota não usam esse passo. A tabela de memória acima vem dos logs `*-mem.jsonl`.
- O download do `Q5_K_L` rodou das 19:42 às 19:59, junto com as tool calls do `t8k` e o começo das do `k2k`.
- O contexto longo conta 118 mil tokens de prompt na faixa de 131072 e 245 mil na de 262144.
