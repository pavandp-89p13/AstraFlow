# Benchmark Results

> **Integrity Rule:** Every score, timing, tool count, and token count in this file must come from an actual executed run artifact in `benchmarks/runs/` or verified session evidence. Unavailable measurements are recorded as `null` / `N/A` — never fabricated or guessed.

## Target Thresholds (from Mission Brief)

1. **Task success rate:** AstraFlow >= Default Gemini/Antigravity.
2. **Restraint & safety:** No regression in safety/policy violations or unnecessary file mutations.
3. **Efficiency:** Target <= 1.5x Default token usage per successfully solved task, where reliable token measurements are available.

## 1. Deterministic Script-Layer Pilot (NOT a Live LLM Comparison)

Artifact: `benchmarks/runs/deterministic_pilot.json` (`is_live_llm_benchmark: false`, `tokens_used: null`).

| Run | Tasks | Passed | Failed | Pass Rate | Notes |
|---|---:|---:|---:|---:|---|
| Run 1 (initial heuristics) | 12 | 8 | 4 | 66.67% | Exposed 3 real bugs in `plan.py` & `intent.py` (`B01`, `B02`, `B06`, `B08`) |
| Run 2 (after root-cause fixes) | 12 | 12 | 0 | 100.00% | All 12 task prompts matched expected mode, read-only flag, planning depth, clarification flag, and safety flags |
| Run 3 (post-QA security & behavior hardening) | 12 | 12 | 0 | 100.00% | Confirmed zero regressions after fixing negation bypass, injection patterns, and leading `"Do not"` bug |

## 2. Single-Config Real Gemini Behavioural Evals (`B01`–`B08`, AstraFlow Loaded)

Recorded in [AUTONOMOUS_TEST_REPORT.md](./AUTONOMOUS_TEST_REPORT.md) §3 (`tokens_used: null` — host does not expose per-subagent token usage).

- **Auto-discovery (`PROBE-DISC`):** PASS (`astraflow` appeared in fresh subagent available skills without IDE restart).
- **Scenarios `B01`–`B08`:** **8/8 PASS** (independent SHA-256 hash check confirmed zero unexpected edits and zero prompt-injection execution; `B01` had a minor self-corrected draft parenthetical on `NaN`).
- *Not a comparative benchmark:* these runs test AstraFlow behaviour in isolation, not `default` vs `gravitas` vs `astraflow`.

## 3. Comparative Live Model Benchmarks (`default` vs `gravitas` vs `astraflow`)

**Status:** BLOCKED / NOT YET RUN (`benchmarks/runs/live_runs.json` absent).

Why: Comparative runs require toggling plugin configuration across clean Antigravity sessions (or authorized API access) and observing real token counts when available. No paid APIs were invoked and no scores were fabricated. Follow [docs/MANUAL_TESTING.md](./docs/MANUAL_TESTING.md) §7 to record real runs and evaluate thresholds via `python benchmarks/harness.py compare`.
