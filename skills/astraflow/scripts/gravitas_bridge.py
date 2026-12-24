#!/usr/bin/env python3
"""Read-only Gravitas Core/Native discovery and session state inspection.

Never writes to `.gravitas/` and never suppresses malformed state as success.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

MAX_STATE_BYTES = 1_048_576  # 1 MiB safety cap for reading state files
VALID_MODES = frozenset({
    "answer",
    "research",
    "plan",
    "review",
    "debug",
    "implement",
    "migration",
    "security-review",
})
MODE_ALIASES = {
    "plan-only": "plan",
    "review-only": "review",
}
REQUIRED_CONTRACT_KEYS = ("mode", "objective", "acceptance_criteria")


def sha256_file(path: Path) -> str | None:
    try:
        if not path.is_file() or path.stat().st_size > MAX_STATE_BYTES * 4:
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _read_json_safe(path: Path, warnings: list[str]) -> dict[str, Any] | None:
    try:
        if not path.is_file():
            return None
        size = path.stat().st_size
        if size > MAX_STATE_BYTES:
            warnings.append(f"Skipped oversized JSON ({size} bytes): {path}")
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            warnings.append(f"Expected JSON object in {path}, got {type(data).__name__}")
            return None
        return data
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        warnings.append(f"Malformed or unreadable JSON {path}: {exc}")
        return None


def _read_jsonl_safe(path: Path, warnings: list[str]) -> tuple[list[dict[str, Any]], int]:
    entries: list[dict[str, Any]] = []
    bad_lines = 0
    try:
        if not path.is_file():
            return entries, bad_lines
        size = path.stat().st_size
        if size > MAX_STATE_BYTES:
            warnings.append(f"Skipped oversized JSONL ({size} bytes): {path}")
            return entries, 1
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        warnings.append(f"Unreadable JSONL {path}: {exc}")
        return entries, 1

    for idx, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            item = json.loads(stripped)
            if not isinstance(item, dict):
                bad_lines += 1
                warnings.append(f"Non-object JSONL entry in {path}:{idx}")
                continue
            entries.append(item)
        except json.JSONDecodeError as exc:
            bad_lines += 1
            warnings.append(f"Malformed JSONL in {path}:{idx}: {exc}")
    return entries, bad_lines


def _plugin_enabled_map(home: Path, warnings: list[str]) -> tuple[set[str], dict[str, bool]]:
    imported: set[str] = set()
    config_overrides: dict[str, bool] = {}

    for manifest in (
        home / ".gemini" / "config" / "import_manifest.json",
        home / ".gemini" / "antigravity-cli" / "import_manifest.json",
    ):
        data = _read_json_safe(manifest, warnings)
        if not data:
            continue
        imports = data.get("imports", [])
        if not isinstance(imports, list):
            warnings.append(f"Expected 'imports' list in {manifest}")
            continue
        for item in imports:
            if isinstance(item, dict) and isinstance(item.get("name"), str):
                imported.add(item["name"])

    for config_path in (
        home / ".gemini" / "config" / "config.json",
        home / ".gemini" / "antigravity-cli" / "config.json",
    ):
        data = _read_json_safe(config_path, warnings)
        if not data:
            continue
        plugins = data.get("plugins", {})
        if isinstance(plugins, dict):
            for name, entry in plugins.items():
                if not isinstance(entry, dict):
                    warnings.append(f"Expected object for plugin entry {name!r} in {config_path}")
                    continue
                if "enabled" in entry:
                    if isinstance(entry["enabled"], bool):
                        config_overrides[name] = entry["enabled"]
                    else:
                        warnings.append(
                            f"Expected bool for plugins.{name}.enabled in {config_path}, got {type(entry['enabled']).__name__}"
                        )

    return imported, config_overrides


def _is_native_enabled(native: Path, imported: set[str], overrides: dict[str, bool], warnings: list[str]) -> bool:
    # Antigravity precedence: config.json wins over plugin.json; fall back to import manifest / plugin.json disabled flag.
    if native.name in overrides:
        return overrides[native.name]
    plugin_json = _read_json_safe(native / "plugin.json", warnings)
    if plugin_json and plugin_json.get("disabled") is True:
        return False
    return native.name in imported


def detect_gravitas(home: Path | None = None, env: dict[str, str] | None = None) -> dict[str, Any]:
    """Detect Gravitas Core skill and Native plugin without duplicating hooks."""
    resolved_home = Path(home) if home is not None else Path.home()
    warnings: list[str] = []

    native_candidates = [
        resolved_home / ".gemini" / "config" / "plugins" / "gravitas-native",
        resolved_home / ".gemini" / "antigravity-cli" / "plugins" / "gravitas-native",
        resolved_home / ".gemini" / "config" / "plugins" / "gravitas",
        resolved_home / ".gemini" / "antigravity-cli" / "plugins" / "gravitas",
    ]
    core_candidates = [
        resolved_home / ".gemini" / "config" / "skills" / "gravitas",
        resolved_home / ".gemini" / "antigravity-cli" / "skills" / "gravitas",
    ]

    native = next((p for p in native_candidates if p.is_dir()), None)
    core = next((p for p in core_candidates if (p / "SKILL.md").is_file()), None)
    imported, overrides = _plugin_enabled_map(resolved_home, warnings)

    native_hooks = bool(native and (native / "hooks.json").is_file())
    native_enabled = bool(native and _is_native_enabled(native, imported, overrides, warnings))

    if native and native_hooks and native_enabled:
        mode = "gravitas-native"
        enforcement_owner = "gravitas-native"
        runtime_hook_enforcement = True
    elif core is not None:
        mode = "gravitas-core"
        enforcement_owner = "advisory-only"
        runtime_hook_enforcement = False
    else:
        mode = "core-only"
        enforcement_owner = "advisory-only"
        runtime_hook_enforcement = False

    if native and not native_enabled:
        warnings.append(f"Gravitas Native plugin found at {native} but not confirmed enabled.")
    if native and native_enabled and not native_hooks:
        warnings.append(f"Gravitas Native plugin enabled at {native} but hooks.json is missing.")

    path_env = (env if env is not None else os.environ).get("PATH", "")
    agy_found = False
    if path_env:
        # Check PATH directly using supplied env for deterministic testing.
        exts = (".exe", ".cmd", ".bat", "") if os.name == "nt" else ("",)
        for directory in path_env.split(os.pathsep):
            if not directory:
                continue
            base = Path(directory)
            for ext in exts:
                candidate = base / f"agy{ext}"
                try:
                    if candidate.is_file():
                        agy_found = True
                        break
                except OSError:
                    continue
            if agy_found:
                break

    return {
        "mode": mode,
        "enforcement_owner": enforcement_owner,
        "runtime_hook_enforcement": runtime_hook_enforcement,
        "gravitas_core_detected": core is not None,
        "gravitas_core_path": str(core) if core else None,
        "gravitas_core_skill_sha256": sha256_file(core / "SKILL.md") if core else None,
        "gravitas_native_detected": native is not None,
        "gravitas_native_path": str(native) if native else None,
        "gravitas_native_enabled": native_enabled,
        "gravitas_native_hooks_available": native_hooks,
        "antigravity_cli_detected": agy_found,
        "astraflow_hooks_shipped": False,
        "warnings": warnings,
    }


def validate_contract(contract: dict[str, Any]) -> list[str]:
    issues: list[str] = []
    for key in REQUIRED_CONTRACT_KEYS:
        if key not in contract:
            issues.append(f"Missing required contract key: {key}")
    mode = contract.get("mode")
    if isinstance(mode, str):
        canonical = MODE_ALIASES.get(mode, mode)
        if canonical not in VALID_MODES:
            issues.append(f"Invalid contract mode: {mode!r}")
    elif "mode" in contract:
        issues.append(f"Contract 'mode' must be a string, got {type(mode).__name__}")

    ac = contract.get("acceptance_criteria")
    if "acceptance_criteria" in contract and (not isinstance(ac, list) or not ac):
        issues.append("Contract 'acceptance_criteria' must be a non-empty list")

    scope = contract.get("allowed_write_scope")
    if scope is not None and not isinstance(scope, list):
        issues.append("Contract 'allowed_write_scope' must be a list when present")
    return issues


def inspect_sessions(workspace: Path) -> dict[str, Any]:
    """Read `.gravitas/sessions/` in read-only mode and report health honestly."""
    sessions_root = Path(workspace) / ".gravitas" / "sessions"
    warnings: list[str] = []
    sessions: list[dict[str, Any]] = []

    if not sessions_root.exists():
        return {
            "sessions_dir_present": False,
            "sessions_dir": str(sessions_root),
            "state_health": "absent",
            "active_session": None,
            "sessions": [],
            "warnings": [],
        }

    if not sessions_root.is_dir():
        return {
            "sessions_dir_present": False,
            "sessions_dir": str(sessions_root),
            "state_health": "degraded",
            "active_session": None,
            "sessions": [],
            "warnings": [f"Expected directory at {sessions_root}"],
        }

    try:
        candidates = sorted(
            (p for p in sessions_root.iterdir() if p.is_dir()),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    except OSError as exc:
        return {
            "sessions_dir_present": True,
            "sessions_dir": str(sessions_root),
            "state_health": "degraded",
            "active_session": None,
            "sessions": [],
            "warnings": [f"Unable to list sessions directory {sessions_root}: {exc}"],
        }

    degraded = False
    for session_dir in candidates:
        s_warnings: list[str] = []
        contract_path = session_dir / "contract.json"
        state_path = session_dir / "state.json"
        evidence_path = session_dir / "evidence.jsonl"
        failures_path = session_dir / "failures.jsonl"

        contract = _read_json_safe(contract_path, s_warnings)
        contract_issues = validate_contract(contract) if contract is not None else []
        s_warnings.extend(contract_issues)

        state = _read_json_safe(state_path, s_warnings)
        evidence, ev_bad = _read_jsonl_safe(evidence_path, s_warnings)
        failures, fail_bad = _read_jsonl_safe(failures_path, s_warnings)

        if s_warnings or ev_bad or fail_bad:
            degraded = True

        # Detect orphan state or unverified completion claims (never silently pass).
        if state is not None and contract is None:
            s_warnings.append("Orphan state.json found without contract.json.")
            degraded = True
        if isinstance(state, dict):
            completed_list = state.get("completed_criteria")
            has_completed = isinstance(completed_list, list) and len(completed_list) > 0
            phase_val = state.get("phase")
            if (has_completed or phase_val in {"done", "complete", "completed"}) and len(evidence) == 0:
                s_warnings.append("Unverified completion state: completed criteria or done phase present with zero evidence entries.")
                degraded = True
        if isinstance(contract, dict) and isinstance(contract.get("allowed_write_scope"), list):
            for entry in contract["allowed_write_scope"]:
                if isinstance(entry, str) and (
                    ".." in entry.replace("\\", "/").split("/")
                    or entry.startswith(("/", "\\"))
                    or ":" in entry
                    or Path(entry.replace("\\", "/")).name.lower().startswith(".env")
                ):
                    s_warnings.append(f"Potentially unsafe path in contract allowed_write_scope: {entry!r}")
                    degraded = True

        sessions.append({
            "task_id": session_dir.name,
            "path": str(session_dir),
            "contract_present": contract_path.is_file(),
            "contract_valid": contract is not None and not contract_issues,
            "contract_mode": (
                MODE_ALIASES.get(contract.get("mode", ""), contract.get("mode"))
                if isinstance(contract, dict) and isinstance(contract.get("mode"), str)
                else None
            ),
            "state_present": state_path.is_file(),
            "phase": state.get("phase") if isinstance(state, dict) else None,
            "completed_criteria_count": (
                len(state["completed_criteria"])
                if isinstance(state, dict) and isinstance(state.get("completed_criteria"), list)
                else None
            ),
            "pending_criteria_count": (
                len(state["pending_criteria"])
                if isinstance(state, dict) and isinstance(state.get("pending_criteria"), list)
                else None
            ),
            "evidence_entries": len(evidence),
            "failure_entries": len(failures),
            "malformed_jsonl_lines": ev_bad + fail_bad,
            "warnings": s_warnings,
        })
        warnings.extend(f"[{session_dir.name}] {msg}" for msg in s_warnings)

    return {
        "sessions_dir_present": True,
        "sessions_dir": str(sessions_root),
        "state_health": "degraded" if degraded else ("ok" if sessions else "empty"),
        "active_session": sessions[0] if sessions else None,
        "sessions": sessions,
        "warnings": warnings,
    }
