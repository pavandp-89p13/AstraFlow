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
- **Failures found & root causes:**
  1. `test_read_only_clears_write_scope`: `intent.py` matched `review` instead of `security-review` on `"vulnerabilities"` because regex only matched singular `vulnerability`. **Fix:** updated regex to `r"\bvulnerabilit(?:y|ies)\b"`.
  2. `test_scope_rejects_traversal_absolute_reserved_and_sensitive`: `contract_draft.py` allowed `config/.env.production` because `.env.` prefix check only checked full relative path, not `leaf`. **Fix:** added `leaf.startswith(".env.")` and `"/.aws/" in f"/{lower}"`.

## M1/M2 — Post-Fix Regression Run (2026-12-24)

- **Command:** `python -m unittest discover -s tests -v`
- **Result:** PASS — `Ran 35 tests in 5.686s — OK`

## M3 — Deterministic Script Pilot Run 1 & 2 (2026-12-24)

- **Run 1:** `python benchmarks/harness.py pilot-deterministic --output benchmarks/runs/deterministic_pilot.json`
  - **Result:** 8/12 passed (4 failed: `B01`, `B02`, `B06`, `B08`).
  - **Root causes fixed:**
    1. `B01`/`B06`: `plan.py` ignored `intent["referenced_paths"]` when counting files -> updated to count union of caller `--files` and referenced paths.
    2. `B02`: `intent.py` checked `plan`'s `architecture` keyword before `research`'s `explain this codebase` -> moved `research` rule before `plan`.
    3. `B08`: `"without publishing or pushing a public release"` triggered high-risk negated keywords -> added strict local `without ...` negation guard (no commas allowed) for risk hits only (never for injection or destructive commands).
- **Run 2:** `python benchmarks/harness.py pilot-deterministic --output benchmarks/runs/deterministic_pilot.json`
  - **Result:** 12/12 passed (`pass_rate: 1.0`, `is_live_llm_benchmark: false`, `tokens_used: null`).
- **Regression suite:** `python -m unittest discover -s tests -v` -> `Ran 40 tests in 3.894s — OK`.

## M4/M5 — Full Suite, Hardening, Packaging & Live Diagnostics (2026-12-24)

| Check | Command | Exit | Result | Observed Output |
|---|---|---|---|---|
| Full unit/integration/hardening/packaging suite | `python -m unittest discover -s tests -v` | 0 | PASS | `Ran 54 tests in 3.865s — OK` |
| Live AstraFlow doctor | `python plugin/astraflow/skills/astraflow/scripts/doctor.py --workspace . --strict` | 0 | PASS | `status: "ok"`, `kernel_rule_bytes: 1639`, `competing_hooks_json_present: false`, `gravitas.mode: "gravitas-core"`, `runtime_hook_enforcement: false`, `state_health: "absent"` |
| Benchmark spec validation | `python benchmarks/harness.py validate` | 0 | PASS | `valid: true`, `task_count: 12` |
