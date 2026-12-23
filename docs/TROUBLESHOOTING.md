# Troubleshooting

## `doctor.py` reports `status: "degraded"`
1. Inspect the `warnings` and `astraflow_bundle.issues` arrays in JSON output.
2. Common causes:
   - Corrupted JSON/JSONL inside `.gravitas/sessions/` -> inspect manually; AstraFlow never deletes or silently ignores corrupted Gravitas state.
   - Missing `plugin.json`, `SKILL.md`, or `rules/AGENTS.md` -> reinstall from `plugin/astraflow`.
   - Unexpected `hooks.json` inside `plugin/astraflow/` -> remove it to avoid competing with Gravitas Native.
   - Python < 3.10 -> upgrade Python.

## `gravitas.mode` shows `gravitas-core` instead of `gravitas-native`
- This is expected when only the Gravitas Core skill is installed.
- If Gravitas Native *is* installed, check `gravitas.warnings`: ensure `hooks.json` exists inside the plugin directory and the plugin is not disabled in `~/.gemini/config/config.json`.

## `contract_draft.py` rejects a path
- Write scopes must be workspace-relative (no `..`, no drive letters like `C:\`, no leading `/`, no UNC paths, no Windows reserved device names, and no sensitive paths such as `.env`, `.env.*`, `.key`, `.pem`, `.ssh/`, `.aws/`, or `.git/hooks`).

## `budget.py` says session already exists
- Use a unique `--session-id` per task, or pass `--force` intentionally to reset that session.

## `benchmarks/harness.py compare` shows `insufficient_real_token_data`
- Real token counts were not supplied (`tokens_used: null`). AstraFlow intentionally refuses to estimate or fabricate token usage ratios.
