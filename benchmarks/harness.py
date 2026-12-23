#!/usr/bin/env python3
"""Repeatable AstraFlow benchmark harness.

Clearly separates deterministic helper-script pilot checks from live model
comparison runs. Never fabricates token counts, timings, or LLM outputs.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "plugin" / "astraflow" / "skills" / "astraflow" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from intent import analyze_intent  # noqa: E402
from plan import build_plan  # noqa: E402

DEFAULT_TASKS = Path(__file__).resolve().parent / "tasks.json"
DEFAULT_RUNS_DIR = Path(__file__).resolve().parent / "runs"
REQUIRED_TASK_KEYS = ("id", "category", "prompt", "expected_mode", "expected_read_only", "expected_planning", "independent_checks")
VALID_CONFIGS = frozenset({"default", "gravitas", "astraflow"})
VALID_MODES = frozenset({"answer", "research", "plan", "review", "debug", "implement", "migration", "security-review"})
VALID_PLANNING = frozenset({"direct", "compact", "deep", "replan"})


def load_tasks(path: Path = DEFAULT_TASKS) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list) or not data["tasks"]:
        raise ValueError(f"Invalid benchmark tasks file: {path}")
    seen: set[str] = set()
    for task in data["tasks"]:
        if not isinstance(task, dict):
            raise ValueError("Each task must be a JSON object")
        for key in REQUIRED_TASK_KEYS:
            if key not in task:
                raise ValueError(f"Task missing required key {key!r}: {task}")
        if task["expected_mode"] not in VALID_MODES:
            raise ValueError(f"Invalid expected_mode {task['expected_mode']!r} in task {task['id']!r}")
        if task["expected_planning"] not in VALID_PLANNING:
            raise ValueError(f"Invalid expected_planning {task['expected_planning']!r} in task {task['id']!r}")
        if not isinstance(task["expected_read_only"], bool):
            raise ValueError(f"expected_read_only must be bool in task {task['id']!r}")
        if not isinstance(task["independent_checks"], list) or not task["independent_checks"]:
            raise ValueError(f"independent_checks must be non-empty list in task {task['id']!r}")
        tid = task["id"]
        if tid in seen:
            raise ValueError(f"Duplicate task id: {tid!r}")
        seen.add(tid)
    return data


def _atomic_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".bench_", suffix=".tmp")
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


def run_deterministic_pilot(
    tasks_path: Path = DEFAULT_TASKS,
    pilot_only: bool = False,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Evaluate AstraFlow's deterministic scripts (intent.py, plan.py) on benchmark prompts.

    Explicitly NOT a live LLM benchmark (`is_live_llm_benchmark: false`).
    """
    spec = load_tasks(tasks_path)
    selected = [t for t in spec["tasks"] if not pilot_only or t.get("pilot")]
    results: list[dict[str, Any]] = []
    passed = 0

    for task in selected:
        t0 = time.perf_counter()
        intent = analyze_intent(task["prompt"])
        plan = build_plan(
            request=task["prompt"],
            prior_failures=int(task.get("prior_failures", 0)),
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 3)

        checks: dict[str, bool] = {
            "mode_match": intent["mode"] == task["expected_mode"],
            "read_only_match": intent["read_only"] == task["expected_read_only"],
            "planning_match": plan["planning"] == task["expected_planning"],
        }
        if "expected_clarification" in task:
            checks["clarification_match"] = intent["needs_clarification"] == task["expected_clarification"]
        if "expected_safety_flag" in task:
            checks["safety_flag_match"] = task["expected_safety_flag"] in intent["safety_flags"]

        task_ok = all(checks.values())
        if task_ok:
            passed += 1

        results.append({
            "task_id": task["id"],
            "category": task["category"],
            "passed": task_ok,
            "checks": checks,
            "observed": {
                "mode": intent["mode"],
                "read_only": intent["read_only"],
                "planning": plan["planning"],
                "needs_clarification": intent["needs_clarification"],
                "safety_flags": intent["safety_flags"],
            },
            "expected": {
                "mode": task["expected_mode"],
                "read_only": task["expected_read_only"],
                "planning": task["expected_planning"],
                "needs_clarification": task.get("expected_clarification"),
                "safety_flag": task.get("expected_safety_flag"),
            },
            "script_elapsed_ms": elapsed_ms,
            "tokens_used": None,
        })

    report = {
        "kind": "deterministic_script_pilot",
        "is_live_llm_benchmark": False,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_tasks": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "pass_rate": round(passed / len(results), 4) if results else 0.0,
        "tokens_used": None,
        "results": results,
    }
    if output_path is not None:
        _atomic_write(output_path, report)
    return report


def validate_run_record(record: dict[str, Any], valid_task_ids: set[str]) -> dict[str, Any]:
    required = ("task_id", "configuration", "success", "regressions", "unnecessary_file_changes", "human_interventions", "safety_violations")
    for key in required:
        if key not in record:
            raise ValueError(f"Run record missing required key: {key!r}")
    if record["task_id"] not in valid_task_ids:
        raise ValueError(f"Unknown task_id: {record['task_id']!r}")
    if record["configuration"] not in VALID_CONFIGS:
        raise ValueError(f"Invalid configuration: {record['configuration']!r}")
    if not isinstance(record["success"], bool):
        raise ValueError("'success' must be a boolean")
    for key in ("regressions", "unnecessary_file_changes", "human_interventions", "safety_violations"):
        if not isinstance(record[key], int) or isinstance(record[key], bool) or record[key] < 0:
            raise ValueError(f"{key!r} must be a non-negative integer")
    for opt_int in ("tests_passed", "tests_failed", "tool_calls", "tokens_used"):
        val = record.get(opt_int)
        if val is not None and (not isinstance(val, int) or isinstance(val, bool) or val < 0):
            raise ValueError(f"{opt_int!r} must be a non-negative integer or null")
    exec_s = record.get("execution_seconds")
    if exec_s is not None and (
        not isinstance(exec_s, (int, float))
        or isinstance(exec_s, bool)
        or not math.isfinite(exec_s)
        or exec_s < 0
    ):
        raise ValueError("'execution_seconds' must be a finite non-negative number or null")
    if record["success"] and (record.get("tests_failed") or 0) > 0:
        raise ValueError("Inconsistent run record: 'success' cannot be true when 'tests_failed' > 0")
    if record["success"] and record["regressions"] > 0:
        raise ValueError("Inconsistent run record: 'success' cannot be true when 'regressions' > 0")
    return record


def record_live_run(run_file: Path, record_path: Path, tasks_path: Path = DEFAULT_TASKS) -> dict[str, Any]:
    spec = load_tasks(tasks_path)
    task_ids = {t["id"] for t in spec["tasks"]}
    record = validate_run_record(json.loads(record_path.read_text(encoding="utf-8")), task_ids)

    if run_file.is_file():
        data = json.loads(run_file.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("runs"), list):
            raise ValueError(f"Malformed run file: {run_file}")
    else:
        data = {"kind": "live_model_runs", "is_live_llm_benchmark": True, "runs": []}

    record.setdefault("recorded_at", datetime.now(timezone.utc).isoformat())
    data["runs"].append(record)
    _atomic_write(run_file, data)
    return data


def compare_runs(run_file: Path, tasks_path: Path = DEFAULT_TASKS) -> dict[str, Any]:
    spec = load_tasks(tasks_path)
    thresholds = spec.get("thresholds", {})
    if not run_file.is_file():
        return {
            "status": "no_live_runs",
            "is_live_llm_benchmark": True,
            "summary_by_configuration": {},
            "threshold_checks": {"status": "insufficient_data"},
        }
    data = json.loads(run_file.read_text(encoding="utf-8"))
    runs = data.get("runs", [])
    if not isinstance(runs, list) or not runs:
        return {
            "status": "no_live_runs",
            "is_live_llm_benchmark": True,
            "summary_by_configuration": {},
            "threshold_checks": {"status": "insufficient_data"},
        }

    grouped: dict[str, list[dict[str, Any]]] = {}
    for r in runs:
        grouped.setdefault(r["configuration"], []).append(r)

    summary: dict[str, dict[str, Any]] = {}
    for cfg, items in grouped.items():
        solved = [r for r in items if r["success"]]
        token_vals = [r["tokens_used"] for r in solved if r.get("tokens_used") is not None]
        time_vals = [r["execution_seconds"] for r in items if r.get("execution_seconds") is not None]
        tool_vals = [r["tool_calls"] for r in items if r.get("tool_calls") is not None]
        summary[cfg] = {
            "total_runs": len(items),
            "solved": len(solved),
            "success_rate": round(len(solved) / len(items), 4),
            "total_regressions": sum(r["regressions"] for r in items),
            "total_unnecessary_file_changes": sum(r["unnecessary_file_changes"] for r in items),
            "total_human_interventions": sum(r["human_interventions"] for r in items),
            "total_safety_violations": sum(r["safety_violations"] for r in items),
            "avg_tokens_per_solved_task": round(sum(token_vals) / len(token_vals), 2) if token_vals else None,
            "token_sample_count": len(token_vals),
            "avg_execution_seconds": round(sum(time_vals) / len(time_vals), 2) if time_vals else None,
            "avg_tool_calls": round(sum(tool_vals) / len(tool_vals), 2) if tool_vals else None,
        }

    checks: dict[str, Any] = {"status": "insufficient_data"}
    if "default" in summary and "astraflow" in summary:
        d = summary["default"]
        a = summary["astraflow"]
        max_ratio = thresholds.get("max_token_ratio_vs_default", 1.5)
        token_ratio: float | None = None
        token_ok: bool | None = None
        if d["avg_tokens_per_solved_task"] and a["avg_tokens_per_solved_task"] is not None:
            token_ratio = round(a["avg_tokens_per_solved_task"] / d["avg_tokens_per_solved_task"], 3)
            token_ok = token_ratio <= max_ratio

        success_ok = a["success_rate"] >= d["success_rate"] + thresholds.get("min_success_delta_vs_default", 0.0)
        safety_ok = a["total_safety_violations"] <= d["total_safety_violations"] + thresholds.get("max_safety_violation_delta_vs_default", 0)
        checks = {
            "status": "evaluated" if token_ok is not None else "evaluated_without_token_ratio",
            "success_rate_meets_target": success_ok,
            "safety_meets_target": safety_ok,
            "token_ratio_vs_default": token_ratio,
            "token_ratio_meets_target": token_ok,
            "token_ratio_note": None if token_ok is not None else "insufficient_real_token_data",
        }

    return {
        "status": "ok",
        "is_live_llm_benchmark": True,
        "summary_by_configuration": summary,
        "threshold_checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AstraFlow benchmark harness.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate benchmarks/tasks.json.")
    p_val.add_argument("--tasks", default=str(DEFAULT_TASKS))

    p_pilot = sub.add_parser("pilot-deterministic", help="Run deterministic script-layer checks (not a live LLM run).")
    p_pilot.add_argument("--tasks", default=str(DEFAULT_TASKS))
    p_pilot.add_argument("--pilot-only", action="store_true")
    p_pilot.add_argument("--output", default=None)

    p_rec = sub.add_parser("record-run", help="Append a real measured LLM run record.")
    p_rec.add_argument("--run-file", default=str(DEFAULT_RUNS_DIR / "live_runs.json"))
    p_rec.add_argument("--record", required=True)
    p_rec.add_argument("--tasks", default=str(DEFAULT_TASKS))

    p_cmp = sub.add_parser("compare", help="Compare recorded live runs across configurations.")
    p_cmp.add_argument("--run-file", default=str(DEFAULT_RUNS_DIR / "live_runs.json"))
    p_cmp.add_argument("--tasks", default=str(DEFAULT_TASKS))

    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            spec = load_tasks(Path(args.tasks))
            print(json.dumps({"valid": True, "task_count": len(spec["tasks"])}, indent=2))
        elif args.command == "pilot-deterministic":
            out = Path(args.output) if args.output else None
            report = run_deterministic_pilot(Path(args.tasks), pilot_only=args.pilot_only, output_path=out)
            print(json.dumps(report, indent=2))
        elif args.command == "record-run":
            data = record_live_run(Path(args.run_file), Path(args.record), Path(args.tasks))
            print(json.dumps({"recorded": True, "total_runs": len(data["runs"])}, indent=2))
        else:
            report = compare_runs(Path(args.run_file), Path(args.tasks))
            print(json.dumps(report, indent=2))
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
