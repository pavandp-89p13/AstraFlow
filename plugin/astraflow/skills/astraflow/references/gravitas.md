# Gravitas Companion Integration

AstraFlow is designed as a **companion** to Gravitas (MIT-licensed local skill inspected at `~/.gemini/config/skills/gravitas`), never a fork or competing runtime.

## Runtime Modes

| Mode | Detection Condition | Who Owns Policy, Scope Lock, Evidence Ledger & Stop Gate? |
|---|---|---|
| `gravitas-native` | Gravitas Native plugin directory detected (`gravitas-native` or legacy `gravitas`), `hooks.json` present, and plugin enabled in `import_manifest.json` (or enabled status reported explicitly) | **Gravitas Native** (single source of truth) |
| `gravitas-core` | Gravitas Core skill (`SKILL.md`) detected, no enabled Native hooks | **Advisory only** — AstraFlow scripts + Gravitas guidelines; no runtime hooks |
| `core-only` | Neither Gravitas Native nor Gravitas Core detected | **Advisory only** — AstraFlow scripts + instructions; no runtime hooks |

## Non-Duplication Rules

1. AstraFlow ships **no `hooks.json`**.
2. AstraFlow never writes into `.gravitas/sessions/` directly. It only **reads** existing Gravitas session state (`contract.json`, `state.json`, `evidence.jsonl`, `failures.jsonl`) via `gravitas_bridge.py` to stay aligned.
3. AstraFlow stores its own optional draft contracts and budget records under `.astraflow/` (or a caller-specified path).
4. In `gravitas-native` mode, `contract_draft.py` drafts a compatible `contract.json` payload for review/handoff — it does not emulate or bypass Gravitas's validator or Stop hook.

## Malformed or Missing State Handling

If `.gravitas/sessions/<task-id>/` contains invalid JSON, corrupted JSONL lines, missing required fields, or unreadable files:
- `gravitas_bridge.py` and `doctor.py` emit explicit structured warnings (`state_health: "degraded"`).
- Failures are **never** converted into silent success.
- Do not overwrite or delete corrupted Gravitas session state automatically; report it and ask before repairing.

## Windows Compatibility Notes

- Paths are handled via `pathlib.Path` (works with backslashes, drive letters, and spaces).
- Antigravity hooks run via `cmd /c` on Windows; AstraFlow avoids adding shell-specific hook commands.
- If `agy` CLI is absent from `PATH`, `doctor.py` reports `antigravity_cli_detected: false` without failing.
