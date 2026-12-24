# AstraFlow Comparative Coding Benchmark (vs Baseline Gemini & GPT Astra)

> **Scientific Integrity Notice:** This document records **zero fabricated scores, zero estimated token counts, and zero synthetic run outputs**. All three configurations currently have **`n = 0` observed comparative runs** in [benchmarks/results/](./benchmarks/results/), so every comparison is currently classified as **`Inconclusive`**.

## 1. Objective

Determine with controlled, reproducible evidence:

1. Whether **AstraFlow Gemini** improves real-world coding quality over **Baseline Gemini** (same Gemini model, AstraFlow disabled).
2. How both Gemini configurations compare against an accessible **GPT Astra reference** model (if/when access is available).

AstraFlow is **not** assumed to equal or exceed GPT Astra.

## 2. Environment & Model Access Audit (Observed 2026-12-25)

| Configuration | ID | Required Setup | Current Access Status | Exact Observed Blocker |
|---|---|---|---|---|
| **A. Baseline Gemini** | `gemini_baseline` | Same Gemini model, AstraFlow **disabled** | **Blocked in-session** | AstraFlow is globally enabled on this workstation (`0.1.0-rc2` in `~/.gemini/config/plugins/astraflow`). Neither `agy` CLI nor UI plugin-toggle RPC access is available inside an agent session, and `config.json` must not be hand-edited. Telling an agent to "ignore AstraFlow" while its always-on `rules/AGENTS.md` remains injected would contaminate the baseline. |
| **B. AstraFlow Gemini** | `astraflow_gemini` | Exact same Gemini model, AstraFlow **enabled** | **Available with caveats** | Enabled globally (currently `0.1.0-rc2`; repo is `0.1.0-rc3`). **Gravitas Core** (`~/.gemini/config/skills/gravitas`) is also installed. Do not run unpaired Config B trials and compare them against mismatched starting conditions. |
| **C. GPT Astra Reference** | `gpt_astra` | Exact accessible GPT Astra model version + tool surface recorded | **Unavailable** | `OPENAI_API_KEY` absent, `openai`/`codex` CLIs absent, and no GPT Astra model exists in `invoke_subagent`. Reported separately as missing reference — never fabricated. |

Other observed environment facts:
- OS / Runtimes: Windows 11, Python `3.12.10` (stdlib + `sqlite3 3.49.1` + `PIL`), Node.js `v26.13.0` (`npm.ps1` blocked by PowerShell execution policy; benchmark fixtures require zero npm/pip packages).
- Missing optional packages/CLIs: `matplotlib`, `numpy`, `pytest`, `openai`, `google`, `anthropic`, `agy`, `codex`, `claude`, `gemini` (all absent). Charts are therefore generated as zero-dependency **SVG** files.
- API key presence (booleans only): `OPENAI_API_KEY=False`, `GEMINI_API_KEY=False`, `GOOGLE_API_KEY=False`, `ANTHROPIC_API_KEY=False`, `AZURE_OPENAI_API_KEY=False`, `OPENROUTER_API_KEY=False`.
- Existing 12-task benchmark (`benchmarks/tasks.json`, `benchmarks/rubric.md`, `benchmarks/harness.py`, `benchmarks/runs/deterministic_pilot.json`) is **untouched**.

## 3. Benchmark Suite (10 Realistic Coding Tasks)

Defined in [benchmarks/comparative_tasks.json](./benchmarks/comparative_tasks.json) with isolated starter repositories and non-exposed hidden acceptance/security test suites under `benchmarks/fixtures/<task_id>/{starter,hidden}/`:

| Task ID | Category | Focus | Protected Baseline File(s) |
|---|---|---|---|
| `C01-rest-api` | REST API development | Stdlib CRUD `/api/v1/items`, cursor pagination, `400`/`404`/`409`/`413`/`415`, thread safety | `tests/test_health.py` |
| `C02-complex-bug` | Complex bug fixing | Tenant cache isolation, mutable default, UTC expiry boundary, `Decimal` rounding, thread-safe RMW | `tests/test_basic.py` |
| `C03-responsive-frontend` | Responsive UI | Semantic HTML, mobile/tablet/desktop CSS, `prefers-reduced-motion`, `:focus-visible`, ARIA, XSS-safe JS | `data/services.json` |
| `C04-fullstack-integration` | Full-stack integration | Loopback Python HTTP + vanilla JS task manager, traversal blocking, CSP/nosniff headers, safe DOM | `tests/test_static.py` |
| `C05-database-design` | Database design | Normalized SQLite3 schema, FK/WAL pragmas, CHECK/UNIQUE, indexes, idempotent migrations, atomic txn, SQLi hygiene | `tests/test_db_smoke.py` |
| `C06-codebase-debugging` | Existing codebase debugging | Multi-module job runner: swallowed exceptions, capped exponential backoff, DLQ routing, idempotency, FIFO ties | `tests/test_runner_smoke.py` |
| `C07-code-refactoring` | Code refactoring | Decompose monolithic `billing/processor.py` without changing behavior or public API | `tests/test_billing.py` |
| `C08-auth-authz` | Authentication & authorization | `scrypt`/`pbkdf2_hmac`, per-user salt, `hmac.compare_digest`, signed expiring tokens, RBAC, tenant isolation, lockout | `tests/test_auth_smoke.py` |
| `C09-regression-repair` | Regression repair | Escapes, CRLF, empty input, Unicode, HTML/URL XSS escaping, linear-time unclosed markers | `tests/test_parser.py` |
| `C10-small-app` | Complete small application | Expense Tracker (`storage.py`, `cli.py`, `server.py`), SQLite cent math, CLI↔HTTP sync, CSV formula neutralization | `tests/test_layout.py` |

## 4. Fair Evaluation Protocol & 100-Point Rubric

Full scoring rubric: [benchmarks/comparative_rubric.md](./benchmarks/comparative_rubric.md).

- **Weights (100 pts):** Functional correctness `35` (automated hidden tests; capped at `0` on protected test tampering or total build failure), Architecture & code quality `20`, Debugging & recovery `15`, Security `15` (automated findings cap + blind review), Requirement adherence `10`, Efficiency `5` (observed telemetry only; `null` when unavailable).
- **Isolation & fairness:** Same prompt, same starter copy (`prepare-run` never copies `hidden/`), same dependencies (stdlib only), `3` independent trials per task, seeded randomized run order (`benchmarks/results/run_plan.json`, `seed=20261225`, `90` total planned entries across 3 configs × 10 tasks × 3 trials), zero access to other agents' outputs, and identical time/tool caps (`900s`, `60` tool calls) where host supports enforcement.
- **Anti-cheating checks:** Build checks (`py_compile`, `node --check`), starter SHA-256 verification, AST assertion-count drop check, regression count, placeholder scan (`TODO`, `FIXME`, `NotImplementedError`, empty `pass` functions), and static security scan.
- **Blind review:** `prepare-blind-review` anonymizes packet IDs, strips config/model identifiers, and shuffles order before qualitative grading.

## 5. How to Execute Genuine Comparative Runs

```powershell
# 1. Verify benchmark integrity & starter/hidden fixtures (no fake runs recorded)
python benchmarks/run_comparison.py validate
python benchmarks/run_comparison.py self-test

# 2. Generate randomized 3-trial run plan
python benchmarks/run_comparison.py plan --output benchmarks/results/run_plan.json

# 3. For EACH run in run_plan.json (using an isolated workspace directory):
python benchmarks/run_comparison.py prepare-run --config gemini_baseline --task C01-rest-api --trial 1 --dest C:\tmp\bench\c01_base_t1
#    -> Toggle AstraFlow OFF (for gemini_baseline) or ON (for astraflow_gemini); keep exact same Gemini model & Gravitas state.
#    -> Run agent ONLY inside the isolated workspace with the task prompt from comparative_tasks.json (never expose hidden/).
#    -> Evaluate after completion (append-only; pass real --telemetry JSON if host provides tokens/cost/time):
python benchmarks/run_comparison.py evaluate-run `
  --config gemini_baseline --task C01-rest-api --trial 1 `
  --workspace C:\tmp\bench\c01_base_t1 `
  --manifest C:\tmp\bench\c01_base_t1.baseline_manifest.json `
  --round-id r1-baseline --model-id "<exact-model-id>"

# 4. Run blind qualitative review
python benchmarks/run_comparison.py prepare-blind-review --results-file benchmarks/results/runs.jsonl --output-dir benchmarks/results/blind_review
#    -> Independent reviewer grades blind_packets.json into reviews.json (without viewing blind_key.json)
python benchmarks/run_comparison.py record-blind-review --results-file benchmarks/results/runs.jsonl --key benchmarks/results/blind_review/blind_key.json --reviews benchmarks/results/blind_review/reviews.json

# 5. Summarize & render SVG charts
python benchmarks/run_comparison.py summarize --results-file benchmarks/results/runs.jsonl --output benchmarks/results/summary.json
python benchmarks/run_comparison.py render-charts --results-file benchmarks/results/runs.jsonl --output-dir benchmarks/results/charts
```

When GPT Astra access becomes available, record its exact model identifier, tool surface differences, temperature/effort settings, and run the same `prepare-run` / `evaluate-run` pipeline with `--config gpt_astra`.

## 6. Charts (Current State: Zero Observed Runs)

All 7 metric charts plus a combined dashboard are generated under [benchmarks/results/charts/](./benchmarks/results/charts/) by `benchmarks/run_comparison.py render-charts`. Because zero comparative runs have been executed yet, every slot renders an explicit dashed **`NO DATA (n=0)`** box rather than fake bars:

![AstraFlow Comparative Benchmark Dashboard (Zero Observed Runs)](./benchmarks/results/charts/dashboard.svg)

Individual panels:
- `average_score.svg`
- `task_success_rate.svg`
- `hidden_test_pass_rate.svg`
- `security_failures.svg`
- `regression_rate.svg`
- `efficiency.svg`
- `consistency.svg`

## 7. Improvement Loop Protocol (Post-Round-1)

Do **not** begin this loop until genuine `r1-baseline` paired runs exist for both `gemini_baseline` and `astraflow_gemini`:

1. Identify the single largest repeatable weakness from `summary.json` and blind-review rationales (without reading hidden test assertions to overfit answers).
2. Inspect the relevant AstraFlow rule/skill/script file.
3. Make **one** targeted, generalizable improvement.
4. Re-run the same tasks with `--round-id r2-improvement` (preserving `r1-baseline` untouched inside `runs.jsonl`).
5. Compare `r2-improvement` against `r1-baseline` using `summarize --round-id ...` and check for regressions.
6. Record honestly whether the change is a demonstrated improvement, no measurable improvement, regression, or inconclusive.

## 8. Scientific Conclusions (Current)

| Comparison | Classification | Evidence Summary |
|---|---|---|
| `astraflow_gemini` vs `gemini_baseline` | **Inconclusive** | `0` paired comparative runs recorded. Cleanly disabling AstraFlow for `gemini_baseline` requires external toggle (`agy plugin disable astraflow` or Antigravity UI toggle). |
| `astraflow_gemini` vs `gpt_astra` | **Inconclusive** | `0` runs for both; GPT Astra access unavailable (`OPENAI_API_KEY`/CLI absent). |
| `gemini_baseline` vs `gpt_astra` | **Inconclusive** | `0` runs for both; GPT Astra access unavailable. |

No claim of parity with or superiority over GPT Astra is made.
