# AstraFlow Usage Guide

## Core Principle

Match workflow ceremony to task risk. Simple questions and small single-file edits stay direct; ambiguous, multi-file, failing, or high-risk work activates structured framing, planning, and verification.

## Using AstraFlow in Antigravity

Once installed and enabled, AstraFlow works in two ways:

1. **Automatic discovery:** Describe your task normally. The always-on kernel rule (`rules/AGENTS.md`) keeps ceremony proportional, and Antigravity loads `skills/astraflow/SKILL.md` on demand for multi-step, ambiguous, or risky tasks.
2. **Explicit invocation:** Type `/astraflow` in chat alongside your request, or pick one of the starter prompts shown on the AstraFlow plugin page under **Plugins > Installed**.

### Example Prompts

- **Simple (stays direct):** `"What does LICENSE specify in this repository?"`
- **Ambiguous (asks focused questions):** `"Improve it and make it better"`
- **Multi-file feature (plans & verifies):** `"Add cursor pagination to /posts and update tests; verify with observed output."`
- **Security review (read-only):** `"Review src/auth.py for injection or secret-exposure risks without editing files."`

## Helper Script Commands

All scripts use Python 3.10+ stdlib only (no `pip install`).

Set a shortcut variable first (or run from a repository checkout where the prefix is `skills/astraflow/scripts`):

**Windows PowerShell 5.1 (installed plugin):**

```powershell
$AF = "$env:USERPROFILE\.gemini\config\plugins\astraflow\skills\astraflow\scripts"
```

**macOS / Linux Bash (installed plugin):**

```bash
AF="$HOME/.gemini/config/plugins/astraflow/skills/astraflow/scripts"
```

*(On macOS/Linux, replace `python` with `python3` if needed. From inside a repo checkout, use `AF="skills/astraflow/scripts"`.)*

### 1. Check Environment, Version & Gravitas Mode

```powershell
python "$AF/doctor.py" --workspace . --strict
```

Reports `astraflow_bundle.plugin_version`, bundle integrity, `gravitas.mode` (`gravitas-native`, `gravitas-core`, or `core-only`), `runtime_hook_enforcement`, and `.gravitas/sessions/` health.

### 2. Analyze Request Intent & Ambiguity

```powershell
python "$AF/intent.py" --request "Improve it and make it better"
```

Returns `mode`, `read_only`, `risk`, `needs_clarification`, focused `questions`, `facts`, `assumptions`, `unknowns`, and `safety_flags`.

### 3. Generate a Proportional Plan

```powershell
python "$AF/plan.py" --request "Fix limit=0 crash in src/pagination.py" --files src/pagination.py tests/test_pagination.py
```

Add `--prior-failures 2` or `--replan-reason "timeout fix failed"` to force a `replan` workflow.

### 4. Draft a Gravitas-Compatible Contract

```powershell
python "$AF/contract_draft.py" --request "Add cursor pagination to /posts" --scope src/routes/posts.ts tests/posts.test.ts --workspace . --output .astraflow/contract.json
```

Validates write paths (blocking `..`, absolute paths, colons/NTFS ADS, trailing dots/spaces, symlinks/junctions escaping `--workspace`, Windows reserved names, `.env`, `.env.*`, `.key`, `.pem`, `.p8`, `.npmrc`, `.pypirc`, `.netrc`, `secrets.*`, `.ssh/`, `.aws/`, `.git/hooks`, `.git/config`), refuses overwriting existing files without `--force`, and refuses writing inside `.gravitas/sessions/`.

### 5. Track Budget & Failure Circuit Breakers

```powershell
python "$AF/budget.py" init --session-id task-01 --profile balanced
python "$AF/budget.py" record --session-id task-01 --kind tool --name run_command --status fail --strategy patch-timeout --detail "exit 1"
python "$AF/budget.py" check --session-id task-01
```

Recommendations: `proceed`, `diagnose` (same failure x2), `replan` (same strategy x2), `blocked` (verification cycles > 3 or tool/token budget reached).

### 6. Run Repository Tests & Benchmarks (Checkout Only)

```powershell
python -m unittest discover -s tests -v
python benchmarks/harness.py validate
python benchmarks/harness.py pilot-deterministic --output benchmarks/runs/deterministic_pilot.json
python benchmarks/harness.py compare --run-file benchmarks/runs/live_runs.json
```

Note: `pilot-deterministic` tests helper scripts only (`is_live_llm_benchmark: false`, `tokens_used: null`). AstraFlow never fabricates token usage or LLM scores.
