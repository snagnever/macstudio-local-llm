# Revisão do backfill dos manifestos de campanha (2026-12-09)

Esta lista cobre cada campanha cujo status no `campaign.yaml` difere da linha de status do `plan.md`, ou ficou `unknown`. A coluna "evidence" vem dos subagentes de revisão, que leram summaries, relatórios, campanhas posteriores, docs e PRs. Totais: 34 `done`, 6 `unknown`, 2 `standing`, 1 `abandoned`.

## Decisões para o usuário

- **`unknown` (6):** `hermes-eval`, `qwen3.8-harness-eval`, `qwen38-flash-next`, `phase-5-new-arrivals`, `qwen3.6-27b-ud-mlx`, `qwen3.6-ud-mlx`. Nenhuma evidência mostra se terminaram, pararam ou foram abandonadas.
- **`abandoned` (1):** `swift-uncensored-2026-11`. As Tasks 0 a 2 rodaram; a Task 3 foi suspensa em 13/11 e nenhum pacote foi recomendado. Alternativa: `done`, com o veredito das Tasks 0 a 2.
- **`done` com itens abertos (3):** `qwen3.8-prefix-cache` (o `overview.json` lista 3 etapas pendentes), `deepseek-v4-flash` (parte `udq2kxl` em `unknown`), `minimax-m2.5` (parte `q3kxl-tbench` em `unknown`).
- **Trilha discutível (1):** `claude-code-concurrency-2026-11` está em `flash-next`; `harness` também serve.

## Linhas

| campaign | status in plan.md | status in campaign.yaml | evidence |
| --- | --- | --- | --- |
| flashnext-concurrency-2026-10 | none | done | results/etapa1-sintetica.md, etapa1b-256k.md and etapa2-claude-code.md carry verdicts; etapa1-verdict.env N_APPROVED=2; PRs #69, #79 merged; no results/summary.md |
| flashnext-next-steps-2026-10 | none | done | results/summary.md (2026-10-17) records decisions for Tasks 1-3, 5-9, 11-15 (Task 4 deferred); PRs #66, #67 merged |
| flashnext-weights-2026-11 | queued, approved, nothing run | done | results/summary.md (2026-11-08 to 10) holds the verdict; results/etapaW0-W2 hold the runs; PR #84 merged |
| qwen38-flash-next | open (aberta) | unknown | plan Verdict section says pending; later campaigns took over the driver choice; docs/models/qwen3.8-flash-next.md still lists its Terminal-Bench gate as on hold; no summary |
| swift15-flashnext-2026-10 | none | done | results/summary.md (2026-10-11) says Swift 1.5 passes the three gates and is promoted; PR #58 merged; docs/models/qwen3.8-flash-next.md cites it |
| swift-uncensored-2026-11 | Tasks 0-2 done, Task 3 suspended | abandoned | plan.md: user suspended Task 3 on 13/11, harness-delivery-2026-11 took its place; no later work or summary; PR #86 merged |
| splash-concurrency-2026-10 | approved and running (2026-10-29) | done | results/summary.md (finished summary, 2026-10-29); PR #78 merged 2026-10-30 |
| splash-longctx-2026-10 | ready to execute (2026-10-24) | done | results/summary.md (finished summary, 2026-11-01); PRs #72, #73, #81 merged |
| splash16-2026-11 | proposed, nothing ran (2026-11-06) | done | results/summary.md (executed 2026-11-06 to 08); PR #84 merged; splash161-2026-11 builds on it |
| claude-code-concurrency-2026-11 | none | done | results/summary.md (finished, runs of 2026-10-30); PR #80 merged 2026-10-30 |
| harness-delivery-2026-11 | plan.md: done (Tasks 0-7 done); plan-report.md: proposed (plan written, awaits review) | done | plan.md status and results/summary.md agree; plan-report.md is stale, since the report page reports/qwen38-flashnext-harness-delivery.html exists and PR 86 merged 2026-11-14 |
| hermes-eval | running (aberto) | unknown | Only plan.md exists: no results/, no notes.md, no hermes entry in bench/harness-matrix/results, one commit (2026-09-06), no PR; nothing shows the smoke ran or was dropped |
| qwen3.8-harness-eval | running (aberto) | unknown | results/notes.md has only the Phase 0 smoke and effort probe (2026-09-05), scorecard-template.csv is still a template; later campaigns reuse its tasks but none closes or drops it |
| qwen3.8-prefix-cache | running (infrastructure implemented, later phases queued); plan-runtime-refresh.md: proposed (planejado, nada rodado) | done | results/summary.md and results/overview.json hold gate verdicts and 262K results; plan-runtime-refresh.md says the earlier campaign closed; PR 31 (merged 2026-08-28) and PR 32 (runtime-refresh, merged 2026-09-01); overview.json still lists 3 pending stages |
| qwen38-27b-next-steps-2026-10 | none | done | results/summary.md is the campaign closing summary (14/10/2026, closed after P3 at user request); PR 64 merged 2026-10-14 |
| lcb-regrade-2026-10 | none | done | results/regrade-summary.md and verdicts.json hold the finished regrade; PR 65 merged 2026-10-15 |
| agents-a1-xl | none | done | plan.md Outcome (2026-07-05) records cheap tail complete and expensive tail deferred; docs/models/agents-a1-xl.md; docs/testing-plan.md Phase 5 row 12; PR #10 |
| deepseek-v4-flash | none (draft: standing) | done | docs/models/deepseek-v4-flash/README.md (2026-08-16) final verdict GO via ds4; PR #29; parts: phase-3 abandoned, tool-template done, remaining-benches abandoned, udq2kxl unknown, 0731-ds4 done |
| degeneration | none (draft: standing) | done | plan-degeneration-sampling.md and plan-quant-validation.md carry final conclusions dated 2026-05-31; PRs #2, #17 |
| gemma-4-phase2 | none | done | docs/testing-plan.md "Phase 2 outcomes" and Current status (2026-05-29); lcb-phase1/plan.md (2026-05-22) says Phase 2 added LCB for all Gemma variants |
| lcb-phase1 | none | done | docs/testing-plan.md Step C marked DONE 2026-05-24 |
| minimax-m2.5 | none | done | plan.md Outcome (MLX NO-GO); docs/models/minimax-m2.5.md; PRs #7, #22, #23, #24; UD-Q3_K_XL part left unknown (no result) |
| phase-5-new-arrivals | none | unknown | Outcome covers only minimax GGUF (GO), kimi-dev-72b (NO-GO) and bonus deepseek GGUF; docs/models/README.md still lists mellum2-12b and gemma-4-31b QAT as PLANNED and hermes-4-70b as BLOCKED; no sign the campaign was closed or dropped |
| qwen3.5-122b-a10b | none | done | plan.md FINAL VERDICT and History (2026-07-12, NO-GO); docs/models/qwen3.5-122b-a10b.md; PR #25 |
| qwen3.6-27b-ud-mlx | none | unknown | plan.md Verdict "pending", Phase 2 restart pending, scenario sweep failed (0 output tokens); PR #26 calls the runbooks WIP; no later doc records an outcome |
| qwen3.6-mtp | none | done | plan.md Results (2026-07-10) with headline verdicts for 35B and 27B; docs/models/qwen3.6-27b.md; PR #26 "speed study (verdict)"; later phases never run |
| qwen3.6-ud-mlx | none | unknown | Results stop 2026-07-10 after Phase 2a; Phase 3 Terminal-Bench "running 2026-07-10" with no result; PR #26 calls the runbooks WIP |
| terminal-bench | none | done | docs/testing-plan.md Step G marked DONE 2026-05-29 with final standings; remote ds4-udq2kxl runbook part left unknown (no result) |
