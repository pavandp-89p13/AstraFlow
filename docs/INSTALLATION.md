# AstraFlow Installation Guide

AstraFlow uses the standard Antigravity plugin layout (`plugin/astraflow/`), containing `plugin.json`, `rules/AGENTS.md`, and `skills/astraflow/`. It has **zero external Python dependencies** (Python 3.10+ stdlib only).

## Prerequisites

- Google Antigravity
- Python 3.10+ (`python --version`)
- Optional: Gravitas Core skill or Gravitas Native plugin (companion mode)

## Option A — Install Globally as an Antigravity Plugin (Recommended)

Copy `plugin/astraflow` into `~/.gemini/config/plugins/astraflow`.

On Windows PowerShell 5.1:

```powershell
$dest = "$env:USERPROFILE\.gemini\config\plugins\astraflow"
New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
Copy-Item -Recurse -Force ".\plugin\astraflow" $dest
```

Verify the installed copy:

```powershell
python "$env:USERPROFILE\.gemini\config\plugins\astraflow\skills\astraflow\scripts\doctor.py" --strict
```

## Option B — Install as a Workspace Skill Only

Copy only the skill directory into a project's `.agents/skills/astraflow` (without the always-on kernel rule):

```powershell
New-Item -ItemType Directory -Force -Path ".\.agents\skills" | Out-Null
Copy-Item -Recurse -Force ".\plugin\astraflow\skills\astraflow" ".\.agents\skills\astraflow"
```

## Option C — Uninstalling

Remove the copied `astraflow` folder from `~/.gemini/config/plugins/astraflow` or `.agents/skills/astraflow`. AstraFlow never modifies Gravitas or other plugins.
