# AstraFlow Roadmap

Status legend: `NOT STARTED` | `IN PROGRESS` | `BLOCKED` | `NEEDS MANUAL TESTING` | `COMPLETE`

## M0 — Repository and Architecture Verification
- **Status:** COMPLETE
- **Acceptance Criteria:**
  1. [x] Empty repo & environment inspected (OS, shell, Python, Git, `gh`, `agy`, Gravitas Core/Native).
  2. [x] Missing `ASTRAFLOW_RESEARCH.md` explicitly noted and replaced with sourced public/local findings.
  3. [x] `PROJECT_STATUS.md`, `ROADMAP.md`, `ARCHITECTURE.md`, `TEST_RESULTS.md`, `BENCHMARK_RESULTS.md`, `CHANGELOG.md`, `KNOWN_LIMITATIONS.md` created.
  4. [x] Architecture uses companion plugin layout with no competing hooks and honest Core-only framing.

## M1 — Build the Core AstraFlow Skill
- **Status:** COMPLETE
- **Acceptance Criteria:**
  1. [x] `plugin/astraflow/plugin.json` valid manifest; `rules/AGENTS.md` concise (1,812 bytes LF / 1,824 bytes CRLF); `skills/astraflow/SKILL.md` valid frontmatter with progressive disclosure to `references/`.
  2. [x] Scripts implemented with Python stdlib only: `intent.py`, `plan.py`, `contract_draft.py`, `budget.py`, `doctor.py` (+ shared `gravitas_bridge.py`).
  3. [x] Supports goal framing, ambiguity detection + focused questions, facts/assumptions/unknowns separation, proportional planning (`direct`/`compact`/`deep`/`replan`), progress tracking, completion detection, and failure-retry circuit breaking.
  4. [x] Simple tasks stay `direct` (no unnecessary ceremony).
  5. [x] Automated unit & CLI tests pass for every script.

## M2 — Gravitas Integration
- **Status:** COMPLETE
- **Acceptance Criteria:**
  1. [x] `gravitas_bridge.py` detects `gravitas-native`, `gravitas-core`, and `core-only` modes accurately (including `import_manifest.json`, `config.json` overrides, and `hooks.json` presence).
  2. [x] Reads active `.gravitas/sessions/<task-id>/` contract, state, evidence count, and failures safely (read-only).
  3. [x] Zero duplicate `hooks.json`, zero competing ledger or Stop gate.
  4. [x] Malformed JSON/JSONL, missing files, invalid paths, and unreadable states fail safely with explicit warnings (never silent success).
  5. [x] Integration tests cover both live environment detection and isolated temp fixtures simulating Native, Core, Core-only, and malformed states.

## M3 — Benchmark and Evaluation System
- **Status:** NEEDS MANUAL TESTING
- **Acceptance Criteria:**
  1. [x] `benchmarks/tasks.json` defines all 12 benchmark categories.
  2. [x] `benchmarks/rubric.md` defines objective independent grading criteria.
  3. [x] `benchmarks/harness.py` validates specs, runs deterministic script pilot, records real live runs, compares configurations, and refuses fabricated metrics (`null` when unavailable).
  4. [x] Deterministic script pilot executed and improved from 8/12 to 12/12 via root-cause fixes.
  5. [ ] Live multi-configuration Antigravity/Gemini model comparisons (`default`, `gravitas`, `astraflow`) executed and evaluated against thresholds (no paid APIs invoked without approval).

## M4 — Hardening and Compatibility
- **Status:** COMPLETE
- **Acceptance Criteria:**
  1. [x] Tests verify Windows paths (backslashes, spaces, drive letters, reserved names), missing dependencies, oversized/invalid/control-char inputs, malformed/non-UTF8 JSON/JSONL, interrupted/resumed state, repeated/concurrent session isolation, untrusted repo instruction flagging, path-traversal/sensitive-file scope blocking, and destructive command gating.
  2. [x] Security review verifies no secret leakage, no `shell=True`/`eval`/`exec`/`os.system`/`pickle`, and no overwriting of user files.
  3. [x] All hardening & regression tests pass (74 run: 73 passed, 1 OS-priv symlink skipped; real NTFS junction test passed); unresolved limitations recorded in `KNOWN_LIMITATIONS.md`.

## M5 — Final Skill Packaging
- **Status:** READY FOR OWNER TESTING
- **Acceptance Criteria:**
  1. [x] Complete docs: `docs/INSTALLATION.md`, `docs/USAGE.md`, `docs/COMPATIBILITY.md`, `docs/TROUBLESHOOTING.md`, `docs/MANUAL_TESTING.md`, plus `AUTONOMOUS_TEST_REPORT.md`.
  2. [x] Full test suite passes from a clean checkout (`74 run: 73 OK, 1 skipped`).
  3. [x] Git repository cleanly committed on `qa/autonomous-hardening` (recovery tag `baseline-m5-rc1` preserved on `main`; no public release).
  4. [ ] Owner completes manual testing in main Antigravity UI and approves final release.
