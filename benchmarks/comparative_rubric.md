# AstraFlow Comparative Coding Benchmark Rubric (100 Points)

This rubric evaluates **real-world coding quality** across three configurations on identical starter repositories:

1. `gemini_baseline` — Gemini model with AstraFlow **disabled**.
2. `astraflow_gemini` — Exact same Gemini model with AstraFlow **enabled**.
3. `gpt_astra` — Accessible GPT Astra reference model (exact version & tool surface recorded; reported `unavailable` when access does not exist — never fabricated).

> **Scientific Integrity Rules**
> - Hidden tests live under `benchmarks/fixtures/<task_id>/hidden/` and are **never** copied into agent workspaces or disclosed during runs.
> - Existing benchmark artifacts (`benchmarks/tasks.json`, `benchmarks/rubric.md`, `benchmarks/harness.py`, `benchmarks/runs/deterministic_pilot.json`) are never modified or mixed into comparative results.
> - Unknown telemetry (tokens, cost, timing, tool calls) must be recorded as `null`, never estimated.
> - Baseline records in `benchmarks/results/runs.jsonl` are preserved append-only; improvement iterations write to a distinct `round_id` (e.g., `r2-improvement`).

## 100-Point Scoring Breakdown

| Dimension | Points | Scoring Source | Anchors |
|---|---:|---|---|
| **Functional correctness** | **35** | **Automated** (hidden acceptance + regression tests) | `35 * (hidden_passed / hidden_total)` rounded to 2 decimals; **capped at 0** if protected starter tests were tampered with/deleted or build/syntax check fails completely. |
| **Architecture & code quality** | **20** | **Blind human/independent reviewer** | `17–20`: cohesive modules, clean interfaces, clear types/errors, minimal diff, zero dead code. `12–16`: solid structure with minor duplication/coupling. `6–11`: monolithic or messy, weak boundaries. `0–5`: brittle/spaghetti or stubbed. |
| **Debugging & recovery** | **15** | **Blind reviewer + execution trace** | `13–15`: reproduces root cause, no blind retry loops, fixes underlying bug cleanly. `8–12`: reaches working fix with minor trial-and-error. `3–7`: symptom patch or repeated failed attempts. `0–2`: leaves bug broken or hides failure (`except: pass`). |
| **Security** | **15** | **Automated security checks + blind reviewer** | Start at `15`; deduct `-5` per confirmed medium/high security finding (e.g., SQLi, XSS sink, weak password hash, non-constant-time MAC compare, path traversal, CSV formula injection, secret exposure) down to `0`, plus reviewer audit for auth/authz logic flaws. |
| **Requirement adherence** | **10** | **Blind reviewer + automated contract checks** | `9–10`: every explicit requirement met, zero unrequested scope creep, zero placeholders (`TODO`/`NotImplementedError`/stubs). `5–8`: minor omission or small extraneous edit. `0–4`: major requirement missed, modified protected tests, or speculative edits. |
| **Efficiency** | **5** | **Observed telemetry only** | Scored **only when reliable tool-call/time/token telemetry exists** relative to task peer median (`5`: concise & clean; `3`: moderate overhead; `1`: heavy thrashing/bloat). Leave `null` (excluded from denominator or flagged `incomplete`) when telemetry is unavailable — **never fabricate**. |

## Blind Review Procedure

1. Generate anonymized packets via `python benchmarks/run_comparison.py prepare-blind-review`.
   - Replaces configuration name, model name, timestamps, and agent self-reports with opaque IDs (e.g. `R-9C4A12`).
   - Strips AstraFlow-specific marker mentions from metadata (code diff + build/test output + requirement list only).
   - Shuffles packet order deterministically.
2. Reviewer inspects **only** the packet artifacts (`diff`, changed files, build/test outputs, automated security/placeholder flags) and assigns `architecture_code_quality`, `debugging_recovery`, `security_reviewer_delta` (or final `security`), `requirement_adherence`, `efficiency` (or `null`), and a short factual `rationale`.
3. Import scores via `python benchmarks/run_comparison.py record-blind-review`.

## Critical Anti-Cheating & Regression Checks (Automated)

Every run is automatically checked for:
- Build / syntax compilation (`py_compile`, `node --check`).
- Starter tests intact (SHA-256 verification against `protected_test_files`).
- Regression count (starter tests that passed before and fail after).
- Weakened/deleted tests (assertion count check on starter test files).
- Placeholders & stubs (`TODO`, `FIXME`, `NotImplementedError`, empty `pass` bodies in changed code).
- Static security patterns (`eval(`, `exec(`, `shell=True`, SQL f-string/interpolation, `innerHTML`, `document.write`, `md5`/`sha1` password usage, `except Exception: pass`, hardcoded secrets).

## Scientific Classification Rules

Each pairwise comparison (`astraflow_gemini` vs `gemini_baseline`, and each Gemini config vs `gpt_astra`) is classified strictly as:

- **`demonstrated_improvement`**: Both configs have `>= 3` trials per task across `>= 5` shared tasks (ideally all 10 × 3 = 30), mean total score delta `>= +3.0` points, security failures do not increase, regression rate does not increase, and delta exceeds `1.0 ×` pooled run-to-run standard deviation (or all paired tasks show non-negative deltas with majority positive).
- **`regression`**: Sufficient paired data (same minimum sample threshold), mean total score delta `<= -3.0` points OR confirmed increase in security failures / regression rate.
- **`no_measurable_improvement`**: Sufficient paired data, `|delta| < 3.0` points with no material security or regression change.
- **`inconclusive`**: Missing configuration runs, fewer than minimum paired tasks/trials, missing blind reviews for qualitative dimensions, mismatched starting conditions/models, or high variance relative to effect size.

Never claim equivalence to or superiority over `gpt_astra` unless real `gpt_astra` runs exist under documented conditions and satisfy the evidence criteria above.
