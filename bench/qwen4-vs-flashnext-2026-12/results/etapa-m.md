# Etapa M — LoRA de idioma na Splash 1.8.1 e Terminal-Bench 2.1 (pedido do usuário, 13/12)

Fila iniciada em 13/12, às 13:13. **Status: o LoRA e o Terminal-Bench do Qwen4 Q6 terminaram. As 89 tarefas do LeanQwen ficaram adiadas.**

## LoRA de idioma (LPFchan Multilingual-Fix v3.2)

**Configuração.**
- **Modelo e runtime:** Qwen4 Q6 (Qwen4-35B-A3B, Unsloth UD-Q6_K_XL, esforço `high`, sampling do fabricante) na Splash 1.8.1, instalada com o SHA-256 do release.
- **Adaptador:** a pasta `peft/` do repositório do LPFchan (revisão `b34eb577`): rank 37, só o `lm_head`. A Splash aplica o adaptador em tempo de execução com `--lora`.
- **Sonda:** os mesmos 30 prompts em pt-BR da Etapa B, 3 vezes com o adaptador e 3 sem, em ordem ABBA. As duas condições rodam na mesma Splash e com o mesmo peso.

**O adaptador entrou.** O log da Splash não cita o LoRA. Mas a pasta que a Splash monta para servir o modelo tem um `lora/` com o `adapter_config.json` e o `adapter_model.safetensors` nas rodadas com LoRA, e não tem nas rodadas sem ele.

| condição | rodada 1 | rodada 2 | rodada 3 | total | escritas |
|---|---:|---:|---:|---:|---|
| sem LoRA | 4/30 | 0/30 | 1/30 | **5/90 (0.056)** | Han 5 |
| com LoRA | 0/30 | 0/30 | 1/30 | **1/90 (0.011)** | Cirílico 1 |

- **Os vazamentos sem LoRA:** "dor em**关节**/articulação", "(**如** \`٣\`)", "**或** Barra", "generalizado e**持续**", "e**核心**/abdômen".
- **O vazamento com LoRA:** "o **тра**áfego dos ônibus". O LoRA foi treinado contra Hanzi e inglês, e este caso é Cirílico.
- **O LoRA tirou todo vazamento em Han** (5 → 0). A diferença total, 5 contra 1 em 90, não tem significância estatística (Fisher bilateral, p = 0.21). A direção bate com o que a comunidade relata.
- **Custo:** nenhum que eu tenha medido. A mediana de tokens de saída (1000 contra 995), a de thinking (227 contra 225) e o tamanho da resposta ficam iguais. Nenhuma resposta foi cortada, e nenhuma requisição deu erro.
- **Sem LoRA na Splash 1.8.1:** 5/90 (0.056). Na Splash 1.7.8, a Etapa B mediu 1/30 (0.033) no mesmo peso. As duas taxas são compatíveis.

**Guarda de idioma com o LoRA:** taxa ≤ a do Flash-Next + 0.01. O Flash-Next fez 0/30 na Etapa B, então o limite é 0.010. Com o LoRA, o total dá 0.011 (1/90): **passa por pouco ou falha por pouco**, conforme a leitura. Duas das três rodadas de 30 dão 0, abaixo do limite, e uma dá 0.033, acima. O Flash-Next só foi medido em 30 prompts. A guarda não separa 0.011 de 0.010 com essa amostra. Leitura que proponho: com o LoRA, o Qwen4 Q6 fica no nível do Flash-Next dentro do que esta sonda resolve. A decisão fica com o usuário.

## Terminal-Bench 2.1

**Resultado: o Qwen4 Q6 passa 58 das 89 tarefas (65.2%). O Flash-Next passou 57/89 (64.0%) em 10/2026. É um empate.**

**Configuração.** O harbor 0.8.0 roda no próprio Studio, com o Docker Desktop local (VM de 26 GB). Agente `terminus-2`, `-n 1` (uma tarefa por vez), timeout do agente 1.0×, build 3.0×, contexto 262144. O Qwen4 Q6 (Qwen4-35B-A3B, Unsloth UD-Q6_K_XL) roda na Splash 1.7.8 com esforço `high` e o sampling do fabricante. A tabela por tarefa está em `results/tbench/tbench21-q6h-tasks.csv` e o placar em `results/tbench/tb21-q6h.json`.

### Smokes

| braço | tarefas | aprovadas | memória livre mínima |
|---|---:|---:|---:|
| Qwen4 Q6 | 5 | 5 | 45.6 GB |
| LeanQwen (Qwen4 com o LoRA de agente, Q8_0) | 5 | 5 | 37.5 GB |

As 5 tarefas são `vulnerable-secret`, `db-wal-recovery`, `git-leak-recovery`, `fix-git` e `log-summary-date-ranges`. A primeira tentativa não rodou nada (`No tasks matched`), porque o filtro do harbor casa o nome completo `terminal-bench/<tarefa>`. O commit `a0efcf5f` corrigiu os nomes.

### 89 tarefas: Qwen4 Q6 contra o Flash-Next de outubro

| | Flash-Next (`k2a`, 10/2026) | Qwen4 Q6 (`q6h`, 12/2026) |
|---|---|---|
| modelo | Swift 1.5 125B MoE, GGUF IQ4_XS | Qwen4-35B-A3B, UD-Q6_K_XL |
| runtime | Splash 1.4.0 | Splash 1.7.8 |
| esforço e sampling | `xhigh`, temperatura 1.0 (perfil t1) | `high`, sampling do fabricante |
| onde roda o Docker | MacBook, contra o rig | o próprio Studio |
| aprovadas | 57/89 (64.0%) | **58/89 (65.2%)** |
| `AgentTimeoutError` | 33 | 34 |
| outros erros | 0 | 1 `VerifierTimeoutError` (`filter-js-from-html`) |
| aprovadas mesmo com timeout do agente | 7 | 11 |
| tempo total | 30.0 h | 27.8 h |
| mediana por tarefa | 15.4 min | 15.6 min |
| tokens de saída (mediana por tarefa / soma) | 22481 / 2.91 M | 39413 / 4.75 M |
| mediana de duração por pedido | 9.8 s | 5.8 s |

**Tarefa a tarefa (McNemar exato):** 9 tarefas passam só no Flash-Next e 10 só no Qwen4 Q6. O p é 1.0. Não há diferença.
- Só o Flash-Next: `db-wal-recovery`, `dna-insert`, `extract-elf`, `financial-document-processor`, `mteb-retrieve`, `openssl-selfsigned-cert`, `path-tracing`, `path-tracing-reverse`, `protein-assembly`.
- Só o Qwen4 Q6: `code-from-image`, `compile-compcert`, `git-multibranch`, `mailman`, `mcmc-sampling-stan`, `rstan-to-pystan`, `sam-cell-seg`, `sanitize-git-repo`, `schemelike-metacircular-eval`, `winning-avg-corewars`.

**Erros de formato do comando (contados em 16/12 com `scripts/format_errors.py`, dados em `results/tbench/format-errors.json`):** o `terminus-2` pede um JSON no texto, não uma tool call nativa. O JSON do Qwen4 Q6 foi inválido em 61 de 2520 passos (2.4%), em 13 tarefas. O do Flash-Next (`k2a`) foi inválido em 7 de 2098 (0.3%), em 7 tarefas. A tarefa `path-tracing-reverse` concentra 40 dos 61. As versões da Splash são diferentes, então a diferença pode não vir só do modelo.

**Ressalvas.**
- Cada tarefa roda uma vez (`-n 1`). O `db-wal-recovery` passou no smoke do Q6 e falhou nas 89. Uma diferença de 1 tarefa fica dentro do ruído.
- As duas rodadas diferem em mais de um fator: runtime, esforço, sampling e onde roda o Docker. O teste compara os dois braços como o usuário os roda, não um fator isolado.
- O Qwen4 Q6 gera 1.6× mais tokens de saída por tarefa. Mas cada pedido leva 5.8 s contra 9.8 s, e o tempo total fica 2 h menor.
- Em outubro, o `w1z` (Swift 1.5 MLX no mlx-serve) passou 58/89. O Qwen4 Q6 empata com os dois braços do Flash-Next.

### Memória do Studio com o Docker local

| medida | valor |
|---|---|
| amostras | 19748 (a cada 5 s, `logs/q6k-262144-t1.0-tb21-q6h-mem.jsonl`) |
| RSS máximo do servidor | 51.6 GB |
| memória wired máxima | 111.0 GB |
| memória comprimida máxima | 13.6 GB |
| memória livre mínima | ~0 GB |
| swap | 0.79 GB no começo e no fim, sem crescimento |
| disparos do GUARD | 0 |

A memória livre fica perto de zero na maior parte da rodada, porque o macOS usa a sobra como cache. O swap não cresceu e o GUARD não parou a fila. O Studio roda o Qwen4 Q6 e o Docker juntos sem pressão de memória. O Flash-Next (pack de ~92 GB) não foi testado assim, a pedido do usuário.

### LeanQwen: adiado (decisão do usuário, 14/12)

O usuário pediu para pular as 89 tarefas do LeanQwen por ora. O smoke do LeanQwen passou 5/5. A execução completa fica para o futuro.

Como foi pulado: o marcador `logs/done/m-tb-lqh` foi criado à mão com o texto `skipped-by-user-2026-12-14`. A fila trata a linha como feita e segue para `docker-quit`.

Para rodar no futuro (o rig precisa estar livre):

```bash
rm logs/done/m-tb-lqh logs/stage-m.done
CAMPAIGN_STAGES=m nohup caffeinate -i bash scripts/campaign.sh >> logs/campaign.log 2>&1 &
```

A fila só roda as linhas sem marcador: a linha `tb-lqh` e depois `docker-quit`. O smoke não roda de novo. Leva cerca de 25 h.
