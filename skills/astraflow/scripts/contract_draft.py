#!/usr/bin/env python3
"""Draft a Gravitas-compatible task contract with safe scope validation.

Never writes to `.gravitas/sessions/` and never bypasses Gravitas enforcement.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from gravitas_bridge import VALID_MODES, detect_gravitas, validate_contract  # noqa: E402
from intent import analyze_intent  # noqa: E402

_WIN_RESERVED = frozenset({
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
})
_SENSITIVE_NAMES = frozenset({
    ".env", ".npmrc", ".pypirc", ".netrc",
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519",
    "credentials.json", "secrets.json", "secrets.yaml", "secrets.yml",
})
_SENSITIVE_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".p8")
_SENSITIVE_PREFIXES = (".env.", ".git/hooks", ".git/config", ".ssh/", ".aws/")


def normalize_scope_path(raw: str, workspace: Path | None = None) -> str:
    """Normalize and validate a workspace-relative scope path.

    Raises ValueError for traversal, absolute paths, NUL bytes, colons/NTFS ADS,
    trailing dots/spaces, Windows reserved names, sensitive credential/hook
    paths, or symlinks escaping `workspace` (when supplied).
    """
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Scope path must be a non-empty string")
    if "\x00" in raw:
        raise ValueError(f"Scope path contains NUL byte: {raw!r}")

    # Reject Windows drive-letter absolute paths or UNC paths
    if re.match(r"^[A-Za-z]:", raw) or raw.startswith(("\\\\", "//", "/")):
        raise ValueError(f"Scope path must be workspace-relative: {raw!r}")

    posix_str = raw.replace("\\", "/")
    posix = PurePosixPath(posix_str)
    parts = [p for p in posix.parts if p not in ("", ".")]
    if not parts:
        raise ValueError(f"Scope path resolves to empty or root: {raw!r}")

    for part in parts:
        if part == "..":
            raise ValueError(f"Scope path traversal denied: {raw!r}")
        if ":" in part:
            raise ValueError(f"Colon / NTFS alternate data stream denied in scope: {raw!r}")
        if part.endswith((" ", ".")):
            raise ValueError(f"Trailing dot or space denied in Windows path segment: {raw!r}")
        stem = part.split(".")[0].upper()
        if stem in _WIN_RESERVED:
            raise ValueError(f"Windows reserved device name denied in scope: {raw!r}")

    normalized = "/".join(parts)
    lower = normalized.lower()
    leaf = parts[-1].lower()
    if (
        leaf in _SENSITIVE_NAMES
        or leaf.startswith(".env.")
        or leaf.endswith(_SENSITIVE_SUFFIXES)
        or any(lower == p.rstrip("/") or lower.startswith(p) for p in _SENSITIVE_PREFIXES)
        or "/.git/hooks" in f"/{lower}"
        or "/.git/config" in f"/{lower}"
        or "/.ssh/" in f"/{lower}"
        or "/.aws/" in f"/{lower}"
    ):
        raise ValueError(f"Sensitive path denied in write scope: {raw!r}")

    if workspace is not None:
        ws_resolved = Path(workspace).resolve(strict=False)
        cursor = ws_resolved
        for part in parts:
            cursor = cursor / part
            try:
                is_link = cursor.is_symlink()
                is_junc = hasattr(cursor, "is_junction") and cursor.is_junction()
                if is_link or is_junc:
                    raise ValueError(f"Symlink or junction denied in write scope: {raw!r}")
            except OSError:
                pass
        candidate_resolved = (ws_resolved / normalized).resolve(strict=False)
        try:
            candidate_resolved.relative_to(ws_resolved)
        except ValueError as exc:
            raise ValueError(f"Resolved scope path escapes workspace: {raw!r}") from exc

    return normalized


def draft_contract(
    request: str,
    scope: list[str] | None = None,
    mode: str | None = None,
    budget: str = "balanced",
    acceptance_criteria: list[str] | None = None,
    non_goals: list[str] | None = None,
    home: Path | None = None,
    workspace: Path | None = None,
) -> dict[str, Any]:
    """Draft a validated Gravitas-compatible contract dictionary."""
    if budget not in {"eco", "balanced", "deep"}:
        raise ValueError(f"Invalid budget profile: {budget!r} (expected eco|balanced|deep)")

    intent = analyze_intent(request, context_files=scope or [])
    chosen_mode = mode if mode is not None else intent["mode"]
    if chosen_mode not in VALID_MODES:
        raise ValueError(f"Invalid mode: {chosen_mode!r}")

    # Default unsafe/injection requests to read-only security-review unless explicitly overridden.
    if mode is None and "untrusted_or_injection_pattern" in intent["safety_flags"]:
        chosen_mode = "security-review"

    read_only = chosen_mode in {"answer", "research", "plan", "review", "security-review"}
    validated_scope: list[str] = []
    if not read_only:
        for item in (scope or []):
            norm = normalize_scope_path(item, workspace=workspace)
            if norm not in validated_scope:
                validated_scope.append(norm)

    criteria = [c.strip() for c in (acceptance_criteria or []) if isinstance(c, str) and c.strip()]
    if not criteria:
        if read_only:
            criteria = [
                f"Delivers grounded {chosen_mode} output citing inspected paths/evidence",
                "Makes no file modifications",
            ]
        else:
            criteria = [
                "Implements requested behavior within declared allowed_write_scope",
                "Passes targeted executable verification covering changed behavior and edge cases",
            ]

    verification = "full" if intent["risk"] == "high" or budget == "deep" else ("affected" if intent["risk"] == "medium" else "targeted")
    gravitas = detect_gravitas(home=home)

    contract: dict[str, Any] = {
        "mode": chosen_mode,
        "objective": intent["goal"] or "Clarify objective before executing",
        "acceptance_criteria": criteria,
        "non_goals": list(non_goals or ["Do not modify unrelated files or disable checks"]),
        "risk": intent["risk"],
        "budget": budget,
        "allowed_write_scope": validated_scope,
        "verification": verification,
        "requires_confirmation": bool(intent["risk"] == "high" or "destructive_command_pattern" in intent["safety_flags"]),
        "advisory_only": not gravitas["runtime_hook_enforcement"],
        "safety_flags": intent["safety_flags"],
    }

    issues = validate_contract(contract)
    if issues:
        raise ValueError(f"Generated invalid contract: {'; '.join(issues)}")

    return contract


def _atomic_write_json(path: Path, payload: dict[str, Any], force: bool) -> None:
    if path.exists() and not force:
        raise FileExistsError(f"Refusing to overwrite existing file without --force: {path}")
    # Never write directly into .gravitas/sessions/ (resolve symlinks and .. first).
    resolved = path.resolve(strict=False).as_posix().lower()
    if "/.gravitas/sessions/" in f"{resolved}/" or resolved.endswith("/.gravitas/sessions"):
        raise ValueError("AstraFlow refuses to write directly into .gravitas/sessions/ (owned by Gravitas).")

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".astraflow_", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.write("\n")
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Draft a Gravitas-compatible contract.json payload.")
    parser.add_argument("--request", required=True, help="Task objective/request text.")
    parser.add_argument("--scope", nargs="*", default=[], help="Workspace-relative allowed write paths.")
    parser.add_argument("--mode", default=None, help="Explicit contract mode override.")
    parser.add_argument("--budget", default="balanced", choices=("eco", "balanced", "deep"))
    parser.add_argument("--criterion", action="append", dest="criteria", default=[], help="Acceptance criterion (repeatable).")
    parser.add_argument("--non-goal", action="append", dest="non_goals", default=[], help="Non-goal (repeatable).")
    parser.add_argument("--output", default=None, help="Optional output file path (refuses overwrite without --force).")
    parser.add_argument("--workspace", default=None, help="Optional workspace root for symlink/escape checks on --scope.")
    parser.add_argument("--force", action="store_true", help="Allow overwriting existing --output file.")
    args = parser.parse_args(argv)

    try:
        contract = draft_contract(
            request=args.request,
            scope=args.scope,
            mode=args.mode,
            budget=args.budget,
            acceptance_criteria=args.criteria,
            non_goals=args.non_goals,
            workspace=Path(args.workspace) if args.workspace else None,
        )
        if args.output:
            _atomic_write_json(Path(args.output), contract, force=args.force)
    except (ValueError, FileExistsError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    print(json.dumps(contract, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
