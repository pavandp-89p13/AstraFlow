# AstraFlow

AstraFlow (`v0.1.0-rc3`) is a companion plugin, concise always-on kernel rule, and zero-dependency Python helper toolkit for **Google Antigravity**.

It helps agents understand the user's real goal, detect ambiguity, separate facts from assumptions, plan proportionally to risk, recover from failures without blind retries, and verify outcomes with executable evidence.

> **Current status:** Pre-release `0.1.0-rc3` (not yet published as a public release or pushed to `main` on GitHub). See [PROJECT_STATUS.md](./PROJECT_STATUS.md) and [CHANGELOG.md](./CHANGELOG.md).
> **Honesty note:** In **Core-only mode** (without Gravitas Native hooks), AstraFlow provides advisory instructions and deterministic local helper scripts — not runtime hook-level enforcement. See [KNOWN_LIMITATIONS.md](./KNOWN_LIMITATIONS.md).

## Quick Install

Install AstraFlow directly from GitHub with the Antigravity CLI (`agy`):

```bash
agy plugin install https://github.com/pavandp-89p13/AstraFlow
```

**Prerequisites:**
- **Antigravity CLI (`agy`)** installed and on `PATH`.
- **Authentication:** `agy` requires sign-in for Marketplace installs; for **private** GitHub repositories, ensure local Git/GitHub authentication is configured (or clone the repo first and run `agy plugin install .`). Public GitHub repositories install without GitHub credentials.
- **Python 3.10+** (`python --version` on Windows; `python3 --version` on macOS/Linux). Zero third-party Python packages required.

**Verify, update, and uninstall:**

```bash
# Confirm AstraFlow is installed, enabled, and check its version
agy plugin list

# Update by reinstalling from the same repository URL (there is no `agy plugin update`)
agy plugin install https://github.com/pavandp-89p13/AstraFlow

# Uninstall cleanly
agy plugin uninstall astraflow
```

**Common installation errors:**

| Error / Symptom | Fix |
|---|---|
| `agy` command not found | Install Antigravity CLI and reopen your terminal so `agy` is on `PATH`, or use the manual copy option in [INSTALLATION.md](./INSTALLATION.md). |
| Auth / 403 / 404 from GitHub | Verify repository visibility and your Git credentials. For private repos, clone with Git and run `agy plugin install .` instead of embedding tokens in URLs. |
| `plugin.json` not found | Make sure you are installing a commit/branch that contains `plugin.json` at the repository root (added in `0.1.0-rc3`). |
| `python` not found on Linux/macOS | Use `python3` when running helper scripts. |

For local-clone installs, manual installs (without `agy`), and full troubleshooting, see [INSTALLATION.md](./INSTALLATION.md).

## What You Get

- **Root plugin manifest:** `plugin.json` (validates against `https://antigravity.google/schemas/v1/plugin.json`; no competing `hooks.json`).
- **Always-on kernel rule:** `rules/AGENTS.md` (1,812 bytes LF, well under Antigravity's 24 KB rule limit).
- **Main skill:** `skills/astraflow/SKILL.md` with progressive-disclosure guides under `skills/astraflow/references/` (`workflows.md`, `gravitas.md`, `safety.md`).
- **Python 3.10+ stdlib scripts** under `skills/astraflow/scripts/`:
  - `intent.py` — goal framing, ambiguity detection, risk/mode classification, facts/assumptions/unknowns separation.
  - `plan.py` — proportional execution plans (`direct` / `compact` / `deep` / `replan`).
  - `contract_draft.py` — drafts Gravitas-compatible task contracts without duplicating enforcement.
  - `budget.py` — tool/token/retry circuit-breaker tracking.
  - `doctor.py` — environment, version, bundle integrity, Gravitas mode, and session diagnostics.
  - `gravitas_bridge.py` — read-only detection of Gravitas Core/Native and active session state.

## Quick Usage & Verification

```powershell
# From a repository checkout
python skills/astraflow/scripts/doctor.py --workspace . --strict
python -m unittest discover -s tests -v
```

See [USAGE.md](./USAGE.md) for installed-plugin commands (Windows PowerShell & macOS/Linux Bash) and workflow examples.

## Documentation

- [Installation Guide](./INSTALLATION.md)
- [Usage Guide](./USAGE.md)
- [Changelog](./CHANGELOG.md)
- [Compatibility](./docs/COMPATIBILITY.md)
- [Troubleshooting](./docs/TROUBLESHOOTING.md)
- [Manual Testing](./docs/MANUAL_TESTING.md)
- [Project Status](./PROJECT_STATUS.md)
- [Roadmap](./ROADMAP.md)
- [Architecture](./ARCHITECTURE.md)
- [Research Baseline](./ASTRAFLOW_RESEARCH.md)
- [Test Results](./TEST_RESULTS.md)
- [Benchmark Results](./BENCHMARK_RESULTS.md)
- [Known Limitations](./KNOWN_LIMITATIONS.md)

## Reporting Bugs

Open an issue at <https://github.com/pavandp-89p13/AstraFlow/issues> with your OS, Python version, `agy --version` (if installed), installed AstraFlow version, and redacted output from `doctor.py`.

## License

MIT — see [LICENSE](./LICENSE). Third-party references and Gravitas compatibility notes preserve upstream MIT attribution.
