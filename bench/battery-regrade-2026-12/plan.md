> Current status: see [campaign.yaml](campaign.yaml).

# Reavaliação da bateria de dezembro com o corretor corrigido (2026-12-23)

**Pergunta:** quanto mudam as notas de HumanEval e LiveCodeBench de dezembro com o corretor corrigido, e algum veredito muda?

## Defeitos

1. **HumanEval.** O `bench2.py` executava só o código da resposta. O harness oficial executa o prompt antes. Uma resposta que usa um import ou uma função auxiliar do prompt (`poly`, `encode_cyclic`, `encode_shift`) falhava com `NameError`. O `regrade_humaneval.py` da engine-updates-2026-10 recupera só os imports.
2. **LiveCodeBench.** Dois testes do dataset contradizem o enunciado. O teste 41 do `abc397_d` espera `3 0`, mas `x` e `y` são positivos. O teste 2 do `3442` tem valores até -999, mas o mínimo é 1.

## Correção

- `tools/local-llm-bench-m4-32gb/scripts/bench2.py`: `humaneval_program` põe o prompt antes da resposta. `LCB_INVALID_TESTS` lista os dois testes que o corretor pula.
- Testes: `tests/test_humaneval_grader.py` e `tests/test_lcb_runner.py`, no submódulo.

## Método

[`scripts/regrade_battery.py`](scripts/regrade_battery.py) repete a correção das respostas gravadas em `bench/*-2026-12/results/battery/t1/`. Nenhum modelo roda de novo. No LiveCodeBench, ele repete só os dois problemas afetados.

```bash
uv run --python 3.12 --with datasets --with requests python bench/battery-regrade-2026-12/scripts/regrade_battery.py --json bench/battery-regrade-2026-12/results/regrade.json
```
