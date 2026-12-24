# Compatibility Matrix

| Environment / Feature | Status | Notes |
|---|---|---|
| Windows 11 + PowerShell 5.1 | Tested | All scripts, unit tests, isolated install/uninstall/reinstall, and `doctor.py` verified locally |
| Python 3.12.10 (stdlib only) | Tested | Minimum declared target: Python 3.10+ |
| Python 3.10 / 3.11 | Untested | Uses only 3.10+ stdlib features (`from __future__ import annotations`, `str \| None`) |
| macOS / Linux | Untested (static checks pass) | Uses `pathlib.Path`, `#!/usr/bin/env python3`, LF line endings (`.gitattributes`), and Git mode `100755` on helper scripts; verify on a live Linux/macOS machine before production reliance |
| Gravitas Core skill (`~/.gemini/config/skills/gravitas`) | Tested (live) | Detected cleanly; advisory-only (`runtime_hook_enforcement: false`) |
| Gravitas Native plugin (`hooks.json`) | Tested (synthetic fixtures only) | Not installed on development machine; delegates enforcement when enabled |
| Core-only (no Gravitas) | Tested (synthetic fixtures) | Advisory workflow + local helper scripts; no runtime hooks |
| Antigravity CLI (`agy plugin install`) | Verified against official docs; absent locally | Repo root matches `https://antigravity.google/docs/plugins` and `https://antigravity.google/schemas/v1/plugin.json`; live CLI test pending on a machine with `agy` installed |
| `gh` CLI | Absent locally | Not required by AstraFlow scripts |
| Real Antigravity UI plugin discovery | Previously verified locally for `0.1.0-rc2`; `0.1.0-rc3` UI reload pending | Follow [MANUAL_TESTING.md](./MANUAL_TESTING.md) |
