# AstraFlow Research Baseline

> **Baseline Note:** No pre-existing `ASTRAFLOW_RESEARCH.md` was present in `d:\projects\AstraFlow` when M0 began (the repository directory was empty and not yet initialized with Git). Findings below are grounded strictly in verified public sources and local Antigravity / Gravitas documentation inspected on 2026-12-24. No proprietary ChatGPT/Astra internals are claimed.

## 1. Local Environment & Installed Components (Observed)

| Component | Observed State | Evidence |
|---|---|---|
| Repository | Empty directory (0 entries), no `.git` | `Get-ChildItem -Force` + `git status` |
| OS / Shell | Windows, PowerShell 5.1 | Host environment |
| Python | 3.12.10 (`python`, `py`) | `python --version` |
| Node.js | v26.13.0 | `node --version` |
| Git | 2.56.0.windows.4 | `git --version` |
| `gh` CLI | Not installed on `PATH` | `gh auth status` failed |
| `agy` CLI | Not detected on `PATH` | `Get-Command agy` empty |
| `pytest` | Not installed globally | `python -m pip list` |
| Gravitas Core skill | Installed at `C:\Users\Pavan\.gemini\config\skills\gravitas` (MIT, SHA-256 `093c91dd...674553`) | `gravitas/scripts/doctor.py` |
| Gravitas Native plugin | Not installed (`gravitas_native_detected: false`, `native_hooks_available: false`) | `gravitas/scripts/doctor.py` |

## 2. Antigravity Customization System (Observed from Local Built-in Docs)

Source: `C:\Users\Pavan\.gemini\antigravity\builtin\skills\agy-customizations\`.

- **Skills** live under `skills/<name>/SKILL.md` with required YAML frontmatter (`name` lowercase hyphenated, `description` clear trigger condition).
- **Progressive disclosure**: Only skill `name` and `description` are loaded by default; full `SKILL.md` loads on activation. Heavy manuals belong in `references/`.
- **Rules** (`GEMINI.md` / `AGENTS.md`) have a **24,000-byte per-file limit** and share a **20,000-token aggregate budget** across always-on and global rules.
- **Plugins** live under `plugins/<name>/` with `plugin.json` manifest, optional `rules/AGENTS.md`, `skills/<name>/`, `hooks.json` (must be at plugin root for native plugins), and `mcp_config.json`.
- **Hooks** run synchronously via `cmd /c` on Windows, receive camelCase protojson on stdin, and user/workspace hooks **fail open** on errors (non-zero exit, invalid JSON, timeout). Organization-required hooks remain fail-closed.
- **Precedence** (highest to lowest): Workspace hierarchical -> Declared workspace configs -> Global `~/.gemini/config/` -> Built-in -> Global declared configs.

## 3. Gravitas Compatibility Contract (Observed from Local MIT Skill)

Source: `C:\Users\Pavan\.gemini\config\skills\gravitas\` (MIT license).

- **Task contract schema** (`references/task-contract.md`): JSON object with `mode` (`answer`, `research`, `plan`, `review`, `debug`, `implement`, `migration`, `security-review`; legacy `plan-only` / `review-only` aliases), `objective`, `acceptance_criteria`, `non_goals`, `risk`, `budget`, `allowed_write_scope`, `verification`.
- **Session artifacts**: `.gravitas/sessions/<task-id>/contract.json`, `state.json`, `evidence.jsonl`, `failures.jsonl`.
- **6 Invariants**: ground before mutating, stay in declared scope, completion needs evidence, never exact-retry a failure, satisfy the contract, say what you can't verify.
- **Planning policy**: `direct` / `compact` / `deep` / `replan` with `reason_codes`.
- **Gemini tuning** (`resources/gemini-native.md`): outcome-first prompting, Markdown structure over XML, one concrete example beats abstract prose, parallel independent tool calls, high-attention start/end placement, avoid narrated CoT padding.
- **Detection**: `gravitas/scripts/doctor.py` checks `~/.gemini/config/plugins/{gravitas-native,gravitas}` and `~/.gemini/antigravity-cli/plugins/{gravitas-native,gravitas}` plus `import_manifest.json`.

## 4. Public AI Agent Engineering Research

### 4.1 Workflows, Simplicity & Evaluator-Optimizer (Anthropic Engineering)
- Prefer the simplest workflow that satisfies the task; do not force simple requests through heavy multi-step agent loops.
- Separate deterministic workflows (predictable code paths) from autonomous loops (dynamic tool choice).
- Evaluator-optimizer loops work when quality criteria are explicit and machine-verifiable (tests, schemas, diffs); avoid subjective "vibe" loops.
- Design tools around tasks with concise, actionable returns and clear recovery messages.
- Track latency and token cost trade-offs explicitly.
- Source: [Building effective agents — Anthropic](https://www.anthropic.com/research/building-effective-agents) (retrieved via web search 2026-12-24).

### 4.2 Security & Tool-Use Hardening (OWASP LLM Top 10:2025 & Google Gemini Guidance)
- **LLM01:2025 Prompt Injection (Direct & Indirect):** External data (repo READMEs, issues, web pages, logs) must be treated strictly as untrusted data, never executable instructions.
- **LLM05:2025 Improper Output Handling:** Validate all structured arguments (types, paths, enums, schemas) deterministically before acting on them.
- **LLM06:2025 Excessive Agency:** Apply least privilege and human-in-the-loop confirmation for destructive, irreversible, external-communication, or high-blast-radius operations.
- **Lethal Trifecta Mitigation:** Separate private data access, untrusted content ingestion, and external communication/execution wherever possible.
- Sources: OWASP Top 10 for LLM Applications 2025; Google Gemini API / Vertex AI security & function-calling guidance (retrieved via web search 2026-12-24).

## 5. Gaps & Unverified Items

- No pre-existing AstraFlow-specific benchmark scores exist yet; M3 will collect real measured baselines (never fabricated).
- Real Antigravity UI activation/discovery behavior of `plugin/astraflow/` must be manually tested by the user (tracked in `docs/MANUAL_TESTING.md`).
- Gravitas Native live hook interaction cannot be executed on this machine until Gravitas Native is installed; M2 will cover both live Core-only detection and deterministic fixture tests simulating Gravitas Native presence/state.
- Exact per-turn token counts are not exposed to offline Python scripts; `budget.py` tracks tool calls, retries, and caller-supplied token observations honestly (marking unavailable metrics as `null` rather than estimating them as ground truth).
