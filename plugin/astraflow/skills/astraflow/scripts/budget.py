#!/usr/bin/env python3
"""Track tool calls, failures, verification cycles, and circuit breakers.

Token counts are strictly optional caller-supplied observations (`None` when
unavailable). Never guesses or fabricates token usage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROFILES: dict[str, dict[str, int]] = {
    "eco": {"max_tool_calls": 20, "max_verify_cycles": 3, "max_same_failure": 2, "max_same_strategy": 2},
    "balanced": {"max_tool_calls": 50, "max_verify_cycles": 3, "max_same_failure": 2, "max_same_strategy": 2},
    "deep": {"max_tool_calls": 100, "max_verify_cycles": 4, "max_same_failure": 2, "max_same_strategy": 2},
}
_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def validate_session_id(session_id: str) -> str:
    if not isinstance(session_id, str) or not _SESSION_ID_RE.match(session_id):
        raise ValueError(
            f"Invalid session id {session_id!r}: must match ^[A-Za-z0-9][A-Za-z0-9_-]{{0,63}}$"
        )
    return session_id


def _session_path(state_dir: Path, session_id: str) -> Path:
    sid = validate_session_id(session_id)
    return Path(state_dir) / f"{sid}.json"


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".budget_", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.replace(tmp_path, path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _load_state(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Budget session not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Malformed budget state file {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Budget state must be a JSON object: {path}")
    required = ("session_id", "profile", "limits", "tool_calls", "verify_cycles", "failure_fingerprints", "strategy_counts")
    for key in required:
        if key not in data:
            raise ValueError(f"Malformed budget state missing key {key!r}: {path}")
    return data


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_session(
    state_dir: Path,
    session_id: str,
    profile: str = "balanced",
    max_tokens: int | None = None,
    force: bool = False,
) -> dict[str, Any]:
    if profile not in PROFILES:
        raise ValueError(f"Invalid profile: {profile!r}")
    if max_tokens is not None and max_tokens <= 0:
        raise ValueError("max_tokens must be > 0 when provided")

    path = _session_path(state_dir, session_id)
    if path.exists() and not force:
        raise FileExistsError(f"Budget session already exists: {path} (use --force to reset)")

    limits = dict(PROFILES[profile])
    limits["max_tokens"] = max_tokens  # type: ignore[assignment]
    state: dict[str, Any] = {
        "session_id": session_id,
        "profile": profile,
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
        "limits": limits,
        "tool_calls": 0,
        "verify_cycles": 0,
        "observed_tokens": None,  # stays None unless real token counts are reported
        "failure_fingerprints": {},
        "strategy_counts": {},
        "exact_retry_blocked": False,
        "history": [],
    }
    _atomic_write_json(path, state)
    return state


def record_event(
    state_dir: Path,
    session_id: str,
    kind: str,
    name: str,
    status: str = "ok",
    strategy: str | None = None,
    detail: str = "",
    tokens_used: int | None = None,
) -> dict[str, Any]:
    if kind not in {"tool", "verify"}:
        raise ValueError(f"Invalid event kind: {kind!r} (expected tool|verify)")
    if status not in {"ok", "fail"}:
        raise ValueError(f"Invalid status: {status!r} (expected ok|fail)")
    if tokens_used is not None and tokens_used < 0:
        raise ValueError("tokens_used must be >= 0")

    path = _session_path(state_dir, session_id)
    state = _load_state(path)

    state["tool_calls"] = int(state["tool_calls"]) + 1
    if kind == "verify":
        state["verify_cycles"] = int(state["verify_cycles"]) + 1

    if tokens_used is not None:
        prev = state.get("observed_tokens")
        state["observed_tokens"] = (int(prev) if prev is not None else 0) + tokens_used

    fingerprint: str | None = None
    if status == "fail":
        raw_fp = f"{kind}|{name}|{detail.strip()}"
        fingerprint = hashlib.sha256(raw_fp.encode("utf-8")).hexdigest()[:16]
        fp_map = state["failure_fingerprints"]
        fp_map[fingerprint] = int(fp_map.get(fingerprint, 0)) + 1
        if fp_map[fingerprint] >= int(state["limits"]["max_same_failure"]):
            state["exact_retry_blocked"] = True
        if strategy:
            s_map = state["strategy_counts"]
            s_map[strategy] = int(s_map.get(strategy, 0)) + 1

    state["updated_at"] = _now_iso()
    state.setdefault("history", []).append({
        "at": state["updated_at"],
        "kind": kind,
        "name": name,
        "status": status,
        "strategy": strategy,
        "fingerprint": fingerprint,
        "tokens_used": tokens_used,
    })
    # Cap stored history to keep state files bounded.
    if len(state["history"]) > 200:
        state["history"] = state["history"][-200:]

    _atomic_write_json(path, state)
    return evaluate_budget(state)


def evaluate_budget(state: dict[str, Any]) -> dict[str, Any]:
    limits = state["limits"]
    tool_calls = int(state["tool_calls"])
    verify_cycles = int(state["verify_cycles"])
    max_tools = int(limits["max_tool_calls"])
    max_verify = int(limits["max_verify_cycles"])
    max_same_fail = int(limits["max_same_failure"])
    max_same_strat = int(limits["max_same_strategy"])
    max_tokens = limits.get("max_tokens")
    observed_tokens = state.get("observed_tokens")

    fp_counts = state.get("failure_fingerprints", {})
    strat_counts = state.get("strategy_counts", {})
    max_fp = max((int(v) for v in fp_counts.values()), default=0)
    max_strat = max((int(v) for v in strat_counts.values()), default=0)

    triggers: list[str] = []
    recommendation = "proceed"

    if verify_cycles > max_verify:
        triggers.append(f"verify_cycles_exceeded:{verify_cycles}>{max_verify}")
        recommendation = "blocked"
    if tool_calls >= max_tools:
        triggers.append(f"tool_budget_reached:{tool_calls}>={max_tools}")
        recommendation = "blocked"
    if max_tokens is not None and observed_tokens is not None and int(observed_tokens) >= int(max_tokens):
        triggers.append(f"token_budget_reached:{observed_tokens}>={max_tokens}")
        recommendation = "blocked"
    if max_strat >= max_same_strat:
        triggers.append(f"same_strategy_repeated:{max_strat}>={max_same_strat}")
        if recommendation != "blocked":
            recommendation = "replan"
    if max_fp >= max_same_fail:
        triggers.append(f"same_failure_repeated:{max_fp}>={max_same_fail}")
        if recommendation == "proceed":
            recommendation = "diagnose"

    return {
        "session_id": state["session_id"],
        "profile": state["profile"],
        "status": recommendation,
        "triggers": triggers,
        "tool_calls": tool_calls,
        "max_tool_calls": max_tools,
        "verify_cycles": verify_cycles,
        "max_verify_cycles": max_verify,
        "observed_tokens": observed_tokens,
        "max_tokens": max_tokens,
        "max_same_failure_count": max_fp,
        "max_same_strategy_count": max_strat,
    }


def check_session(state_dir: Path, session_id: str) -> dict[str, Any]:
    path = _session_path(state_dir, session_id)
    return evaluate_budget(_load_state(path))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AstraFlow budget and circuit-breaker tracker.")
    parser.add_argument("--state-dir", default=".astraflow/budgets", help="Directory for budget state JSON files.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize a new budget session.")
    p_init.add_argument("--session-id", required=True)
    p_init.add_argument("--profile", default="balanced", choices=tuple(PROFILES.keys()))
    p_init.add_argument("--max-tokens", type=int, default=None)
    p_init.add_argument("--force", action="store_true")

    p_rec = sub.add_parser("record", help="Record a tool call or verification cycle.")
    p_rec.add_argument("--session-id", required=True)
    p_rec.add_argument("--kind", required=True, choices=("tool", "verify"))
    p_rec.add_argument("--name", required=True)
    p_rec.add_argument("--status", default="ok", choices=("ok", "fail"))
    p_rec.add_argument("--strategy", default=None)
    p_rec.add_argument("--detail", default="")
    p_rec.add_argument("--tokens-used", type=int, default=None)

    p_chk = sub.add_parser("check", help="Evaluate circuit breakers for a session.")
    p_chk.add_argument("--session-id", required=True)

    args = parser.parse_args(argv)
    state_dir = Path(args.state_dir)

    try:
        if args.command == "init":
            result = init_session(state_dir, args.session_id, args.profile, args.max_tokens, args.force)
            result = evaluate_budget(result)
        elif args.command == "record":
            result = record_event(
                state_dir, args.session_id, args.kind, args.name,
                status=args.status, strategy=args.strategy,
                detail=args.detail, tokens_used=args.tokens_used,
            )
        else:
            result = check_session(state_dir, args.session_id)
    except (ValueError, FileNotFoundError, FileExistsError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
