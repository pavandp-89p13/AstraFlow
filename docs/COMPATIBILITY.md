# Compatibility Matrix

| Environment / Feature | Status | Notes |
|---|---|---|
| Windows 11 + PowerShell 5.1 | Tested | All scripts, unit tests, and `doctor.py` verified locally |
| Python 3.12.10 (stdlib only) | Tested | Minimum declared target: Python 3.10+ |
| Python 3.10 / 3.11 | Untested | Uses only 3.10+ stdlib features (`from __future__ import annotations`, `str \| None`) |
| macOS / Linux | Untested | Uses `pathlib.Path` and portable stdlib calls; verify locally before relying on it |
| Gravitas Core skill (`~/.gemini/config/skills/gravitas`) | Tested (live) | Detected cleanly; advisory-only (`runtime_hook_enforcement: false`) |
| Gravitas Native plugin (`hooks.json`) | Tested (synthetic fixtures only) | Not installed on development machine; delegates enforcement when enabled |
| Core-only (no Gravitas) | Tested (synthetic fixtures) | Advisory workflow + local helper scripts; no runtime hook enforcement |
| `agy` CLI | Absent locally | `doctor.py` handles missing `agy` cleanly (`antigravity_cli_detected: false`) |
| `gh` CLI | Absent locally | Not required by AstraFlow scripts |
| Real Antigravity UI plugin discovery | Needs manual testing | Follow [MANUAL_TESTING.md](./MANUAL_TESTING.md) |
