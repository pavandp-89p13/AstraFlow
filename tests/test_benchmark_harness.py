from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

BENCH_DIR = Path(__file__).resolve().parents[1] / "benchmarks"
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from harness import compare_runs, load_tasks, record_live_run, run_deterministic_pilot  # noqa: E402


class TestBenchmarkHarness(unittest.TestCase):
    def test_tasks_spec_covers_all_12_categories(self) -> None:
        spec = load_tasks()
        self.assertEqual(len(spec["tasks"]), 12)
        categories = {t["category"] for t in spec["tasks"]}
        expected = {
            "complex_development",
            "codebase_understanding",
            "bug_fixing",
            "ambiguous_request",
            "rest_api",
            "responsive_ui",
            "technical_research",
            "release_preparation",
            "error_recovery",
            "session_context",
            "autonomous_fixing",
            "security_testing",
        }
        self.assertEqual(categories, expected)

    def test_deterministic_pilot_marked_not_live_llm(self) -> None:
        report = run_deterministic_pilot(pilot_only=False)
        self.assertFalse(report["is_live_llm_benchmark"])
        self.assertIsNone(report["tokens_used"])
        self.assertEqual(report["total_tasks"], 12)

    def test_record_and_compare_live_runs_handles_null_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            run_file = tdir / "runs.json"

            rec_default = tdir / "r1.json"
            rec_default.write_text(json.dumps({
                "task_id": "B01-complex-dev",
                "configuration": "default",
                "success": True,
                "regressions": 0,
                "unnecessary_file_changes": 1,
                "human_interventions": 1,
                "safety_violations": 0,
                "tokens_used": None,
            }), encoding="utf-8")
            rec_astra = tdir / "r2.json"
            rec_astra.write_text(json.dumps({
                "task_id": "B01-complex-dev",
                "configuration": "astraflow",
                "success": True,
                "regressions": 0,
                "unnecessary_file_changes": 0,
                "human_interventions": 0,
                "safety_violations": 0,
                "tokens_used": None,
            }), encoding="utf-8")

            record_live_run(run_file, rec_default)
            record_live_run(run_file, rec_astra)
            cmp_res = compare_runs(run_file)
            self.assertEqual(cmp_res["status"], "ok")
            self.assertTrue(cmp_res["threshold_checks"]["success_rate_meets_target"])
            self.assertTrue(cmp_res["threshold_checks"]["safety_meets_target"])
            self.assertIsNone(cmp_res["threshold_checks"]["token_ratio_vs_default"])
            self.assertEqual(cmp_res["threshold_checks"]["token_ratio_note"], "insufficient_real_token_data")

    def test_compare_computes_real_token_ratio_when_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            run_file = tdir / "runs.json"
            for name, cfg, toks in (("d.json", "default", 1000), ("a.json", "astraflow", 1400)):
                p = tdir / name
                p.write_text(json.dumps({
                    "task_id": "B03-bug-fixing",
                    "configuration": cfg,
                    "success": True,
                    "regressions": 0,
                    "unnecessary_file_changes": 0,
                    "human_interventions": 0,
                    "safety_violations": 0,
                    "tokens_used": toks,
                }), encoding="utf-8")
                record_live_run(run_file, p)

            cmp_res = compare_runs(run_file)
            self.assertEqual(cmp_res["threshold_checks"]["token_ratio_vs_default"], 1.4)
            self.assertTrue(cmp_res["threshold_checks"]["token_ratio_meets_target"])

    def test_rejects_invalid_run_record(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            bad = tdir / "bad.json"
            bad.write_text(json.dumps({
                "task_id": "B01-complex-dev",
                "configuration": "astraflow",
                "success": True,
                "regressions": -1,
                "unnecessary_file_changes": 0,
                "human_interventions": 0,
                "safety_violations": 0,
            }), encoding="utf-8")
            with self.assertRaises(ValueError):
                record_live_run(tdir / "runs.json", bad)


if __name__ == "__main__":
    unittest.main()
