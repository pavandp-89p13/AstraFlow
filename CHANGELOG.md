# Changelog

## [0.1.0-rc1] - 2026-12-24

### Added
- **M0:** Repository/environment inspection, `ASTRAFLOW_RESEARCH.md` (grounded in public sources + local Antigravity/Gravitas docs), `ARCHITECTURE.md` (ADRs 001–005), `ROADMAP.md`, `PROJECT_STATUS.md`, `KNOWN_LIMITATIONS.md`, `TEST_RESULTS.md`, `BENCHMARK_RESULTS.md`, `LICENSE` (MIT), `.gitignore`, `README.md`.
- **M1:** Antigravity plugin bundle `plugin/astraflow/` (`plugin.json`, concise 1,639-byte `rules/AGENTS.md`, progressive-disclosure `skills/astraflow/SKILL.md`, `references/{workflows,gravitas,safety}.md`) and stdlib Python scripts (`intent.py`, `plan.py`, `contract_draft.py`, `budget.py`, `doctor.py`).
- **M2:** `gravitas_bridge.py` read-only Gravitas Core/Native/Core-only detection (respecting `config.json` overrides and `import_manifest.json`) and `.gravitas/sessions/` health inspection without shipping competing hooks.
- **M3:** 12-category `benchmarks/tasks.json`, `benchmarks/rubric.md`, `benchmarks/harness.py` (separating deterministic script pilot from live LLM runs; refusing fabricated metrics), and `benchmarks/runs/deterministic_pilot.json` (12/12 script pilot).
- **M4:** Hardening & packaging test suites (`tests/test_hardening.py`, `tests/test_packaging.py`) — total 54/54 passing tests.
- **M5:** Documentation set in `docs/` (`INSTALLATION.md`, `USAGE.md`, `COMPATIBILITY.md`, `TROUBLESHOOTING.md`, `MANUAL_TESTING.md`).

### Fixed
- `intent.py`: matched plural `vulnerabilities` for `security-review` mode.
- `contract_draft.py`: blocked nested `.env.*` (e.g. `config/.env.production`) and `/.aws/` paths in write scope.
- `intent.py` / `plan.py`: fixed 3 root-cause issues caught by the first deterministic pilot (embedded multi-file counting, `research` vs `plan` precedence, and strict local `without ...` negation guard preventing false positives on local release prep).
