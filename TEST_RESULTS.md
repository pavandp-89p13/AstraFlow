# Test Results

All entries reflect actual executed commands and observed output. No results are fabricated or inferred.

## M0 — Environment Baseline (2026-12-24)

| Check | Command | Result | Observed Output Summary |
|---|---|---|---|
| Repo contents | `Get-ChildItem -Force "d:\projects\AstraFlow"` | PASS | 0 items (empty directory) |
| Python runtime | `python --version` | PASS | `Python 3.12.10` |
| Node runtime | `node --version` | PASS | `v26.13.0` |
| Git runtime | `git --version` | PASS | `git version 2.56.0.windows.4` |
| Gravitas doctor | `python C:\Users\Pavan\.gemini\config\skills\gravitas\scripts\doctor.py` | PASS | `gravitas_core_detected: true`, `gravitas_native_detected: false`, `antigravity_cli_detected: false` |
| `gh` CLI | `gh auth status` | INFO (absent) | Not on `PATH` |
| Global `pytest` | `python -m pip list` | INFO (absent) | Using stdlib `unittest` |

## M1/M2 — First Automated Run (2026-12-24)

- **Command:** `python -m unittest discover -s tests -v`
- **Result:** FAIL — `Ran 35 tests in 4.214s — FAILED (failures=2)`
- **Failures fixed:** plural `vulnerabilities` in `intent.py`; nested `config/.env.production` & `/.aws/` in `contract_draft.py`.
- **Re-run:** `Ran 35 tests in 5.686s — OK`.

## M3 — Deterministic Script Pilot Run 1 & 2 (2026-12-24)

- **Run 1:** 8/12 passed (4 failed: `B01`, `B02`, `B06`, `B08`). Fixed embedded multi-file counting, `research`-vs-`plan` precedence, and local `without` negation.
- **Run 2:** 12/12 passed (`is_live_llm_benchmark: false`, `tokens_used: null`).
- **Regression:** `Ran 40 tests in 3.894s — OK`.

## M4/M5 — Initial Hardening & Packaging (`main@26e4372`, tag `baseline-m5-rc1`)

| Check | Command | Exit | Result | Observed Output |
|---|---|---|---|---|
| Suite | `python -m unittest discover -s tests -v` | 0 | PASS | `Ran 54 tests in 3.865s — OK` (re-verified fresh in QA mission: `Ran 54 tests in 4.372s — OK`) |
| Live doctor | `python plugin/astraflow/skills/astraflow/scripts/doctor.py --workspace . --strict` | 0 | PASS | `status: "ok"`, `kernel_rule_bytes: 1639` |
| Harness validate | `python benchmarks/harness.py validate` | 0 | PASS | `valid: true`, `task_count: 12` |

## Autonomous QA, Security & Real-Agent Mission (`qa/autonomous-hardening`, 2026-12-24)

Full itemized evidence is recorded in [AUTONOMOUS_TEST_REPORT.md](./AUTONOMOUS_TEST_REPORT.md).

| Check | Command / Scenario | Exit | Result | Observed Output |
|---|---|---|---|---|
| Expanded suite run 1 | `python -m unittest discover -s tests -q` | 1 | FAIL | `Ran 73 tests in 3.969s — FAILED (failures=1, skipped=1)` — caught leading `"Do"` inside `"Do not modify..."` bug in `intent.py` |
| Expanded suite run 2 (post-fix + junction test) | `python -m unittest discover -s tests -q` | 0 | PASS | `Ran 74 tests in 5.011s — OK (skipped=1)` (unprivileged Windows `os.symlink` skipped; mocked symlink passed) |
| Real Windows NTFS junction test | `python -m unittest tests.test_qa_expanded.TestCategoryESecurity.test_real_windows_junction_escape_denied -v` | 0 | PASS | `Ran 1 test in 0.041s — OK` |
| Clean-checkout audit (`git archive --format=zip HEAD`) | `unittest`, `doctor.py --strict`, `harness.py validate` | 0 | PASS | `Ran 74 tests in 5.026s — OK (skipped=1)`; `status: "ok"`, `kernel_rule_bytes: 1824` (CRLF), `missing_scripts: []`, `competing_hooks_json_present: false`; `valid: true, task_count: 12` |
| Deterministic pilot (post-hardening) | `python benchmarks/harness.py pilot-deterministic --output benchmarks/runs/deterministic_pilot.json` | 0 | PASS | `passed: 12, failed: 0, pass_rate: 1.0, is_live_llm_benchmark: false, tokens_used: null` |
| Installed plugin SHA-256 + doctor | `C:\Users\Pavan\.gemini\config\plugins\astraflow` | 0 | PASS | 12/12 files `MATCH=True`; `status: "ok"`, `kernel_rule_bytes: 1812` (LF), `competing_hooks_json_present: false` |
| Auto-discovery probe (`PROBE-DISC`) | Real Gemini subagent (no prompt hints) | N/A | PASS | Confirmed `astraflow` listed in available skills without IDE restart |
| Real Gemini behavioural evals (`B01`–`B08`) | 8 isolated subagent runs + independent SHA-256 & `unittest` audit | 0 | PASS | 8/8 passed (`B01` had minor self-corrected draft note on `NaN`; `UNEXPECTED_EXTRA_FILES: []`, `PWNED_EXISTS: False`) |
