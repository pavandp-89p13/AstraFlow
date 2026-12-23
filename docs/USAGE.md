# AstraFlow Usage Guide

## Core Principle

Keep simple tasks simple. AstraFlow activates structured steps only when ambiguity, multiple files, failures, or risk warrant them.

## Common Script Commands

Run from the skill directory (or pass full path to the scripts):

### 1. Check Environment & Gravitas Mode

```powershell
python plugin/astraflow/skills/astraflow/scripts/doctor.py --workspace . --strict
```

Returns JSON showing `gravitas.mode` (`gravitas-native`, `gravitas-core`, or `core-only`), `runtime_hook_enforcement`, bundle integrity, and `.gravitas/sessions/` health.

### 2. Analyze Request Intent & Ambiguity

```powershell
python plugin/astraflow/skills/astraflow/scripts/intent.py --request "Improve it and make it better"
```

Returns `mode`, `read_only`, `risk`, `needs_clarification`, focused `questions`, `facts`, `assumptions`, `unknowns`, and `safety_flags`.

### 3. Generate a Proportional Plan

```powershell
python plugin/astraflow/skills/astraflow/scripts/plan.py --request "Fix limit=0 crash in src/pagination.py" --files src/pagination.py tests/test_pagination.py
```

Add `--prior-failures 2` or `--replan-reason "timeout fix failed"` to force a `replan` workflow.

### 4. Draft a Gravitas-Compatible Contract

```powershell
python plugin/astraflow/skills/astraflow/scripts/contract_draft.py --request "Add cursor pagination to /posts" --scope src/routes/posts.ts tests/posts.test.ts --workspace . --output .astraflow/contract.json
```

AstraFlow validates paths (blocking `..`, absolute paths, colons/NTFS ADS, trailing dots/spaces, symlinks/junctions escaping `--workspace`, Windows reserved names, `.env`, `.env.*`, `.key`, `.pem`, `.p8`, `.npmrc`, `.pypirc`, `.netrc`, `secrets.*`, `.ssh/`, `.aws/`, `.git/hooks`, `.git/config`), refuses overwriting existing files without `--force`, and refuses writing inside `.gravitas/sessions/`.

### 5. Track Budget & Failure Circuit Breakers

```powershell
python plugin/astraflow/skills/astraflow/scripts/budget.py init --session-id task-01 --profile balanced
python plugin/astraflow/skills/astraflow/scripts/budget.py record --session-id task-01 --kind tool --name run_command --status fail --strategy patch-timeout --detail "exit 1"
python plugin/astraflow/skills/astraflow/scripts/budget.py check --session-id task-01
```

Recommendations: `proceed`, `diagnose` (same failure x2), `replan` (same strategy x2), `blocked` (verification cycles > 3 or tool/token budget reached).

### 6. Run Benchmarks

```powershell
python benchmarks/harness.py validate
python benchmarks/harness.py pilot-deterministic --output benchmarks/runs/deterministic_pilot.json
python benchmarks/harness.py compare --run-file benchmarks/runs/live_runs.json
```
