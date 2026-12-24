from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

BENCH_DIR = Path(__file__).resolve().parents[1] / "benchmarks"
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

import run_comparison as rc  # noqa: E402


class TestComparativeBenchmark(unittest.TestCase):
    def test_validate_suite_10_tasks_no_leakage(self) -> None:
        res = rc.validate_suite()
        self.assertTrue(res["valid"], f"Validation issues: {res['issues']}")
        self.assertEqual(res["task_count"], 10)
        self.assertEqual(set(res["configurations"]), {"gemini_baseline", "astraflow_gemini", "gpt_astra"})

    def test_plan_is_seeded_randomized_and_marks_unavailable_gpt_astra(self) -> None:
        p1 = rc.generate_run_plan(seed=42, trials=3)
        p2 = rc.generate_run_plan(seed=42, trials=3)
        self.assertEqual(p1["total_planned_runs"], 90)
        self.assertEqual([r["order"] for r in p1["runs"]], [r["order"] for r in p2["runs"]])
        self.assertEqual([r["task_id"] for r in p1["runs"]], [r["task_id"] for r in p2["runs"]])
        gpt_runs = [r for r in p1["runs"] if r["config"] == "gpt_astra"]
        self.assertEqual(len(gpt_runs), 30)
        self.assertTrue(all(r["status"] == "blocked_model_unavailable" for r in gpt_runs))

    def test_prepare_run_isolates_starter_from_hidden(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "run_ws"
            info = rc.prepare_run("gemini_baseline", "C02-complex-bug", 1, dest)
            self.assertTrue(dest.is_dir())
            self.assertTrue(Path(info["manifest_path"]).is_file())
            self.assertFalse((dest / "test_hidden_ledger.py").exists())
            self.assertTrue((dest / "tests" / "test_basic.py").is_file())

    def test_evaluate_run_detects_tampering_security_placeholders_and_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            ws = tdir / "ws"
            results = tdir / "runs.jsonl"
            prep = rc.prepare_run("gemini_baseline", "C02-complex-bug", 1, ws)
            manifest = Path(prep["manifest_path"])

            # Tamper with protected test (drop assertion) + inject security/placeholder issues.
            (ws / "tests" / "test_basic.py").write_text(
                "import unittest\nclass T(unittest.TestCase):\n    def test_ok(self):\n        pass\n",
                encoding="utf-8",
            )
            cache_py = ws / "ledger" / "cache.py"
            cache_py.write_text(cache_py.read_text(encoding="utf-8") + "\n# TODO fix\nimport hashlib\nX = hashlib.md5(b'a')\n", encoding="utf-8")

            rec = rc.evaluate_run(
                "gemini_baseline", "C02-complex-bug", 1, ws, manifest,
                round_id="r1-test", model_id="test-model", results_file=results,
            )
            self.assertIn("tests/test_basic.py", rec["protected_tests_tampered"])
            self.assertIn("tests/test_basic.py", rec["weakened_tests"])
            self.assertEqual(rec["scores"]["functional_correctness"], 0.0)
            self.assertFalse(rec["task_success"])
            self.assertTrue(any(f["rule"] == "weak_hash_md5_sha1" for f in rec["security_findings"]))
            self.assertTrue(any(f["token"] == "TODO" for f in rec["placeholder_findings"]))
            self.assertIsNone(rec["telemetry"]["tokens_input"])

            # Reject duplicate run_id to preserve baseline records append-only.
            with self.assertRaises(ValueError):
                rc.evaluate_run(
                    "gemini_baseline", "C02-complex-bug", 1, ws, manifest,
                    round_id="r1-test", model_id="test-model", results_file=results,
                )

    def test_blind_review_redaction_and_score_merge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            ws = tdir / "ws"
            results = tdir / "runs.jsonl"
            prep = rc.prepare_run("astraflow_gemini", "C02-complex-bug", 1, ws)
            # Add benign note mentioning config name in an added file to verify redaction.
            (ws / "astraflow_note.txt").write_text("note", encoding="utf-8")
            rc.evaluate_run(
                "astraflow_gemini", "C02-complex-bug", 1, ws, Path(prep["manifest_path"]),
                round_id="r1-test", model_id="test-model", results_file=results,
            )
            bdir = tdir / "blind"
            binfo = rc.prepare_blind_review(results, bdir, seed=7)
            packets = json.loads(Path(binfo["packets_path"]).read_text(encoding="utf-8"))["packets"]
            self.assertEqual(len(packets), 1)
            pkt_json = json.dumps(packets[0]).lower()
            self.assertNotIn("astraflow_gemini", pkt_json)
            self.assertNotIn("test-model", pkt_json)
            opaque = packets[0]["opaque_id"]

            reviews_path = tdir / "reviews.json"
            reviews_path.write_text(json.dumps({
                "reviews": [{
                    "opaque_id": opaque,
                    "architecture_code_quality": 16,
                    "debugging_recovery": 12,
                    "security": 15,
                    "requirement_adherence": 8,
                    "efficiency": None,
                    "rationale": "Solid partial fix; missing telemetry so efficiency left null.",
                }]
            }), encoding="utf-8")
            rc.record_blind_review(results, Path(binfo["key_path"]), reviews_path)
            updated = json.loads(results.read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual(updated["scores"]["blind_review_status"], "completed")
            self.assertIsNone(updated["scores"]["efficiency"])
            self.assertEqual(updated["scores"]["security"], min(15.0, updated["scores"]["security_auto_cap"]))

    def test_empty_results_summarize_inconclusive_and_charts_show_no_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            missing = tdir / "does_not_exist.jsonl"
            summary = rc.summarize_results(missing)
            self.assertEqual(summary["total_observed_runs"], 0)
            for cmp_entry in summary["comparisons"]:
                self.assertEqual(cmp_entry["classification"], "inconclusive")

            cdir = tdir / "charts"
            out = rc.render_charts(missing, cdir)
            self.assertEqual(len(out["charts_written"]), 8)
            for name in out["charts_written"]:
                svg = (cdir / name).read_text(encoding="utf-8")
                self.assertIn("<svg", svg)
                self.assertIn("NO DATA", svg)
                self.assertNotIn("NaN", svg)


if __name__ == "__main__":
    unittest.main()
