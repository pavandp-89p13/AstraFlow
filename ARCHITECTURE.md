# AstraFlow Architecture

## Design Goals

1. **Minimal & Proportional:** Simple tasks stay fast and direct; complex, ambiguous, or risky tasks activate structured framing, planning, contracts, and recovery.
2. **Companion, Not Fork:** Integrate alongside Gravitas without modifying, vendoring, or duplicating its hooks, evidence ledger, policy engine, or Stop gate.
3. **Honest Enforcement Boundaries:** Clearly distinguish **Gravitas Native mode** (runtime hook enforcement delegated to Gravitas) from **Core-only mode** (advisory instructions + local helper scripts).
4. **Zero External Dependencies:** All scripts and tests use Python 3.10+ standard library only for frictionless Windows/macOS/Linux portability.
5. **Single Source of Truth & Direct GitHub Install:** The repository root itself is the canonical Antigravity plugin root (`plugin.json`, `rules/`, `skills/`) so `agy plugin install https://github.com/pavandp-89p13/AstraFlow` works without subdirectory selection or duplicated bundles.

## Component Layout

```text
<repo-root>/
├── plugin.json                     # Antigravity v1 plugin manifest (no hooks.json)
├── README.md                       # Pre-install card docs + Quick Install
├── INSTALLATION.md                 # Full install, update, uninstall & troubleshooting
├── USAGE.md                        # Agent & helper-script usage guide
├── CHANGELOG.md                    # Semantic version history
├── rules/
│   └── AGENTS.md                   # Concise kernel rule (1,812 bytes LF, < 24 KB limit)
└── skills/
    └── astraflow/
        ├── SKILL.md                # Progressive-disclosure main workflow
        ├── references/
        │   ├── workflows.md        # Playbooks: research, build, debug, review, release, recovery
        │   ├── gravitas.md         # Companion contract: Native vs Core-only responsibilities
        │   └── safety.md           # Prompt-injection, secrets, destructive ops, path bounds
        └── scripts/
            ├── gravitas_bridge.py  # Read-only Gravitas Core/Native & session/contract inspection
            ├── intent.py           # Task intent, ambiguity, risk, facts/assumptions/unknowns
            ├── plan.py             # Adaptive plan generator (direct/compact/deep/replan)
            ├── contract_draft.py   # Gravitas-compatible contract.json drafter
            ├── budget.py           # Budget & failure-retry circuit-breaker tracker
            └── doctor.py           # Diagnostics across Python, OS, version, Gravitas, state
```

Development-only directories (`tests/`, `benchmarks/`, `docs/`) sit alongside the plugin directories and contain no `SKILL.md`, `rules/`, or `hooks.json`, so they remain inert at runtime.

## Architectural Decision Records (ADRs)

### ADR-001: No Competing `hooks.json` in AstraFlow
- **Context:** Antigravity merges hooks sequentially from all plugins. User/workspace hooks run synchronously and fail open. Gravitas Native owns `PreToolUse`, `PostToolUse`, and `Stop` enforcement.
- **Decision:** Ship **no** `hooks.json` in the AstraFlow plugin root. Delegate hook-level enforcement to Gravitas Native when detected; document Core-only mode explicitly as advisory.
- **Consequences:** Zero duplicate enforcement, zero Stop-gate loops, zero critical-path latency regression from AstraFlow.

### ADR-002: Companion Mode Detection (`gravitas_bridge.py`)
- **Context:** On this machine, Gravitas Core skill is installed, while Gravitas Native plugin is absent.
- **Decision:** Classify runtime mode into:
  - `gravitas-native`: Native plugin detected with `hooks.json` (and enabled flag reported accurately). Delegates policy, scope lock, evidence ledger, and Stop gate to Gravitas.
  - `gravitas-core`: Core skill detected without Native hooks. Uses AstraFlow scripts for planning/drafting plus Gravitas advisory references; no hook enforcement claimed.
  - `core-only`: Neither Gravitas Native nor Core detected. Standalone AstraFlow advisory workflow + deterministic helper scripts.
- **Safety:** Malformed `import_manifest.json`, `contract.json`, `state.json`, `evidence.jsonl`, or `failures.jsonl` produce structured warnings and `degraded`/`invalid_state` indicators — never silently treated as valid/passing.

### ADR-003: Standard Library Only + `unittest`
- **Context:** `pytest` is not installed globally; mission requires minimal dependencies and clean Windows execution.
- **Decision:** Use Python 3.12 stdlib (`argparse`, `json`, `pathlib`, `dataclasses`, `re`, `hashlib`, `unittest`, `tempfile`, `subprocess`).
- **Consequences:** Works out of the box on Windows PowerShell 5.1 with zero `pip install` steps.

### ADR-004: Honest Telemetry & Benchmark Harness
- **Context:** Python scripts inside a skill cannot directly read Gemini's hidden token counters unless the host/caller passes them.
- **Decision:** Record `null` when token counts or execution timings are unavailable. Never estimate or fabricate scores, token counts, or model outputs. The benchmark harness separates task specs (`benchmarks/tasks.json`), deterministic evaluators, and recorded run artifacts (`benchmarks/runs/`).

### ADR-005: Advisory Safety Defaults & Injection Resistance
- **Context:** Untrusted repository files, issues, and tool outputs can contain indirect prompt injections (OWASP LLM01:2025).
- **Decision:** `intent.py` and `contract_draft.py` sanitize control characters, bound input sizes, restrict proposed write scopes to normalized workspace-relative paths (rejecting `..`, drive escapes, symlinks/sensitive dotfiles like `.env`, `.ssh`, `.git/hooks`), default ambiguous/high-risk requests to read-only (`plan`/`research`/`security-review`) or `migration` (confirmed), and never execute arbitrary shell commands.

## Data Flow

```mermaid
flowchart LR
    U["User Request"] --> K["AGENTS.md Kernel Rule"]
    K --> T{"Trivial & Low-Risk?"}
    T -- "Yes" --> D["Direct Action + Targeted Check"]
    T -- "No" --> S["AstraFlow SKILL.md"]
    S --> I["intent.py"]
    I --> A{"Ambiguous?"}
    A -- "Yes" --> Q["Focused Clarifying Questions"]
    A -- "No" --> P["plan.py"]
    P --> G["gravitas_bridge.py"]
    G -- "gravitas-native" --> C["contract_draft.py -> Gravitas Native Enforces"]
    G -- "gravitas-core / core-only" --> B["budget.py + Advisory Execution"]
    C --> V["Executable Verification"]
    B --> V
```
