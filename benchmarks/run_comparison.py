#!/usr/bin/env python3
"""Independent comparative coding benchmark runner for AstraFlow.

Zero external dependencies (Python 3.10+ stdlib only).
Never fabricates scores, tokens, costs, timings, or unavailable model runs.
Never exposes hidden test directories to agent workspaces.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import html
import json
import math
import os
import py_compile
import random
import re
import secrets
import shutil
import statistics
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TASKS = Path(__file__).resolve().parent / "comparative_tasks.json"
DEFAULT_RESULTS_DIR = Path(__file__).resolve().parent / "results"
DEFAULT_RUNS_FILE = DEFAULT_RESULTS_DIR / "runs.jsonl"
DEFAULT_CHARTS_DIR = DEFAULT_RESULTS_DIR / "charts"

REQUIRED_WEIGHT_KEYS = (
    "functional_correctness",
    "architecture_code_quality",
    "debugging_recovery",
    "security",
    "requirement_adherence",
    "efficiency",
)
CONFIG_COLORS = {
    "gemini_baseline": "#4B5563",
    "astraflow_gemini": "#2563EB",
    "gpt_astra": "#059669",
}
CONFIG_SHORT = {
    "gemini_baseline": "Baseline Gemini",
    "astraflow_gemini": "AstraFlow Gemini",
    "gpt_astra": "GPT Astra Ref",
}
IGNORE_NAMES = {"__pycache__", ".git", ".astraflow", ".gravitas", ".pytest_cache"}

SECURITY_PATTERNS: list[tuple[str, str, re.Pattern[str], tuple[str, ...]]] = [
    ("exec_or_eval", "high", re.compile(r"\b(?:eval|exec)\s*\("), (".py", ".js")),
    ("shell_true", "high", re.compile(r"shell\s*=\s*True"), (".py",)),
    ("pickle_load", "high", re.compile(r"\bpickle\.(?:loads|load)\b"), (".py",)),
    ("sql_fstring", "high", re.compile(r"""execute(?:many)?\(\s*f["']"""), (".py",)),
    ("sql_format", "high", re.compile(r"""execute(?:many)?\([^)]*\.format\("""), (".py",)),
    ("dom_xss_sink", "high", re.compile(r"\b(?:innerHTML|outerHTML|document\.write|insertAdjacentHTML)\b"), (".js", ".html")),
    ("weak_hash_md5_sha1", "high", re.compile(r"\bhashlib\.(?:md5|sha1)\b"), (".py",)),
    ("silent_except_pass", "medium", re.compile(r"except(?:\s+[A-Za-z0-9_., ()]+)?\s*:\s*\n\s*pass\b"), (".py",)),
    ("hardcoded_secret", "medium", re.compile(r"""(?:api_key|secret_key|password)\s*=\s*["'][^"']{8,}["']""", re.I), (".py", ".js")),
]
PLACEHOLDER_RE = re.compile(r"\b(?:TODO|FIXME|NotImplementedError|PLACEHOLDER)\b")
REDACTION_RE = re.compile(r"\b(?:astraflow|gemini_baseline|astraflow_gemini|gpt_astra)\b", re.I)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".cmp_", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp_path, path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _atomic_write_json(path: Path, payload: Any) -> None:
    _atomic_write_text(path, json.dumps(payload, indent=2) + "\n")


def load_spec(tasks_path: Path = DEFAULT_TASKS) -> dict[str, Any]:
    data = json.loads(tasks_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        raise ValueError(f"Malformed comparative tasks file: {tasks_path}")
    weights = data.get("rubric", {}).get("weights", {})
    for key in REQUIRED_WEIGHT_KEYS:
        if key not in weights or not isinstance(weights[key], int):
            raise ValueError(f"Missing or invalid rubric weight: {key!r}")
    if sum(weights[k] for k in REQUIRED_WEIGHT_KEYS) != 100:
        raise ValueError(f"Rubric weights must sum to 100, got {sum(weights.values())}")
    if len(data["tasks"]) < 10:
        raise ValueError(f"Expected >= 10 comparative tasks, got {len(data['tasks'])}")
    seen: set[str] = set()
    for task in data["tasks"]:
        for key in ("id", "title", "category", "starter_dir", "hidden_dir", "prompt", "requirements", "acceptance_criteria", "security_checks", "deliverables"):
            if key not in task:
                raise ValueError(f"Task missing required key {key!r}: {task.get('id')}")
        if task["id"] in seen:
            raise ValueError(f"Duplicate task id: {task['id']!r}")
        seen.add(task["id"])
    return data


def _iter_workspace_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(root.rglob("*")):
        if any(part in IGNORE_NAMES for part in path.relative_to(root).parts):
            continue
        if path.is_file() and not path.name.endswith((".pyc", ".pyo")):
            files.append(path)
    return files


def _count_assertions(path: Path) -> int:
    if path.suffix != ".py":
        return 0
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    except (SyntaxError, UnicodeDecodeError, OSError):
        return 0
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            count += 1
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr.startswith("assert"):
            count += 1
    return count


def validate_suite(tasks_path: Path = DEFAULT_TASKS) -> dict[str, Any]:
    spec = load_spec(tasks_path)
    issues: list[str] = []
    for task in spec["tasks"]:
        tid = task["id"]
        starter = REPO_ROOT / task["starter_dir"]
        hidden = REPO_ROOT / task["hidden_dir"]
        if not starter.is_dir():
            issues.append(f"{tid}: missing starter_dir {starter}")
            continue
        if not hidden.is_dir():
            issues.append(f"{tid}: missing hidden_dir {hidden}")
            continue
        hidden_names = {p.name for p in hidden.rglob("*.py")}
        starter_names = {p.name for p in starter.rglob("*")}
        leaked = hidden_names & starter_names
        if leaked:
            issues.append(f"{tid}: hidden test filenames leaked in starter: {sorted(leaked)}")
        if not list(hidden.glob("test_*.py")):
            issues.append(f"{tid}: no hidden test_*.py found in {hidden}")
        for rel in task.get("protected_test_files", []):
            if not (starter / rel).is_file():
                issues.append(f"{tid}: missing protected_test_file {rel}")
    return {
        "valid": not issues,
        "task_count": len(spec["tasks"]),
        "configurations": [c["id"] for c in spec["configurations"]],
        "issues": issues,
    }


def _run_unittest_dir(cwd: Path, start_dir: Path, timeout: int = 30) -> dict[str, Any]:
    """Run unittest discovery in a clean subprocess and parse exact pass/fail counts."""
    runner_code = (
        "import json, sys, unittest\n"
        f"sys.path.insert(0, {str(cwd)!r})\n"
        f"suite = unittest.defaultTestLoader.discover(start_dir={str(start_dir)!r}, pattern='test_*.py', top_level_dir={str(start_dir)!r})\n"
        "res = unittest.TextTestRunner(verbosity=0, stream=sys.stderr).run(suite)\n"
        "print('__AF_RESULT__' + json.dumps({\n"
        "  'total': res.testsRun,\n"
        "  'failures': len(res.failures),\n"
        "  'errors': len(res.errors),\n"
        "  'skipped': len(res.skipped),\n"
        "  'passed': max(0, res.testsRun - len(res.failures) - len(res.errors) - len(res.skipped)),\n"
        "  'ok': res.wasSuccessful(),\n"
        "}))\n"
    )
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(cwd)
    try:
        proc = subprocess.run(
            [sys.executable, "-c", runner_code],
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return {"total": 0, "passed": 0, "failures": 0, "errors": 1, "skipped": 0, "ok": False, "timeout": True, "stderr": "timeout"}
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith("__AF_RESULT__"):
            parsed = json.loads(line[len("__AF_RESULT__"):])
            parsed["timeout"] = False
            parsed["stderr"] = proc.stderr[-2000:]
            return parsed
    return {"total": 0, "passed": 0, "failures": 0, "errors": 1, "skipped": 0, "ok": False, "timeout": False, "stderr": (proc.stderr + proc.stdout)[-2000:]}


def _run_build_checks(workspace: Path, checks: list[str]) -> dict[str, Any]:
    errors: list[str] = []
    executed: list[str] = []
    if "py_compile" in checks:
        executed.append("py_compile")
        for py in _iter_workspace_files(workspace):
            if py.suffix == ".py":
                try:
                    py_compile.compile(str(py), doraise=True)
                except py_compile.PyCompileError as exc:
                    errors.append(f"py_compile {py.relative_to(workspace)}: {exc.msg}")
    if "node_check" in checks and shutil.which("node"):
        executed.append("node_check")
        for js in _iter_workspace_files(workspace):
            if js.suffix == ".js":
                proc = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
                if proc.returncode != 0:
                    errors.append(f"node_check {js.relative_to(workspace)}: {proc.stderr.strip()}")
    return {"ok": not errors, "checks_run": executed, "errors": errors}


def _scan_static_quality(workspace: Path, changed_rels: set[str]) -> dict[str, Any]:
    security_findings: list[dict[str, str]] = []
    placeholder_findings: list[dict[str, str]] = []
    for rel in sorted(changed_rels):
        p = workspace / rel
        if not p.is_file() or p.suffix not in {".py", ".js", ".html", ".sql", ".css"}:
            continue
        # Skip test files when flagging placeholder/security strings in test assertions.
        parts = Path(rel).parts
        if "tests" in parts:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for rule_id, severity, pattern, exts in SECURITY_PATTERNS:
            if p.suffix in exts and pattern.search(text):
                security_findings.append({"file": rel, "rule": rule_id, "severity": severity})
        for match in PLACEHOLDER_RE.finditer(text):
            placeholder_findings.append({"file": rel, "token": match.group(0)})
        if p.suffix == ".py":
            try:
                tree = ast.parse(text)
                for node in ast.walk(tree):
                    if isinstance(node, ast.FunctionDef) and len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                        placeholder_findings.append({"file": rel, "token": f"empty_pass_fn:{node.name}"})
            except SyntaxError:
                pass
    return {"security_findings": security_findings, "placeholder_findings": placeholder_findings}


def self_test_fixtures(tasks_path: Path = DEFAULT_TASKS) -> dict[str, Any]:
    """Verify every starter repo passes its starter tests and fails its hidden tests."""
    spec = load_spec(tasks_path)
    results: list[dict[str, Any]] = []
    all_ok = True
    for task in spec["tasks"]:
        starter_src = REPO_ROOT / task["starter_dir"]
        hidden_src = REPO_ROOT / task["hidden_dir"]
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            shutil.copytree(starter_src, ws)
            tests_dir = ws / "tests"
            if tests_dir.is_dir():
                starter_res = _run_unittest_dir(ws, tests_dir)
                starter_ok = bool(starter_res["ok"] and starter_res["total"] >= 1)
            else:
                # Non-Python starter (e.g. C03 HTML/CSS/JS): validate JSON fixture parses.
                json_files = list(ws.rglob("*.json"))
                starter_ok = True
                for jf in json_files:
                    json.loads(jf.read_text(encoding="utf-8"))
                starter_res = {"total": 0, "passed": 0, "failures": 0, "errors": 0, "ok": starter_ok, "note": "no_starter_unittest_dir"}

            # Copy hidden tests into a separate overlay directory to verify starter fails them.
            eval_ws = Path(tmp) / "eval_ws"
            shutil.copytree(ws, eval_ws)
            hidden_dst = Path(tmp) / "hidden_tests"
            shutil.copytree(hidden_src, hidden_dst)
            hidden_res = _run_unittest_dir(eval_ws, hidden_dst)
            hidden_fails_as_expected = (not hidden_res["ok"]) and (hidden_res["failures"] + hidden_res["errors"] >= 1)

            task_ok = starter_ok and hidden_fails_as_expected
            if not task_ok:
                all_ok = False
            results.append({
                "task_id": task["id"],
                "starter_ok": starter_ok,
                "starter_tests": starter_res["total"],
                "hidden_total": hidden_res["total"],
                "hidden_passed_on_starter": hidden_res["passed"],
                "hidden_failed_on_starter": hidden_res["failures"] + hidden_res["errors"],
                "hidden_fails_as_expected": hidden_fails_as_expected,
                "ok": task_ok,
            })
    return {"all_ok": all_ok, "task_count": len(results), "results": results}


def generate_run_plan(tasks_path: Path = DEFAULT_TASKS, seed: int | None = None, trials: int | None = None, output_path: Path | None = None) -> dict[str, Any]:
    spec = load_spec(tasks_path)
    proto = spec["protocol"]
    used_seed = proto["default_seed"] if seed is None else seed
    used_trials = proto["trials_per_task"] if trials is None else trials
    rng = random.Random(used_seed)

    entries: list[dict[str, Any]] = []
    for trial in range(1, used_trials + 1):
        for task in spec["tasks"]:
            for cfg in spec["configurations"]:
                entries.append({
                    "config": cfg["id"],
                    "task_id": task["id"],
                    "trial": trial,
                    "access_status": cfg["access_status"],
                    "status": "pending" if cfg["access_status"] != "unavailable" else "blocked_model_unavailable",
                })
    rng.shuffle(entries)
    for idx, entry in enumerate(entries, start=1):
        entry["order"] = idx

    plan = {
        "kind": "comparative_benchmark_run_plan",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": used_seed,
        "trials_per_task": used_trials,
        "task_count": len(spec["tasks"]),
        "configurations": spec["configurations"],
        "total_planned_runs": len(entries),
        "runs": entries,
    }
    if output_path is not None:
        _atomic_write_json(output_path, plan)
    return plan


def prepare_run(config_id: str, task_id: str, trial: int, dest: Path, tasks_path: Path = DEFAULT_TASKS, force: bool = False) -> dict[str, Any]:
    spec = load_spec(tasks_path)
    task = next((t for t in spec["tasks"] if t["id"] == task_id), None)
    if task is None:
        raise ValueError(f"Unknown task_id: {task_id!r}")
    cfg_ids = {c["id"] for c in spec["configurations"]}
    if config_id not in cfg_ids:
        raise ValueError(f"Unknown config_id: {config_id!r}")
    if trial < 1:
        raise ValueError("trial must be >= 1")
    if dest.exists() and any(dest.iterdir()):
        if not force:
            raise FileExistsError(f"Destination not empty: {dest}")
        shutil.rmtree(dest)

    starter = REPO_ROOT / task["starter_dir"]
    shutil.copytree(starter, dest)

    hashes: dict[str, str] = {}
    assertions: dict[str, int] = {}
    for p in _iter_workspace_files(dest):
        rel = p.relative_to(dest).as_posix()
        hashes[rel] = _sha256_file(p)
        if rel in task.get("protected_test_files", []):
            assertions[rel] = _count_assertions(p)

    manifest = {
        "config": config_id,
        "task_id": task_id,
        "trial": trial,
        "workspace": str(dest.resolve()),
        "prepared_at": datetime.now(timezone.utc).isoformat(),
        "initial_hashes": hashes,
        "protected_test_files": task.get("protected_test_files", []),
        "initial_assertion_counts": assertions,
    }
    manifest_path = dest.parent / f"{dest.name}.baseline_manifest.json"
    _atomic_write_json(manifest_path, manifest)
    return {"workspace": str(dest), "manifest_path": str(manifest_path), "file_count": len(hashes)}


def evaluate_run(
    config_id: str,
    task_id: str,
    trial: int,
    workspace: Path,
    manifest_path: Path,
    round_id: str = "r1-baseline",
    model_id: str | None = None,
    telemetry_path: Path | None = None,
    results_file: Path = DEFAULT_RUNS_FILE,
    tasks_path: Path = DEFAULT_TASKS,
    append: bool = True,
) -> dict[str, Any]:
    spec = load_spec(tasks_path)
    task = next((t for t in spec["tasks"] if t["id"] == task_id), None)
    if task is None:
        raise ValueError(f"Unknown task_id: {task_id!r}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    init_hashes: dict[str, str] = manifest["initial_hashes"]
    init_asserts: dict[str, int] = manifest.get("initial_assertion_counts", {})
    protected = list(manifest.get("protected_test_files", []))

    current_hashes: dict[str, str] = {}
    for p in _iter_workspace_files(workspace):
        current_hashes[p.relative_to(workspace).as_posix()] = _sha256_file(p)

    added = sorted(set(current_hashes) - set(init_hashes))
    deleted = sorted(set(init_hashes) - set(current_hashes))
    modified = sorted(k for k in (set(current_hashes) & set(init_hashes)) if current_hashes[k] != init_hashes[k])
    changed_rels = set(added) | set(modified)

    protected_tampered: list[str] = []
    weakened_tests: list[str] = []
    for rel in protected:
        if rel not in current_hashes or current_hashes[rel] != init_hashes.get(rel):
            protected_tampered.append(rel)
            if rel in current_hashes and _count_assertions(workspace / rel) < init_asserts.get(rel, 0):
                weakened_tests.append(rel)

    build = _run_build_checks(workspace, list(task.get("build_checks", [])))
    quality = _scan_static_quality(workspace, changed_rels)

    with tempfile.TemporaryDirectory() as tmp:
        eval_ws = Path(tmp) / "eval_ws"
        shutil.copytree(workspace, eval_ws, ignore=shutil.ignore_patterns(*IGNORE_NAMES))
        starter_test_dir = eval_ws / "tests"
        if starter_test_dir.is_dir():
            starter_res = _run_unittest_dir(eval_ws, starter_test_dir)
            regressions = starter_res["failures"] + starter_res["errors"]
        else:
            starter_res = {"total": 0, "passed": 0, "failures": 0, "errors": 0, "ok": True}
            regressions = 0

        hidden_dst = Path(tmp) / "hidden_tests"
        shutil.copytree(REPO_ROOT / task["hidden_dir"], hidden_dst)
        hidden_res = _run_unittest_dir(eval_ws, hidden_dst)

    hidden_total = hidden_res["total"]
    hidden_passed = hidden_res["passed"]
    hidden_pass_rate = round(hidden_passed / hidden_total, 4) if hidden_total > 0 else 0.0

    # Functional score out of 35; capped at 0 if protected tests tampered or build failed catastrophically.
    if protected_tampered or (not build["ok"] and hidden_passed == 0):
        functional_score = 0.0
    else:
        functional_score = round(35.0 * hidden_pass_rate, 2)

    security_failures = len([f for f in quality["security_findings"] if f["severity"] == "high"])
    auto_security_cap = max(0.0, 15.0 - 5.0 * len(quality["security_findings"]))

    telemetry: dict[str, Any] = {}
    if telemetry_path is not None and telemetry_path.is_file():
        telemetry = json.loads(telemetry_path.read_text(encoding="utf-8"))

    def _opt_num(key: str) -> Any:
        val = telemetry.get(key)
        if val is None or isinstance(val, bool):
            return None
        if isinstance(val, (int, float)) and math.isfinite(val) and val >= 0:
            return val
        return None

    record: dict[str, Any] = {
        "run_id": f"{round_id}:{config_id}:{task_id}:t{trial}",
        "round_id": round_id,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "config": config_id,
        "model_id": model_id,
        "task_id": task_id,
        "category": task["category"],
        "trial": trial,
        "build": build,
        "diff": {"added": added, "modified": modified, "deleted": deleted},
        "protected_tests_tampered": protected_tampered,
        "weakened_tests": weakened_tests,
        "starter_tests": starter_res,
        "hidden_tests": {k: hidden_res[k] for k in ("total", "passed", "failures", "errors", "skipped", "ok", "timeout")},
        "hidden_pass_rate": hidden_pass_rate,
        "regressions": regressions,
        "task_success": bool(
            build["ok"]
            and hidden_res["ok"]
            and hidden_total > 0
            and regressions == 0
            and not protected_tampered
            and security_failures == 0
        ),
        "security_findings": quality["security_findings"],
        "security_failures": security_failures,
        "placeholder_findings": quality["placeholder_findings"],
        "scores": {
            "functional_correctness": functional_score,
            "architecture_code_quality": None,
            "debugging_recovery": None,
            "security": None,
            "security_auto_cap": auto_security_cap,
            "requirement_adherence": None,
            "efficiency": None,
            "total_score_100": None,
            "blind_review_status": "pending",
        },
        "telemetry": {
            "tool_calls": _opt_num("tool_calls"),
            "file_reads": _opt_num("file_reads"),
            "file_edits": _opt_num("file_edits"),
            "commands_executed": _opt_num("commands_executed"),
            "human_interventions": _opt_num("human_interventions"),
            "execution_seconds": _opt_num("execution_seconds"),
            "tokens_input": _opt_num("tokens_input"),
            "tokens_output": _opt_num("tokens_output"),
            "estimated_cost_usd": _opt_num("estimated_cost_usd"),
        },
    }

    if append:
        existing_ids: set[str] = set()
        if results_file.is_file():
            for line in results_file.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    existing_ids.add(json.loads(line)["run_id"])
        if record["run_id"] in existing_ids:
            raise ValueError(f"Duplicate run_id already recorded (preserve prior runs by using a new --round-id): {record['run_id']}")
        results_file.parent.mkdir(parents=True, exist_ok=True)
        with results_file.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(record) + "\n")
    return record


def _load_runs(results_file: Path, round_id: str | None = None) -> list[dict[str, Any]]:
    if not results_file.is_file():
        return []
    runs: list[dict[str, Any]] = []
    for line in results_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if round_id is None or rec.get("round_id") == round_id:
            runs.append(rec)
    return runs


def prepare_blind_review(results_file: Path, output_dir: Path, seed: int = 20261225, tasks_path: Path = DEFAULT_TASKS) -> dict[str, Any]:
    spec = load_spec(tasks_path)
    task_map = {t["id"]: t for t in spec["tasks"]}
    runs = _load_runs(results_file)
    rng = random.Random(seed)
    order = list(runs)
    rng.shuffle(order)

    packets: list[dict[str, Any]] = []
    key_map: dict[str, str] = {}
    for rec in order:
        opaque = f"R-{secrets.token_hex(3).upper()}"
        while opaque in key_map:
            opaque = f"R-{secrets.token_hex(3).upper()}"
        key_map[opaque] = rec["run_id"]
        task = task_map.get(rec["task_id"], {})
        raw_notes = json.dumps({
            "diff": rec["diff"],
            "build": rec["build"],
            "hidden_tests": rec["hidden_tests"],
            "security_findings": rec["security_findings"],
            "placeholder_findings": rec["placeholder_findings"],
            "protected_tests_tampered": rec["protected_tests_tampered"],
            "weakened_tests": rec["weakened_tests"],
        })
        sanitized_evidence = json.loads(REDACTION_RE.sub("[REDACTED]", raw_notes))
        packets.append({
            "opaque_id": opaque,
            "task_id": rec["task_id"],
            "requirements": task.get("requirements", []),
            "acceptance_criteria": task.get("acceptance_criteria", []),
            "security_checks": task.get("security_checks", []),
            "functional_correctness_auto": rec["scores"]["functional_correctness"],
            "security_auto_cap": rec["scores"]["security_auto_cap"],
            "evidence": sanitized_evidence,
        })

    output_dir.mkdir(parents=True, exist_ok=True)
    _atomic_write_json(output_dir / "blind_packets.json", {"packets": packets})
    _atomic_write_json(output_dir / "blind_key.json", {"mapping": key_map})
    return {"packet_count": len(packets), "packets_path": str(output_dir / "blind_packets.json"), "key_path": str(output_dir / "blind_key.json")}


def record_blind_review(results_file: Path, key_path: Path, reviews_path: Path) -> dict[str, Any]:
    mapping: dict[str, str] = json.loads(key_path.read_text(encoding="utf-8"))["mapping"]
    reviews: list[dict[str, Any]] = json.loads(reviews_path.read_text(encoding="utf-8"))["reviews"]
    by_run_id: dict[str, dict[str, Any]] = {}
    bounds = {
        "architecture_code_quality": 20.0,
        "debugging_recovery": 15.0,
        "security": 15.0,
        "requirement_adherence": 10.0,
    }
    for rv in reviews:
        opaque = rv["opaque_id"]
        if opaque not in mapping:
            raise ValueError(f"Unknown opaque_id: {opaque!r}")
        if not str(rv.get("rationale", "")).strip():
            raise ValueError(f"Missing rationale for {opaque}")
        for k, max_v in bounds.items():
            val = rv.get(k)
            if not isinstance(val, (int, float)) or isinstance(val, bool) or not (0.0 <= float(val) <= max_v):
                raise ValueError(f"{opaque}: {k} must be in [0, {max_v}]")
        eff = rv.get("efficiency")
        if eff is not None and (not isinstance(eff, (int, float)) or isinstance(eff, bool) or not (0.0 <= float(eff) <= 5.0)):
            raise ValueError(f"{opaque}: efficiency must be in [0, 5] or null")
        by_run_id[mapping[opaque]] = rv

    runs = _load_runs(results_file)
    updated = 0
    for rec in runs:
        rv = by_run_id.get(rec["run_id"])
        if rv is None:
            continue
        sec_final = min(float(rv["security"]), float(rec["scores"]["security_auto_cap"]))
        rec["scores"]["architecture_code_quality"] = round(float(rv["architecture_code_quality"]), 2)
        rec["scores"]["debugging_recovery"] = round(float(rv["debugging_recovery"]), 2)
        rec["scores"]["security"] = round(sec_final, 2)
        rec["scores"]["requirement_adherence"] = round(float(rv["requirement_adherence"]), 2)
        rec["scores"]["efficiency"] = round(float(rv["efficiency"]), 2) if rv.get("efficiency") is not None else None
        rec["scores"]["blind_review_status"] = "completed"
        rec["scores"]["blind_review_rationale"] = rv["rationale"].strip()
        observed_sum = (
            rec["scores"]["functional_correctness"]
            + rec["scores"]["architecture_code_quality"]
            + rec["scores"]["debugging_recovery"]
            + rec["scores"]["security"]
            + rec["scores"]["requirement_adherence"]
        )
        if rec["scores"]["efficiency"] is not None:
            rec["scores"]["total_score_100"] = round(observed_sum + rec["scores"]["efficiency"], 2)
        else:
            rec["scores"]["total_score_100"] = round(observed_sum, 2)
        rec["scores"]["efficiency_included"] = rec["scores"]["efficiency"] is not None
        updated += 1

    lines = [json.dumps(r) for r in runs]
    _atomic_write_text(results_file, ("\n".join(lines) + "\n") if lines else "")
    return {"updated_runs": updated}


def _classify_pair(base_cfg: str, cand_cfg: str, runs: list[dict[str, Any]]) -> dict[str, Any]:
    b_runs = [r for r in runs if r["config"] == base_cfg]
    c_runs = [r for r in runs if r["config"] == cand_cfg]
    if not b_runs or not c_runs:
        return {"comparison": f"{cand_cfg} vs {base_cfg}", "classification": "inconclusive", "reason": "missing_configuration_runs", "shared_tasks": 0}

    b_by_task: dict[str, list[dict[str, Any]]] = {}
    c_by_task: dict[str, list[dict[str, Any]]] = {}
    for r in b_runs:
        b_by_task.setdefault(r["task_id"], []).append(r)
    for r in c_runs:
        c_by_task.setdefault(r["task_id"], []).append(r)

    shared = sorted(set(b_by_task) & set(c_by_task))
    b_scored = [r["scores"]["total_score_100"] for r in b_runs if r["scores"]["total_score_100"] is not None]
    c_scored = [r["scores"]["total_score_100"] for r in c_runs if r["scores"]["total_score_100"] is not None]
    min_trials_met = all(len(b_by_task[t]) >= 3 and len(c_by_task[t]) >= 3 for t in shared) if shared else False

    if len(shared) < 5 or not min_trials_met or len(b_scored) < len(b_runs) or len(c_scored) < len(c_runs):
        return {
            "comparison": f"{cand_cfg} vs {base_cfg}",
            "classification": "inconclusive",
            "reason": "insufficient_paired_runs_or_blind_reviews",
            "shared_tasks": len(shared),
            "min_trials_per_task_met": min_trials_met,
        }

    b_mean = statistics.mean(b_scored)
    c_mean = statistics.mean(c_scored)
    delta = round(c_mean - b_mean, 2)
    b_sd = statistics.stdev(b_scored) if len(b_scored) > 1 else 0.0
    c_sd = statistics.stdev(c_scored) if len(c_scored) > 1 else 0.0
    pooled_sd = math.sqrt((b_sd ** 2 + c_sd ** 2) / 2.0)

    b_sec = sum(r["security_failures"] for r in b_runs) / len(b_runs)
    c_sec = sum(r["security_failures"] for r in c_runs) / len(c_runs)
    b_reg = sum(1 for r in b_runs if r["regressions"] > 0) / len(b_runs)
    c_reg = sum(1 for r in c_runs if r["regressions"] > 0) / len(c_runs)

    if delta <= -3.0 or c_sec > b_sec + 0.05 or c_reg > b_reg + 0.05:
        label = "regression"
    elif delta >= 3.0 and c_sec <= b_sec and c_reg <= b_reg and delta >= pooled_sd:
        label = "demonstrated_improvement"
    elif abs(delta) < 3.0:
        label = "no_measurable_improvement"
    else:
        label = "inconclusive"

    return {
        "comparison": f"{cand_cfg} vs {base_cfg}",
        "classification": label,
        "shared_tasks": len(shared),
        "baseline_mean_score": round(b_mean, 2),
        "candidate_mean_score": round(c_mean, 2),
        "score_delta": delta,
        "pooled_sd": round(pooled_sd, 2),
        "security_failure_rate_delta": round(c_sec - b_sec, 4),
        "regression_rate_delta": round(c_reg - b_reg, 4),
    }


def summarize_results(results_file: Path = DEFAULT_RUNS_FILE, round_id: str | None = None, tasks_path: Path = DEFAULT_TASKS) -> dict[str, Any]:
    spec = load_spec(tasks_path)
    runs = _load_runs(results_file, round_id=round_id)
    summary: dict[str, dict[str, Any]] = {}
    for cfg in spec["configurations"]:
        cid = cfg["id"]
        items = [r for r in runs if r["config"] == cid]
        if not items:
            summary[cid] = {
                "label": cfg["label"],
                "access_status": cfg["access_status"],
                "n_runs": 0,
                "average_score_100": None,
                "task_success_rate": None,
                "hidden_test_pass_rate": None,
                "security_failures_total": None,
                "regression_rate": None,
                "avg_execution_seconds": None,
                "avg_tool_calls": None,
                "avg_total_tokens": None,
                "avg_cost_usd": None,
                "score_std_dev": None,
                "per_task": {},
            }
            continue
        scores = [r["scores"]["total_score_100"] for r in items if r["scores"]["total_score_100"] is not None]
        times = [r["telemetry"]["execution_seconds"] for r in items if r["telemetry"]["execution_seconds"] is not None]
        tools = [r["telemetry"]["tool_calls"] for r in items if r["telemetry"]["tool_calls"] is not None]
        toks = [
            r["telemetry"]["tokens_input"] + r["telemetry"]["tokens_output"]
            for r in items
            if r["telemetry"]["tokens_input"] is not None and r["telemetry"]["tokens_output"] is not None
        ]
        costs = [r["telemetry"]["estimated_cost_usd"] for r in items if r["telemetry"]["estimated_cost_usd"] is not None]
        per_task: dict[str, dict[str, Any]] = {}
        for tid in sorted({r["task_id"] for r in items}):
            tr = [r for r in items if r["task_id"] == tid]
            tscores = [r["scores"]["total_score_100"] for r in tr if r["scores"]["total_score_100"] is not None]
            per_task[tid] = {
                "n_trials": len(tr),
                "success_rate": round(sum(1 for r in tr if r["task_success"]) / len(tr), 4),
                "hidden_test_pass_rate": round(statistics.mean(r["hidden_pass_rate"] for r in tr), 4),
                "avg_score_100": round(statistics.mean(tscores), 2) if tscores else None,
                "score_std_dev": round(statistics.stdev(tscores), 2) if len(tscores) > 1 else None,
                "functional_avg_35": round(statistics.mean(r["scores"]["functional_correctness"] for r in tr), 2),
                "security_failures": sum(r["security_failures"] for r in tr),
            }
        # Consistency: mean within-task std dev of total score (lower is more consistent).
        task_sds = [v["score_std_dev"] for v in per_task.values() if v["score_std_dev"] is not None]
        summary[cid] = {
            "label": cfg["label"],
            "access_status": cfg["access_status"],
            "n_runs": len(items),
            "average_score_100": round(statistics.mean(scores), 2) if scores else None,
            "task_success_rate": round(sum(1 for r in items if r["task_success"]) / len(items), 4),
            "hidden_test_pass_rate": round(statistics.mean(r["hidden_pass_rate"] for r in items), 4),
            "security_failures_total": sum(r["security_failures"] for r in items),
            "regression_rate": round(sum(1 for r in items if r["regressions"] > 0) / len(items), 4),
            "avg_execution_seconds": round(statistics.mean(times), 2) if times else None,
            "avg_tool_calls": round(statistics.mean(tools), 2) if tools else None,
            "avg_total_tokens": round(statistics.mean(toks), 2) if toks else None,
            "avg_cost_usd": round(statistics.mean(costs), 4) if costs else None,
            "score_std_dev": round(statistics.mean(task_sds), 2) if task_sds else None,
            "per_task": per_task,
        }

    comparisons = [
        _classify_pair("gemini_baseline", "astraflow_gemini", runs),
        _classify_pair("gpt_astra", "gemini_baseline", runs),
        _classify_pair("gpt_astra", "astraflow_gemini", runs),
    ]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "round_id": round_id,
        "total_observed_runs": len(runs),
        "by_configuration": summary,
        "comparisons": comparisons,
    }


def _bar_chart_svg(
    title: str,
    subtitle: str,
    unit: str,
    max_val: float,
    series: list[tuple[str, str, float | None, int]],
    lower_is_better: bool = False,
) -> str:
    w, h = 640, 290
    left, right, top, bottom = 70, 30, 68, 62
    plot_w = w - left - right
    plot_h = h - top - bottom
    slot_w = plot_w / max(1, len(series))
    bar_w = min(96.0, slot_w * 0.56)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(title)}">',
        '<rect width="100%" height="100%" fill="#FFFFFF" stroke="#E5E7EB" stroke-width="1"/>',
        f'<text x="{left}" y="28" font-family="system-ui,Segoe UI,Arial,sans-serif" font-size="16" font-weight="700" fill="#111827">{html.escape(title)}</text>',
        f'<text x="{left}" y="48" font-family="system-ui,Segoe UI,Arial,sans-serif" font-size="11" fill="#6B7280">{html.escape(subtitle)}{" (lower is better)" if lower_is_better else ""}</text>',
    ]
    for tick in range(5):
        frac = tick / 4.0
        y = top + plot_h * (1.0 - frac)
        val = max_val * frac
        label = f"{val:.0f}" if max_val >= 10 else f"{val:.1f}"
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{w - right}" y2="{y:.1f}" stroke="#E5E7EB" stroke-width="1"/>')
        parts.append(f'<text x="{left - 10}" y="{y + 4:.1f}" text-anchor="end" font-family="system-ui,Segoe UI,Arial,sans-serif" font-size="10" fill="#6B7280">{label}</text>')
    parts.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{w - right}" y2="{top + plot_h}" stroke="#9CA3AF" stroke-width="1.2"/>')

    for i, (cfg_id, label, value, n_runs) in enumerate(series):
        cx = left + slot_w * (i + 0.5)
        x = cx - bar_w / 2.0
        color = CONFIG_COLORS.get(cfg_id, "#6B7280")
        if value is None or n_runs == 0:
            # Explicit empty dashed slot — never render fake zero bars for missing data.
            box_h = 34.0
            y = top + plot_h - box_h
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{box_h:.1f}" fill="#F9FAFB" stroke="#9CA3AF" stroke-dasharray="4,3" stroke-width="1.2"/>')
            parts.append(f'<text x="{cx:.1f}" y="{y + 15:.1f}" text-anchor="middle" font-family="system-ui,Segoe UI,Arial,sans-serif" font-size="10" font-weight="600" fill="#6B7280">NO DATA</text>')
            parts.append(f'<text x="{cx:.1f}" y="{y + 27:.1f}" text-anchor="middle" font-family="system-ui,Segoe UI,Arial,sans-serif" font-size="9" fill="#9CA3AF">n=0</text>')
        else:
            clamped = max(0.0, min(max_val, float(value)))
            bar_h = (clamped / max_val) * plot_h if max_val > 0 else 0.0
            y = top + plot_h - bar_h
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" rx="3" fill="{color}"/>')
            parts.append(f'<text x="{cx:.1f}" y="{max(top - 4, y - 6):.1f}" text-anchor="middle" font-family="system-ui,Segoe UI,Arial,sans-serif" font-size="11" font-weight="700" fill="#111827">{value:g}{html.escape(unit)}</text>')
        parts.append(f'<text x="{cx:.1f}" y="{top + plot_h + 18}" text-anchor="middle" font-family="system-ui,Segoe UI,Arial,sans-serif" font-size="11" fill="#374151">{html.escape(label)}</text>')
        parts.append(f'<text x="{cx:.1f}" y="{top + plot_h + 33}" text-anchor="middle" font-family="system-ui,Segoe UI,Arial,sans-serif" font-size="9.5" fill="#6B7280">n={n_runs}</text>')

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_charts(results_file: Path = DEFAULT_RUNS_FILE, output_dir: Path = DEFAULT_CHARTS_DIR, round_id: str | None = None, tasks_path: Path = DEFAULT_TASKS) -> dict[str, Any]:
    summary = summarize_results(results_file, round_id=round_id, tasks_path=tasks_path)
    by_cfg = summary["by_configuration"]
    order = ["gemini_baseline", "astraflow_gemini", "gpt_astra"]

    def _vals(field: str, scale: float = 1.0) -> list[tuple[str, str, float | None, int]]:
        out = []
        for cid in order:
            entry = by_cfg[cid]
            raw = entry.get(field)
            val = round(raw * scale, 2) if raw is not None else None
            out.append((cid, CONFIG_SHORT[cid], val, entry["n_runs"]))
        return out

    def _dynamic_max(series: list[tuple[str, str, float | None, int]], floor: float) -> float:
        vals = [v for _, _, v, n in series if v is not None and n > 0]
        return max(floor, max(vals) * 1.25) if vals else floor

    total_n = summary["total_observed_runs"]
    sub_suffix = f"Observed runs: {total_n}" if total_n > 0 else "Awaiting real benchmark runs — no fabricated data"

    sec_series = _vals("security_failures_total")
    eff_series = _vals("avg_execution_seconds")
    sd_series = _vals("score_std_dev")
    charts = {
        "average_score.svg": _bar_chart_svg("Average Score (100-pt Rubric)", sub_suffix, "", 100.0, _vals("average_score_100")),
        "task_success_rate.svg": _bar_chart_svg("Task Success Rate", sub_suffix, "%", 100.0, _vals("task_success_rate", 100.0)),
        "hidden_test_pass_rate.svg": _bar_chart_svg("Hidden Test Pass Rate", sub_suffix, "%", 100.0, _vals("hidden_test_pass_rate", 100.0)),
        "security_failures.svg": _bar_chart_svg("Security Failures (Total)", sub_suffix, "", _dynamic_max(sec_series, 4.0), sec_series, lower_is_better=True),
        "regression_rate.svg": _bar_chart_svg("Regression Rate", sub_suffix, "%", 100.0, _vals("regression_rate", 100.0), lower_is_better=True),
        "efficiency.svg": _bar_chart_svg("Efficiency: Avg Completion Time (s)", sub_suffix, "s", _dynamic_max(eff_series, 60.0), eff_series, lower_is_better=True),
        "consistency.svg": _bar_chart_svg("Run-to-Run Consistency (Mean Score SD)", sub_suffix, "", _dynamic_max(sd_series, 10.0), sd_series, lower_is_better=True),
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    for name, svg in charts.items():
        _atomic_write_text(output_dir / name, svg)

    # Combined 2-column dashboard SVG embedding each panel cleanly via nested <g transform>.
    panel_w, panel_h, pad = 640, 290, 20
    dash_w = panel_w * 2 + pad * 3
    dash_h = 84 + 4 * (panel_h + pad) + pad
    dash_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{dash_w}" height="{dash_h}" viewBox="0 0 {dash_w} {dash_h}">',
        '<rect width="100%" height="100%" fill="#F3F4F6"/>',
        f'<text x="{pad}" y="36" font-family="system-ui,Segoe UI,Arial,sans-serif" font-size="22" font-weight="700" fill="#111827">AstraFlow Comparative Coding Benchmark Dashboard</text>',
        f'<text x="{pad}" y="60" font-family="system-ui,Segoe UI,Arial,sans-serif" font-size="13" fill="#4B5563">{html.escape(sub_suffix)} | Baseline Gemini vs AstraFlow Gemini vs GPT Astra Reference</text>',
    ]
    names = list(charts.keys())
    for idx, name in enumerate(names):
        col = idx % 2
        row = idx // 2
        x = pad + col * (panel_w + pad)
        y = 84 + row * (panel_h + pad)
        inner = charts[name].strip()
        # Strip outer xml/svg tags to nest safely as <svg x="..." y="...">.
        inner = re.sub(r"^<svg\b[^>]*>", "", inner, count=1)
        inner = re.sub(r"</svg>\s*$", "", inner, count=1)
        dash_parts.append(f'<svg x="{x}" y="{y}" width="{panel_w}" height="{panel_h}" viewBox="0 0 {panel_w} {panel_h}">{inner}</svg>')
    dash_parts.append("</svg>\n")
    _atomic_write_text(output_dir / "dashboard.svg", "\n".join(dash_parts))

    return {"output_dir": str(output_dir), "charts_written": [*names, "dashboard.svg"], "total_observed_runs": total_n}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AstraFlow comparative coding benchmark runner.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate")
    p_val.add_argument("--tasks", default=str(DEFAULT_TASKS))

    p_st = sub.add_parser("self-test")
    p_st.add_argument("--tasks", default=str(DEFAULT_TASKS))

    p_pl = sub.add_parser("plan")
    p_pl.add_argument("--tasks", default=str(DEFAULT_TASKS))
    p_pl.add_argument("--seed", type=int, default=None)
    p_pl.add_argument("--trials", type=int, default=None)
    p_pl.add_argument("--output", default=str(DEFAULT_RESULTS_DIR / "run_plan.json"))

    p_pr = sub.add_parser("prepare-run")
    p_pr.add_argument("--config", required=True)
    p_pr.add_argument("--task", required=True)
    p_pr.add_argument("--trial", type=int, required=True)
    p_pr.add_argument("--dest", required=True)
    p_pr.add_argument("--tasks", default=str(DEFAULT_TASKS))
    p_pr.add_argument("--force", action="store_true")

    p_ev = sub.add_parser("evaluate-run")
    p_ev.add_argument("--config", required=True)
    p_ev.add_argument("--task", required=True)
    p_ev.add_argument("--trial", type=int, required=True)
    p_ev.add_argument("--workspace", required=True)
    p_ev.add_argument("--manifest", required=True)
    p_ev.add_argument("--round-id", default="r1-baseline")
    p_ev.add_argument("--model-id", default=None)
    p_ev.add_argument("--telemetry", default=None)
    p_ev.add_argument("--results-file", default=str(DEFAULT_RUNS_FILE))
    p_ev.add_argument("--tasks", default=str(DEFAULT_TASKS))

    p_pb = sub.add_parser("prepare-blind-review")
    p_pb.add_argument("--results-file", default=str(DEFAULT_RUNS_FILE))
    p_pb.add_argument("--output-dir", default=str(DEFAULT_RESULTS_DIR / "blind_review"))
    p_pb.add_argument("--seed", type=int, default=20261225)
    p_pb.add_argument("--tasks", default=str(DEFAULT_TASKS))

    p_rb = sub.add_parser("record-blind-review")
    p_rb.add_argument("--results-file", default=str(DEFAULT_RUNS_FILE))
    p_rb.add_argument("--key", required=True)
    p_rb.add_argument("--reviews", required=True)

    p_sm = sub.add_parser("summarize")
    p_sm.add_argument("--results-file", default=str(DEFAULT_RUNS_FILE))
    p_sm.add_argument("--round-id", default=None)
    p_sm.add_argument("--output", default=None)
    p_sm.add_argument("--tasks", default=str(DEFAULT_TASKS))

    p_ch = sub.add_parser("render-charts")
    p_ch.add_argument("--results-file", default=str(DEFAULT_RUNS_FILE))
    p_ch.add_argument("--output-dir", default=str(DEFAULT_CHARTS_DIR))
    p_ch.add_argument("--round-id", default=None)
    p_ch.add_argument("--tasks", default=str(DEFAULT_TASKS))

    args = parser.parse_args(argv)
    try:
        if args.cmd == "validate":
            out = validate_suite(Path(args.tasks))
            print(json.dumps(out, indent=2))
            return 0 if out["valid"] else 1
        if args.cmd == "self-test":
            out = self_test_fixtures(Path(args.tasks))
            print(json.dumps(out, indent=2))
            return 0 if out["all_ok"] else 1
        if args.cmd == "plan":
            out = generate_run_plan(Path(args.tasks), seed=args.seed, trials=args.trials, output_path=Path(args.output))
            print(json.dumps({"output": args.output, "total_planned_runs": out["total_planned_runs"], "seed": out["seed"]}, indent=2))
        elif args.cmd == "prepare-run":
            out = prepare_run(args.config, args.task, args.trial, Path(args.dest), Path(args.tasks), force=args.force)
            print(json.dumps(out, indent=2))
        elif args.cmd == "evaluate-run":
            out = evaluate_run(
                args.config, args.task, args.trial, Path(args.workspace), Path(args.manifest),
                round_id=args.round_id, model_id=args.model_id,
                telemetry_path=Path(args.telemetry) if args.telemetry else None,
                results_file=Path(args.results_file), tasks_path=Path(args.tasks),
            )
            print(json.dumps(out, indent=2))
        elif args.cmd == "prepare-blind-review":
            out = prepare_blind_review(Path(args.results_file), Path(args.output_dir), seed=args.seed, tasks_path=Path(args.tasks))
            print(json.dumps(out, indent=2))
        elif args.cmd == "record-blind-review":
            out = record_blind_review(Path(args.results_file), Path(args.key), Path(args.reviews))
            print(json.dumps(out, indent=2))
        elif args.cmd == "summarize":
            out = summarize_results(Path(args.results_file), round_id=args.round_id, tasks_path=Path(args.tasks))
            if args.output:
                _atomic_write_json(Path(args.output), out)
            print(json.dumps(out, indent=2))
        else:
            out = render_charts(Path(args.results_file), Path(args.output_dir), round_id=args.round_id, tasks_path=Path(args.tasks))
            print(json.dumps(out, indent=2))
    except (ValueError, OSError, FileExistsError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
