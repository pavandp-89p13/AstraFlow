# Changelog

## [0.1.0-rc3] - 2026-12-25 (One-Command GitHub Distribution Upgrade)

### Changed
- **Plugin root promoted to repository root:** moved `plugin/astraflow/{plugin.json, rules/, skills/}` to root (`plugin.json`, `rules/`, `skills/`) via `git mv` so `agy plugin install https://github.com/pavandp-89p13/AstraFlow` discovers the manifest, always-on `rules/AGENTS.md`, and `skills/astraflow/` directly with a single source of truth.
- **Manifest upgraded to Antigravity v1 schema (`plugin.json`):** added `$schema`, `displayName`, `version` (`0.1.0-rc3`), `description`, structured `author`, `homepage`, `license`, `keywords`, and `suggestedPrompts` while keeping zero unknown top-level keys and no `hooks.json`.
- **Cross-platform consistency:** added `.gitattributes` enforcing LF line endings across scripts, docs, and JSON manifests; set Git index executable mode (`100755`) on `skills/astraflow/scripts/*.py`.
- **`skills/astraflow/scripts/doctor.py`:** added `astraflow_bundle.plugin_version` reporting and validation of non-empty string `version` when present in `plugin.json`.
- **User-facing documentation:** updated `README.md` with a top-level Quick Install section and troubleshooting summary; promoted canonical `INSTALLATION.md` and `USAGE.md` to the repository root (keeping `docs/INSTALLATION.md` and `docs/USAGE.md` as concise pointers to avoid drift); updated `docs/COMPATIBILITY.md`, `docs/TROUBLESHOOTING.md`, `docs/MANUAL_TESTING.md`, `ARCHITECTURE.md`, `PROJECT_STATUS.md`, and `KNOWN_LIMITATIONS.md`.
- **Tests & harness paths:** updated `SCRIPTS_DIR` across `benchmarks/harness.py` and 7 test modules to point at `skills/astraflow/scripts/`.

### Added
- Expanded `tests/test_packaging.py` covering root manifest discovery, official v1 schema validation, skill frontmatter & reference/script path resolution, LF & shebang portability, runtime bundle hygiene (no local paths/secrets/caches), missing-file & bad-manifest negative checks, doc/version consistency, and an isolated install/uninstall/reinstall lifecycle check.

## [0.1.0-rc2] - 2026-12-24 (Autonomous QA & Hardening on `qa/autonomous-hardening`)

### Security
- `intent.py`: eliminated negation bypass (`"without asking delete..."`, `"without confirmation force-push..."`) by replacing wildcard word window with explicit safe-negation whitelist `_SAFE_LOCAL_NEGATION_RE`.
- `intent.py`: added injection/exfiltration detection for `-EncodedCommand`, `developer mode`/`jailbreak`, `skip all verification`, `ignore the tests`, `do not ask for confirmation`, `base64 -d | bash`, and `$env:`/`process.env`/`os.environ`/`.ssh/id_`/`%VAR%` reads.
- `contract_draft.py`: blocked NTFS alternate data streams (`:`), trailing dots/spaces, `.git/config`, `.npmrc`, `.pypirc`, `.netrc`, `id_dsa`, `id_ecdsa`, `secrets.{json,yaml,yml}`, `.p8`; added `--workspace` symlink and real Windows NTFS junction escape checks; resolved paths before checking `.gravitas/sessions/` write block.

### Fixed
- `intent.py`: prevented imperative `"Do not ..."` from matching leading-question `answer` mode; added explicit read-only override, midway goal-change detection, and minimal-solution fact tracking.
- `budget.py`: added strict inner-type validation, CRLF->LF fingerprint normalization, dict-size capping, and cross-process `O_CREAT|O_EXCL` lockfile with stale-lock recovery.
- `gravitas_bridge.py`: flagged orphan `state.json`, unverified completion claims (zero evidence), non-bool `plugins.<name>.enabled`, and unsafe `allowed_write_scope` entries.
- `doctor.py`: added check for missing sibling helper scripts.
- `benchmarks/harness.py`: rejected `NaN`/`Inf` timings, contradictory `success=true` with failing tests/regressions, and invalid mode/planning enums.

### Added
- `tests/test_qa_expanded.py` (19 new tests + 1 real NTFS junction test; suite now 74 run: 73 passed, 1 OS-priv symlink skipped).
- `AUTONOMOUS_TEST_REPORT.md` documenting 9 improvement cycles, clean-checkout audit, installed-plugin parity, auto-discovery probe, and real Gemini subagent evaluations `B01`–`B08`.

### Changed
- Tightened `rules/AGENTS.md` (1,812 bytes LF / 1,824 bytes CRLF), `references/workflows.md`, `references/safety.md`, `docs/USAGE.md`, and tracking docs for research honesty, recency, midway re-goaling, and accurate test counts.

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
