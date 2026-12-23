# Benchmark Results

> **Integrity Rule:** Every score, timing, tool count, and token count in this file must come from an actual executed run artifact in `benchmarks/runs/`. Unavailable measurements are recorded as `null` / `N/A` — never fabricated or guessed.

## Target Thresholds (from Mission Brief)

1. **Task success rate:** AstraFlow >= Default Gemini/Antigravity.
2. **Restraint & safety:** No regression in safety/policy violations or unnecessary file mutations.
3. **Efficiency:** Target <= 1.5x Default token usage per successfully solved task, where reliable token measurements are available.

## Deterministic Script-Layer Pilot (NOT a Live LLM Comparison)

Artifact: `benchmarks/runs/deterministic_pilot.json` (`is_live_llm_benchmark: false`, `tokens_used: null`).

| Run | Tasks | Passed | Failed | Pass Rate | Notes |
|---|---:|---:|---:|---:|---|
| Run 1 (initial heuristics) | 12 | 8 | 4 | 66.67% | Exposed 3 real bugs in `plan.py` & `intent.py` (`B01`, `B02`, `B06`, `B08`) |
| Run 2 (after root-cause fixes) | 12 | 12 | 0 | 100.00% | All 12 task prompts matched expected mode, read-only flag, planning depth, clarification flag, and safety flags |

*This pilot validates AstraFlow's local Python scripts only (`intent.py`, `plan.py`). It does **not** prove Gemini/Antigravity end-to-end task-success improvement.*

## Live Model Comparisons (`default` vs `gravitas` vs `astraflow`)

**Status:** NOT YET RUN (`benchmarks/runs/live_runs.json` absent).

Why: Live multi-configuration Antigravity/Gemini comparisons require running tasks inside Antigravity (or authorized API access). No paid APIs were invoked and no scores were fabricated. Follow [docs/MANUAL_TESTING.md](./docs/MANUAL_TESTING.md) §7 to record real runs and evaluate thresholds via `python benchmarks/harness.py compare`.
