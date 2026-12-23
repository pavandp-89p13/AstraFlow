# AstraFlow

AstraFlow is a reusable companion skill, concise kernel rule, and lightweight Python helper toolkit for **Google Antigravity** (tuned for Gemini workflows).

It helps agents understand the user's real goal, detect ambiguity, separate facts from assumptions, plan proportionally to risk, use tools carefully, recover from failures without blind retries, and verify outcomes with executable evidence.

> **Status:** IN PROGRESS — See [PROJECT_STATUS.md](./PROJECT_STATUS.md) and [ROADMAP.md](./ROADMAP.md).
> **Honesty note:** In **Core-only mode** (without Gravitas Native hooks), AstraFlow provides advisory workflow instructions and deterministic local helper scripts — not runtime hook-level enforcement. See [KNOWN_LIMITATIONS.md](./KNOWN_LIMITATIONS.md).

## Architecture Overview

- **Plugin bundle:** `plugin/astraflow/` (Antigravity-native plugin layout; no competing `hooks.json`).
- **Kernel rule:** `plugin/astraflow/rules/AGENTS.md` (concise always-on layer, well under Antigravity's 24 KB rule limit).
- **Skill:** `plugin/astraflow/skills/astraflow/SKILL.md` with progressive-disclosure references under `references/`.
- **Scripts (Python 3.10+ stdlib only):**
  - `intent.py` — goal framing, ambiguity detection, risk/mode classification, facts/assumptions/unknowns separation.
  - `plan.py` — proportional execution plans (`direct` / `compact` / `deep` / `replan`).
  - `contract_draft.py` — drafts Gravitas-compatible task contracts without duplicating enforcement.
  - `budget.py` — tool/token/retry circuit-breaker tracking.
  - `doctor.py` — environment, Windows, Antigravity, Gravitas Core/Native, and session diagnostics.
  - `gravitas_bridge.py` — safe read-only detection of Gravitas Core/Native and active session/contract state.
- **Benchmarks:** `benchmarks/` — 12 reproducible task specifications and an execution harness that records real runs (never fabricated scores).
- **Tests:** `tests/` — stdlib `unittest` suite covering unit, Gravitas integration, hardening, benchmark harness, and packaging validation.

## Quick Verification

```powershell
python plugin/astraflow/skills/astraflow/scripts/doctor.py
python -m unittest discover -s tests -v
```

## Documentation

- [Project Status](./PROJECT_STATUS.md)
- [Roadmap](./ROADMAP.md)
- [Architecture](./ARCHITECTURE.md)
- [Research Baseline](./ASTRAFLOW_RESEARCH.md)
- [Test Results](./TEST_RESULTS.md)
- [Benchmark Results](./BENCHMARK_RESULTS.md)
- [Known Limitations](./KNOWN_LIMITATIONS.md)
- [Changelog](./CHANGELOG.md)
- [Installation](./docs/INSTALLATION.md)
- [Usage](./docs/USAGE.md)
- [Compatibility](./docs/COMPATIBILITY.md)
- [Troubleshooting](./docs/TROUBLESHOOTING.md)
- [Manual Testing](./docs/MANUAL_TESTING.md)

## License

MIT — see [LICENSE](./LICENSE). Third-party references and Gravitas compatibility notes preserve upstream MIT attribution.
