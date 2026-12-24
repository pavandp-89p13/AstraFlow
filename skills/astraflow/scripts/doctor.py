#!/usr/bin/env python3
"""AstraFlow diagnostics: environment, plugin integrity, Gravitas mode, and session health."""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from gravitas_bridge import detect_gravitas, inspect_sessions  # noqa: E402

ANTIGRAVITY_RULE_BYTE_LIMIT = 24_000


def _check_skill_bundle(skill_root: Path) -> dict[str, Any]:
    plugin_root = skill_root.parents[1] if len(skill_root.parents) >= 2 else skill_root
    plugin_json = plugin_root / "plugin.json"
    rule_file = plugin_root / "rules" / "AGENTS.md"
    skill_file = skill_root / "SKILL.md"
    hooks_file = plugin_root / "hooks.json"

    issues: list[str] = []
    plugin_valid = False
    plugin_version: str | None = None
    if plugin_json.is_file():
        try:
            data = json.loads(plugin_json.read_text(encoding="utf-8"))
            plugin_valid = isinstance(data, dict) and isinstance(data.get("name"), str) and bool(data["name"])
            if not plugin_valid:
                issues.append("plugin.json missing non-empty string 'name'")
            elif "version" in data:
                if isinstance(data["version"], str) and data["version"].strip():
                    plugin_version = data["version"].strip()
                else:
                    issues.append("plugin.json 'version' must be a non-empty string when present")
        except (OSError, json.JSONDecodeError) as exc:
            issues.append(f"plugin.json invalid: {exc}")
    else:
        issues.append(f"plugin.json not found at {plugin_json}")

    rule_bytes = rule_file.stat().st_size if rule_file.is_file() else None
    if rule_bytes is None:
        issues.append(f"Kernel rule AGENTS.md not found at {rule_file}")
    elif rule_bytes > ANTIGRAVITY_RULE_BYTE_LIMIT:
        issues.append(f"Kernel rule AGENTS.md exceeds 24,000 byte limit ({rule_bytes} bytes)")

    skill_present = skill_file.is_file()
    if not skill_present:
        issues.append(f"SKILL.md not found at {skill_file}")

    if hooks_file.exists():
        issues.append("Unexpected hooks.json present in AstraFlow bundle (violates single-source-of-truth design)")

    expected_scripts = (
        "gravitas_bridge.py",
        "intent.py",
        "plan.py",
        "contract_draft.py",
        "budget.py",
        "doctor.py",
    )
    missing_scripts = [name for name in expected_scripts if not (skill_root / "scripts" / name).is_file()]
    if missing_scripts:
        issues.append(f"Missing AstraFlow helper scripts: {', '.join(missing_scripts)}")

    return {
        "skill_root": str(skill_root),
        "plugin_root": str(plugin_root),
        "plugin_json_valid": plugin_valid,
        "plugin_version": plugin_version,
        "skill_md_present": skill_present,
        "kernel_rule_bytes": rule_bytes,
        "kernel_rule_within_limit": rule_bytes is not None and rule_bytes <= ANTIGRAVITY_RULE_BYTE_LIMIT,
        "competing_hooks_json_present": hooks_file.exists(),
        "missing_scripts": missing_scripts,
        "issues": issues,
    }


def run_doctor(workspace: Path | None = None, home: Path | None = None, env: dict[str, str] | None = None) -> dict[str, Any]:
    skill_root = Path(__file__).resolve().parents[1]
    bundle = _check_skill_bundle(skill_root)
    gravitas = detect_gravitas(home=home, env=env)
    ws = Path(workspace) if workspace is not None else Path.cwd()
    sessions = inspect_sessions(ws)

    warnings = list(gravitas["warnings"]) + list(sessions["warnings"])
    healthy = (
        not bundle["issues"]
        and sys.version_info >= (3, 10)
        and sessions["state_health"] != "degraded"
    )

    return {
        "status": "ok" if healthy else "degraded",
        "environment": {
            "os": platform.system(),
            "release": platform.release(),
            "python_version": platform.python_version(),
            "python_supported": sys.version_info >= (3, 10),
            "git_available": shutil.which("git") is not None,
            "is_windows": os.name == "nt",
            "workspace": str(ws),
        },
        "astraflow_bundle": bundle,
        "gravitas": gravitas,
        "gravitas_sessions": sessions,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Diagnose AstraFlow installation, Gravitas mode, and session health.")
    parser.add_argument("--workspace", default=None, help="Workspace path to inspect for .gravitas/sessions/.")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if status is degraded.")
    args = parser.parse_args(argv)

    report = run_doctor(workspace=Path(args.workspace) if args.workspace else None)
    print(json.dumps(report, indent=2))
    if args.strict and report["status"] != "ok":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
