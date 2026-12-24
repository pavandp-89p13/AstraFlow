# AstraFlow Installation Guide

Current version: **`0.1.0-rc3`** (pre-release; semantic versioning tracked in `plugin.json` and [CHANGELOG.md](./CHANGELOG.md)).

The AstraFlow repository root **is** a valid Antigravity plugin root (`plugin.json`, `rules/AGENTS.md`, and `skills/astraflow/`). It requires **zero external Python packages** (Python 3.10+ standard library only) and ships **no** competing `hooks.json`.

## Prerequisites

- **Google Antigravity** (App, IDE, or CLI).
- **Antigravity CLI (`agy`)** on `PATH` for one-command installation (`agy --version`).
- **Authentication:**
  - Marketplace installs require an active `agy` sign-in session.
  - **Public** GitHub repository installs do not require GitHub credentials.
  - **Private** GitHub repositories require local Git/GitHub authentication (e.g., Git Credential Manager or SSH). Use [Option B](#option-b--install-from-a-local-clone-recommended-for-private-repos) instead of placing tokens in command URLs.
- **Python 3.10+** (`python --version` on Windows; `python3 --version` on macOS/Linux) to run AstraFlow's helper scripts.
- **Optional:** Gravitas Core skill or Gravitas Native plugin (companion mode).

## Option A — One-Command GitHub Install (Recommended)

```bash
agy plugin install https://github.com/pavandp-89p13/AstraFlow
```

Antigravity stages the plugin globally at:

```text
~/.gemini/config/plugins/astraflow/
```

On Windows, `~` maps to `%USERPROFILE%` (for example, `%USERPROFILE%\.gemini\config\plugins\astraflow\`).

> **Note:** Until `0.1.0-rc3` is merged and pushed to the repository's default branch on GitHub (and kept accessible to your account), remote GitHub installation cannot discover the root `plugin.json`. See [Option B](#option-b--install-from-a-local-clone-recommended-for-private-repos) or [Option C](#option-c--manual-copy-without-agy-cli) while testing locally.

## Option B — Install from a Local Clone (Recommended for Private Repos)

```bash
git clone https://github.com/pavandp-89p13/AstraFlow.git
cd AstraFlow
agy plugin validate --strict .
agy plugin install .
```

## Option C — Manual Copy (Without `agy` CLI)

If `agy` is not installed on your machine, copy the plugin runtime files (`plugin.json`, `rules/`, `skills/`) into `~/.gemini/config/plugins/astraflow`.

**Windows PowerShell 5.1:**

```powershell
$dest = "$env:USERPROFILE\.gemini\config\plugins\astraflow"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item -Force ".\plugin.json" $dest
Copy-Item -Recurse -Force ".\rules" $dest
Copy-Item -Recurse -Force ".\skills" $dest
```

**macOS / Linux (Bash):**

```bash
dest="$HOME/.gemini/config/plugins/astraflow"
mkdir -p "$dest"
cp plugin.json "$dest/"
cp -R rules skills "$dest/"
```

To install at the **workspace level** instead of globally, place the same files under `.agents/plugins/astraflow/`.

## Option D — Workspace Skill Only (No Always-On Kernel Rule)

Copy only `skills/astraflow` into `.agents/skills/astraflow`:

**Windows PowerShell 5.1:**

```powershell
New-Item -ItemType Directory -Force -Path ".\.agents\skills" | Out-Null
Copy-Item -Recurse -Force ".\skills\astraflow" ".\.agents\skills\astraflow"
```

**macOS / Linux (Bash):**

```bash
mkdir -p .agents/skills
cp -R skills/astraflow .agents/skills/astraflow
```

## Verify Installation & Installed Version

**Using Antigravity CLI:**

```bash
agy plugin list
agy plugin list --json
```

Confirm `astraflow` appears as enabled with `version: "0.1.0-rc3"` and component discovery for the `astraflow` skill and `AGENTS.md` rule.

**Using AstraFlow diagnostics (works even without `agy` CLI):**

Windows PowerShell 5.1:

```powershell
python "$env:USERPROFILE\.gemini\config\plugins\astraflow\skills\astraflow\scripts\doctor.py" --workspace . --strict
```

macOS / Linux (Bash):

```bash
python3 "$HOME/.gemini/config/plugins/astraflow/skills/astraflow/scripts/doctor.py" --workspace . --strict
```

Look for `"status": "ok"`, `"plugin_json_valid": true`, `"plugin_version": "0.1.0-rc3"`, `"competing_hooks_json_present": false`, and `"missing_scripts": []`.

## Updating AstraFlow

The official Antigravity CLI documents `install`, `uninstall`, `list`, `enable`, `disable`, `import`, and `validate` under `agy plugin` — there is **no** `agy plugin update` subcommand (`agy update` updates the CLI itself, not plugins).

To update AstraFlow to the latest commit on the default branch, reinstall from the same source:

```bash
# Direct GitHub update
agy plugin install https://github.com/pavandp-89p13/AstraFlow
```

If you prefer a clean reinstall (or if cached files look stale):

```bash
agy plugin uninstall astraflow
agy plugin install https://github.com/pavandp-89p13/AstraFlow
```

For local-clone installs, run `git pull` inside your clone, then re-run `agy plugin install .`. For manual installs, re-copy `plugin.json`, `rules/`, and `skills/` into `~/.gemini/config/plugins/astraflow/`.

## Uninstalling AstraFlow

**Via Antigravity CLI:**

```bash
agy plugin uninstall astraflow
```

**Manual installs:** Delete `~/.gemini/config/plugins/astraflow` (or `.agents/plugins/astraflow` / `.agents/skills/astraflow`). AstraFlow never modifies Gravitas or other plugins.

## Versioning Policy

- AstraFlow uses **Semantic Versioning** (`MAJOR.MINOR.PATCH`, with pre-release tags such as `-rc3` before public release).
- The canonical version lives in `plugin.json` (`"version"`) and matches the top entry of [CHANGELOG.md](./CHANGELOG.md).
- `tests/test_packaging.py` enforces version parity across `plugin.json`, `CHANGELOG.md`, `README.md`, and `INSTALLATION.md`.

## Reporting Bugs

Open an issue at <https://github.com/pavandp-89p13/AstraFlow/issues> and include:

1. AstraFlow version (from `agy plugin list` or `doctor.py` `plugin_version`).
2. OS, shell, Python version, and `agy --version` (if installed).
3. Steps to reproduce and exact error output.
4. Redacted `doctor.py` output (never include API keys, tokens, `.env` contents, or private paths you prefer not to share).

## Common Installation Errors and Fixes

| Error / Symptom | Likely Cause | Fix |
|---|---|---|
| `agy: command not found` / not recognized | Antigravity CLI is not installed or not on `PATH`. | Install the Antigravity CLI, restart your terminal, or use [Option C](#option-c--manual-copy-without-agy-cli). |
| `403`, `404`, or `could not read Username for 'https://github.com'` | Repository is private, remote branch is empty, or Git credentials lack access. | Confirm your account has read access, sign in via your Git credential helper or SSH, and use [Option B](#option-b--install-from-a-local-clone-recommended-for-private-repos). Never commit or paste tokens into shared logs. |
| `plugin.json not found` | Installing an older branch/commit before the root-layout upgrade (`0.1.0-rc3`). | Update your clone or ensure the target branch includes `plugin.json`, `rules/`, and `skills/` at the repository root. |
| `agy plugin validate --strict` reports warnings | Missing optional metadata or unexpected local/multi-tool files in a modified checkout. | Inspect JSON findings via `agy plugin validate --json .`; ensure `plugin.json` has no unknown top-level keys and no stray root `AGENTS.md`, `GEMINI.md`, or `.mcp.json`. |
| `doctor.py` exits non-zero / `"status": "degraded"` | Missing script/rule/manifest, Python < 3.10, unexpected `hooks.json`, or corrupted `.gravitas/sessions/`. | Read `astraflow_bundle.issues` and `warnings` in `doctor.py` output. See [docs/TROUBLESHOOTING.md](./docs/TROUBLESHOOTING.md). |
| `python` not found (macOS/Linux) | System only exposes `python3`. | Replace `python` with `python3` when running scripts. |
| Duplicate or stale plugin copy | Both `~/.gemini/config/plugins/astraflow` and `.agents/plugins/astraflow` exist with different versions. | Keep one copy or update both to the same version; confirm active path with `agy plugin list --json`. |
