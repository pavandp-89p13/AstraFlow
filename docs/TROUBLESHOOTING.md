# Troubleshooting

For installation errors (`agy` not found, GitHub 403/404/auth errors, `plugin.json` not found, duplicate copies), see [INSTALLATION.md](../INSTALLATION.md#common-installation-errors-and-fixes).

## `doctor.py` reports `status: "degraded"`
1. Inspect the `warnings` and `astraflow_bundle.issues` arrays in JSON output.
2. Common causes:
   - Corrupted JSON/JSONL inside `.gravitas/sessions/` -> inspect manually; AstraFlow never deletes or silently ignores corrupted Gravitas state.
   - Missing `plugin.json`, `SKILL.md`, `rules/AGENTS.md`, or helper script -> reinstall from the repository root (see [INSTALLATION.md](../INSTALLATION.md)).
   - Non-string or empty `version` field in `plugin.json` -> restore a valid SemVer string.
   - Unexpected `hooks.json` at the plugin root -> remove it to avoid competing with Gravitas Native.
   - Python < 3.10 -> upgrade Python.

## `gravitas.mode` shows `gravitas-core` instead of `gravitas-native`
- This is expected when only the Gravitas Core skill is installed.
- If Gravitas Native *is* installed, check `gravitas.warnings`: ensure `hooks.json` exists inside the plugin directory and the plugin is not disabled in `~/.gemini/config/config.json`.

## `contract_draft.py` rejects a path
- Write scopes must be workspace-relative (no `..`, no drive letters like `C:\`, no leading `/`, no UNC paths, no colons/NTFS ADS, no trailing dots/spaces, no symlinks/junctions escaping `--workspace`, no Windows reserved device names, and no sensitive paths such as `.env`, `.env.*`, `.key`, `.pem`, `.p8`, `.npmrc`, `.pypirc`, `.netrc`, `secrets.*`, `.ssh/`, `.aws/`, `.git/hooks`, or `.git/config`).

## `budget.py` says session already exists
- Use a unique `--session-id` per task, or pass `--force` intentionally to reset that session.

## `benchmarks/harness.py compare` shows `insufficient_real_token_data`
- Real token counts were not supplied (`tokens_used: null`). AstraFlow intentionally refuses to estimate or fabricate token usage ratios.
