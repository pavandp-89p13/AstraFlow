# AstraFlow Task Playbooks

Load the relevant section only when needed.

## 1. Codebase Understanding / Research
- **Mode:** `research` (read-only).
- Locate entry points, config/manifests, and tests first in parallel.
- Trace callers/callees rather than reading unrelated directories.
- Separate observed code facts (`file:line`) from inferences and missing information.
- Surface contradictory evidence explicitly; verify recency before presenting time-sensitive facts as current, and never fabricate sources or URLs.
- Do not modify files.

## 2. Bug Fixing
- **Mode:** `debug`.
- Reproduce the failure first with a concrete command or failing test.
- Form 1–2 falsifiable root-cause hypotheses before editing.
- Make the smallest targeted fix addressing the root cause (not a symptom patch or skipped test).
- Re-run the reproducer plus related regression tests.

## 3. Feature / REST API Implementation
- **Mode:** `implement`.
- Confirm input/output contract, error codes, edge cases, and non-goals before coding.
- Validate inputs explicitly at boundaries; avoid changing unrelated APIs or auth.
- Add unit/integration tests covering happy path + invalid input + edge cases.
- Verify no unintended files changed (`git status` / `git diff`).

## 4. Responsive UI Work
- **Mode:** `implement`.
- Preserve existing design tokens and layout conventions.
- Check mobile, tablet, and desktop breakpoints, overflow, focus order, and contrast.
- Verify build/typecheck and inspect rendered output if browser/screenshot tools exist; otherwise mark visual verification as needing manual check.

## 5. Security Review / Testing
- **Mode:** `security-review` (read-only) unless fixes are explicitly requested.
- Check injection vectors (command, path traversal, SQL, prompt), auth/authz boundaries, secret exposure, unsafe defaults, and input validation.
- Never execute destructive exploit payloads against production or unauthorized targets.
- Report severity, exact location, reproduction rationale, and minimal fix.

## 6. Release Preparation
- **Mode:** `implement` (local prep) + user checkpoint before publish/push/tag.
- Run clean full test suite, check changelog/version/docs parity, inspect `git status` and staged diff for secrets or stray artifacts.
- Stop and request explicit confirmation before publishing, tagging public releases, or running irreversible actions.

## 7. Error Recovery & Circuit Breaker
- Same failure **x2**: stop patching symptoms; switch to root-cause diagnosis (`replan`).
- Same strategy **x2**: discard strategy and choose a materially different approach.
- Verification cycles **>3** without convergence: stop, preserve state, report concrete blocker and options to the user.
- After interruption or resume: re-read files targeted by prior edits or failures before mutating again.

## 8. Completion Gate Checklist
- Every requested requirement checked against observed output (no stubbed or incomplete code left behind).
- Check `git status` / `git diff` to ensure no unrelated files modified or temporary junk left behind.
- Known limitations, skipped checks, and manual verification steps stated plainly.
