from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "plugin" / "astraflow" / "skills" / "astraflow" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from budget import check_session, init_session, record_event, validate_session_id  # noqa: E402


class TestBudget(unittest.TestCase):
    def test_init_keeps_observed_tokens_null(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state = init_session(Path(tmp), "task-01", profile="eco")
            self.assertIsNone(state["observed_tokens"])
            self.assertEqual(state["tool_calls"], 0)

    def test_same_failure_twice_triggers_diagnose(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            init_session(d, "task-02", profile="balanced")
            r1 = record_event(d, "task-02", "tool", "run_command", status="fail", detail="exit 1")
            self.assertEqual(r1["status"], "proceed")
            r2 = record_event(d, "task-02", "tool", "run_command", status="fail", detail="exit 1")
            self.assertEqual(r2["status"], "diagnose")
            self.assertTrue(any("same_failure_repeated" in t for t in r2["triggers"]))

    def test_same_strategy_twice_triggers_replan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            init_session(d, "task-03", profile="balanced")
            record_event(d, "task-03", "tool", "edit_a", status="fail", strategy="patch-timeout", detail="err1")
            r2 = record_event(d, "task-03", "tool", "edit_b", status="fail", strategy="patch-timeout", detail="err2")
            self.assertEqual(r2["status"], "replan")

    def test_verify_cycles_gt_3_triggers_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            init_session(d, "task-04", profile="balanced")
            for i in range(3):
                r = record_event(d, "task-04", "verify", f"suite-{i}", status="ok")
                self.assertEqual(r["status"], "proceed")
            r4 = record_event(d, "task-04", "verify", "suite-3", status="ok")
            self.assertEqual(r4["status"], "blocked")

    def test_token_budget_only_enforced_when_real_tokens_supplied(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            init_session(d, "task-05", profile="balanced", max_tokens=1000)
            r1 = record_event(d, "task-05", "tool", "read", status="ok", tokens_used=400)
            self.assertEqual(r1["observed_tokens"], 400)
            self.assertEqual(r1["status"], "proceed")
            r2 = record_event(d, "task-05", "tool", "read", status="ok", tokens_used=650)
            self.assertEqual(r2["observed_tokens"], 1050)
            self.assertEqual(r2["status"], "blocked")

    def test_malformed_state_and_bad_session_id_rejected(self) -> None:
        for bad_id in ("", "../escape", "bad id", "a/b", "x" * 80):
            with self.subTest(bad_id=bad_id):
                with self.assertRaises(ValueError):
                    validate_session_id(bad_id)

        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "broken.json").write_text("{not json", encoding="utf-8")
            with self.assertRaises(ValueError):
                check_session(d, "broken")

    def test_cannot_reinit_without_force(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            init_session(d, "task-06", profile="eco")
            with self.assertRaises(FileExistsError):
                init_session(d, "task-06", profile="deep")
            state = init_session(d, "task-06", profile="deep", force=True)
            self.assertEqual(state["profile"], "deep")


if __name__ == "__main__":
    unittest.main()
