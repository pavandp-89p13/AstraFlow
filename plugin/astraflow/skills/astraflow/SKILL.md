---
name: astraflow
description: >-
  Use for multi-step, ambiguous, risky, or repository-changing tasks in Google
  Antigravity when structured goal framing, adaptive planning, progress tracking,
  safe tool use, error recovery, verification, or Gravitas companion contracts
  are helpful. Skip full ceremony for trivial single-step questions or edits.
---

# AstraFlow — Adaptive Agent Workflow

Lead with the user's real outcome. Match ceremony to risk: simple tasks stay direct; complex or risky tasks get explicit framing, planning, and verification.

> **Enforcement boundary:** AstraFlow ships **no competing hooks**. When Gravitas Native is installed and enabled, Gravitas owns policy enforcement, scope locks, evidence ledger, and Stop gates. Otherwise AstraFlow operates in **Core-only / advisory mode**. See [references/gravitas.md](./references/gravitas.md).

## When to Skip Full Workflow

Handle **directly** (no scripts required) when the request is:
- A pure factual or small code question with unambiguous scope.
- A single-file, localized, reversible edit with clear expected behavior.
- Still verify any mutation with the smallest relevant check.

## Standard Workflow (Non-Trivial Tasks)

1. **Frame intent & ambiguity:**
   Run `intent.py` on the request (or apply the same checklist):
   ```powershell
   python ./scripts/intent.py --request "Add cursor pagination to /posts"
   ```
   - Separate **Facts** (verified from tool output), **Assumptions**, and **Unknowns**.
   - If `needs_clarification` is true, ask the focused `questions` before mutating files.

2. **Check runtime mode (Gravitas companion check):**
   ```powershell
   python ./scripts/doctor.py --workspace .
   ```
   - `gravitas-native`: Delegate policy/scope/evidence/Stop gate to Gravitas.
   - `gravitas-core` or `core-only`: Use AstraFlow scripts and explicit checklist verification; report advisory status honestly.

3. **Plan proportionally:**
   ```powershell
   python ./scripts/plan.py --request "Add cursor pagination to /posts" --files src/routes/posts.ts tests/posts.test.ts
   ```
   - Planning levels: `direct` (1-2 steps), `compact` (dependent edits), `deep` (architecture/security/migration), `replan` (after invalidated assumptions or repeated failure).
   - For multi-criterion or risky work, draft a Gravitas-compatible contract:
     ```powershell
     python ./scripts/contract_draft.py --request "Add cursor pagination to /posts" --scope src/routes/posts.ts tests/posts.test.ts --output .astraflow/contract.json
     ```

4. **Execute with tool & budget discipline:**
   - Read target files and tests before editing; batch independent read calls in parallel.
   - Track tool calls, retries, and circuit breakers with `budget.py` on long runs:
     ```powershell
     python ./scripts/budget.py init --session-id task-01 --profile balanced
     python ./scripts/budget.py record --session-id task-01 --kind tool --name run_command --status ok
     python ./scripts/budget.py check --session-id task-01
     ```
   - On failure: diagnose root cause before retrying. Never repeat a byte-identical failed action.

5. **Verify before claiming completion:**
   - Run the smallest executable validator covering the changed behavior (targeted -> affected -> regression).
   - Check every acceptance criterion against observed output.
   - Report what passed, what failed, what changed, and anything **not** verified.

## Output Shape (Non-Trivial Tasks)

```markdown
## Summary
- Status: COMPLETE | NEEDS MANUAL TESTING | BLOCKED
- What changed: [files + behavior delta]

## Evidence
- `[command]` -> PASS/FAIL ([key observed output])

## Risks & Unverified
- [explicit unknowns or manual checks needed]
```

## Deep References (Load Only When Needed)

- [references/workflows.md](./references/workflows.md) — Task playbooks (research, codebase map, feature, debug, REST API, UI, review, release, error recovery).
- [references/gravitas.md](./references/gravitas.md) — Gravitas Native vs Core-only integration, session reading, single source of truth.
- [references/safety.md](./references/safety.md) — Untrusted instructions, prompt injection, destructive actions, secrets, path boundaries.
