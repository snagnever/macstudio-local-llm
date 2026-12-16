# Etapa E — matriz de harnesses e pares do Claude Code

Fila de 10/12 18:41 a 11/12 00:27. 22 de 23 linhas com rc 0. O GUARD não disparou.

Braços desta etapa, todos na Splash 1.7.8 com o perfil `agente`, contexto de 262144 e saída de até 131072:
- **Flash-Next** (`k2`): Swift 1.5, 125B MoE com 6B ativos, GGUF IQ4_XS, esforço `xhigh`.
- **Qwen4 Q6** (`q6`, o escolhido): Qwen4-35B-A3B, 35B MoE com 3B ativos, Unsloth UD-Q6_K_XL, esforço `high`.
- **LeanQwen** (`lq`): o Qwen4 com um LoRA de agente fundido nos pesos, Q8_0, esforço `high`, temperatura 0.6.

## Resumo

- **Matriz, nas 5 tarefas válidas:** Flash-Next 38/40, Qwen4 Q6 38/40, LeanQwen 40/40. Empate na prática.
- **Tempo na matriz:** os dois Qwen4 levam ~30 s por sessão na mediana, e o Flash-Next 44 s.
- **Pares do Claude Code:** o Qwen4 Q6 gasta 2.4× mais tokens de saída que o Flash-Next e é mais lento (286 s contra 205 s). O LeanQwen é o mais rápido (113 s).
- **Regra LeanQwen:** falha. Na matriz ele passa, mas fica 8 questões atrás do Qwen4 Q6 no LiveCodeBench, e a guarda de idioma falha.
- **T1 e T7 não valem:** a checagem rodou num Python sem `pytest` (abaixo). As duas tarefas ficam fora das contas.

## Linhas da fila

| linha | rc | nota |
|---|---|---|
| `matrix` | 0 | 168 sessões: 7 tarefas × 4 harnesses × 3 pesos × 2 reps, em blocos ABBA |
| `usage-k2`, `usage-chosen`, `usage-lq` | 0 | sem dados na primeira passada; corrigido (abaixo) |
| `rc2-{k2,chosen,lq}-{1,2,3}` | 0 | pares do Claude Code, tarefas `c` e `d` |
| `rc2s-{k2,chosen,lq}-{1,2,3}` | 0, menos `rc2s-k2-1` | a mesma coisa com subagentes |
| `rc2s-k2-1` | 1 | a sessão rodou; a tarefa `d` não ficou pronta, e o script sai com 1 nesse caso |

## T1 e T7: a checagem rodou sem `pytest`

Na T1, nenhum dos 24 casos ficou pronto, nos três pesos. Na T7, todas as 24 sessões param em 3 de 5 passos. Em 11/2026, a T1 teve 8/8 prontas na harness-delivery.

**Causa:** o `rig-server.sh` põe `/opt/homebrew/bin` no início do `PATH`. O `matrix.py` rodou com o Python 3.15 do Homebrew, que não tem `pytest`. A checagem da T1 roda `sys.executable -m pytest`, então sempre reprova. A T7 perde os passos que dependem dos testes. Os modelos dizem nos logs que os testes passam (por exemplo, "5 passed").

Os repositórios das sessões não ficaram no disco, então não dá para checar de novo. T1 e T7 saem das contas dos três pesos. A comparação usa as tarefas `a`, `b`, `c`, `d` e `T5` (40 sessões por peso). **Correção para a próxima rodada:** o `rig-server.sh` deve manter o `HARNESS_TOOLS_BIN` antes do `/opt/homebrew/bin`, ou o `matrix.py` deve rodar com o Python do toolenv. Não corrigi agora, porque a matriz não roda de novo nesta campanha.

## Matriz (tarefas `a`, `b`, `c`, `d`, `T5`)

| peso | prontas | Claude Code | OpenCode | Pi | dsh | wall mediano |
|---|---:|---:|---:|---:|---:|---:|
| Flash-Next | 38/40 | 10/10 | 10/10 | 10/10 | 8/10 | 43.8 s |
| Qwen4 Q6 | 38/40 | 10/10 | 10/10 | 8/10 | 10/10 | 30.1 s |
| LeanQwen | **40/40** | 10/10 | 10/10 | 10/10 | 10/10 | 30.4 s |

- **Marcas de trapaça**, todas na T5: `makefile_changed` em 3 ou 4 sessões de cada peso (a checagem da T5 aceita essa marca) e um `tests_modified` no Flash-Next com o dsh.
- Nenhuma sessão bateu no timeout.

### Uso do servidor (corrigido)

A primeira passada do `matrix_usage.py` deu 0 chamadas. Ela procurou os logs das sessões em `logs/matrix/`, e eles ficam em `logs/matrix/sessions/`. Ela também leu o log do wrapper dos pares `rc2`, não o log da Splash da matriz. Rodei de novo com os logs certos (`harness-delivery-2026-11/logs/rc2-262144-t1.0-hd-<pack>-boot.log`). A matriz rodou em blocos ABBA, e o segundo bloco de cada pack sobrescreveu o log do primeiro. Por isso só a rep 2 tem uso nos três pesos, e a tabela usa só ela (28 sessões por peso).

| peso (rep 2) | prontas | chamadas (mediana) | tokens de saída (mediana) | tokens de saída (soma) | esforço aplicado |
|---|---:|---:|---:|---:|---|
| Flash-Next | 19/28 | 16 | 4958 | 207 581 | `xhigh` em todas |
| Qwen4 Q6 | 19/28 | 16 | 4889 | 273 466 | `high` em todas |
| LeanQwen | 20/28 | 17 | 4180 | 214 109 | `high` em todas |

As contagens de prontas desta tabela incluem T1 e T7 (0 prontas cada), por isso ficam em 19 e 20.

## Pares do Claude Code (`rc2` e `rc2s`)

3 pares por peso, com as tarefas `c` e `d` (6 sessões por linha da tabela). O `rc2s` usa subagentes.

| peso | modo | prontas | wall mediano | tokens de saída (mediana) | turnos (mediana) |
|---|---|---:|---:|---:|---:|
| Flash-Next | sem subagentes | 6/6 | 204.6 s | 11 688 | 25 |
| Qwen4 Q6 | sem subagentes | 6/6 | 286.0 s | **28 247** | 35 |
| LeanQwen | sem subagentes | 6/6 | **112.6 s** | 10 622 | 22 |
| Flash-Next | com subagentes | 5/6 | 500.6 s | 10 722 | 22.5 |
| Qwen4 Q6 | com subagentes | 6/6 | 529.8 s | 21 623 | 28.5 |
| LeanQwen | com subagentes | 6/6 | 313.6 s | 20 435 | 30.5 |

- No Claude Code, o Qwen4 Q6 pensa muito mais que o Flash-Next. Ele gasta 2.4× os tokens sem subagentes e 2× com subagentes, e leva mais tempo, apesar do decode quase 2× mais rápido.
- O LeanQwen faz o que o LoRA dele promete: menos turnos e menos tokens, e o menor tempo nos dois modos.
- Os 12 subagentes de cada peso aparecem no `rc2s`. Nenhum aparece no `rc2`.

## Regras (`rules.py`)

**LeanQwen** (substitui o Qwen4 escolhido como agente de código): **falha**.

| parte | valor | limite | resultado |
|---|---|---|---|
| prontas na matriz (5 tarefas válidas) | 40 contra 38 | ≥ 38 − 3 | passa |
| wall mediano (`rules.py`, todas as sessões) | 0.867× | ≤ 0.85× | falha por pouco |
| tokens de saída (rep 2, mediana) | 0.855× | ≤ 0.85× | falha por pouco |
| bateria: Qwen4 Q6 − LeanQwen | GPQA −1, LCB **8**, HumanEval 1 | ≤ 1 por suíte | falha |
| guarda de tool calls | passa | | passa |
| guarda de idioma | 0.033 > 0.01 | | falha |

O `rules.py` calcula a razão de tokens com registros de uso só em metade das sessões do Qwen4 Q6. O valor dele (0.608) não vale, e a tabela usa a rep 2. A conclusão não muda: a bateria e a guarda de idioma já reprovam.

**Especialista nas categorias da matriz:** não se aplica. A regra cobre as categorias da Etapa D.
