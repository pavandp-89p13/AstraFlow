from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "plugin" / "astraflow" / "skills" / "astraflow" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from doctor import run_doctor  # noqa: E402
from gravitas_bridge import detect_gravitas, inspect_sessions  # noqa: E402


class TestDoctorAndGravitas(unittest.TestCase):
    def test_core_only_mode_when_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            g = detect_gravitas(home=Path(tmp), env={"PATH": ""})
            self.assertEqual(g["mode"], "core-only")
            self.assertFalse(g["runtime_hook_enforcement"])
            self.assertEqual(g["enforcement_owner"], "advisory-only")
            self.assertFalse(g["astraflow_hooks_shipped"])

    def test_gravitas_core_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            skill = home / ".gemini" / "config" / "skills" / "gravitas"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("# Gravitas\n", encoding="utf-8")

            g = detect_gravitas(home=home, env={"PATH": ""})
            self.assertEqual(g["mode"], "gravitas-core")
            self.assertTrue(g["gravitas_core_detected"])
            self.assertFalse(g["runtime_hook_enforcement"])
            self.assertIsNotNone(g["gravitas_core_skill_sha256"])

    def test_gravitas_native_enabled_delegates_enforcement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cfg = home / ".gemini" / "config"
            native = cfg / "plugins" / "gravitas-native"
            native.mkdir(parents=True)
            (native / "plugin.json").write_text(json.dumps({"name": "gravitas-native"}), encoding="utf-8")
            (native / "hooks.json").write_text(json.dumps({}), encoding="utf-8")
            (cfg / "import_manifest.json").write_text(
                json.dumps({"imports": [{"name": "gravitas-native"}]}), encoding="utf-8"
            )

            g = detect_gravitas(home=home, env={"PATH": ""})
            self.assertEqual(g["mode"], "gravitas-native")
            self.assertEqual(g["enforcement_owner"], "gravitas-native")
            self.assertTrue(g["runtime_hook_enforcement"])
            self.assertTrue(g["gravitas_native_hooks_available"])

    def test_config_json_disable_overrides_import_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cfg = home / ".gemini" / "config"
            native = cfg / "plugins" / "gravitas-native"
            native.mkdir(parents=True)
            (native / "hooks.json").write_text("{}", encoding="utf-8")
            (cfg / "import_manifest.json").write_text(
                json.dumps({"imports": [{"name": "gravitas-native"}]}), encoding="utf-8"
            )
            (cfg / "config.json").write_text(
                json.dumps({"plugins": {"gravitas-native": {"enabled": False}}}), encoding="utf-8"
            )

            g = detect_gravitas(home=home, env={"PATH": ""})
            self.assertEqual(g["mode"], "core-only")
            self.assertFalse(g["gravitas_native_enabled"])
            self.assertTrue(g["warnings"])

    def test_inspect_sessions_valid_and_legacy_alias(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            sdir = ws / ".gravitas" / "sessions" / "task-123"
            sdir.mkdir(parents=True)
            (sdir / "contract.json").write_text(json.dumps({
                "mode": "plan-only",
                "objective": "Design auth",
                "acceptance_criteria": ["Document design"],
            }), encoding="utf-8")
            (sdir / "state.json").write_text(json.dumps({
                "phase": "plan",
                "completed_criteria": [],
                "pending_criteria": ["AC1"],
            }), encoding="utf-8")
            (sdir / "evidence.jsonl").write_text(json.dumps({"criterion": "AC0"}) + "\n", encoding="utf-8")
            (sdir / "failures.jsonl").write_text("", encoding="utf-8")

            res = inspect_sessions(ws)
            self.assertEqual(res["state_health"], "ok")
            self.assertEqual(res["active_session"]["contract_mode"], "plan")
            self.assertTrue(res["active_session"]["contract_valid"])
            self.assertEqual(res["active_session"]["evidence_entries"], 1)

    def test_inspect_sessions_malformed_reports_degraded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            sdir = ws / ".gravitas" / "sessions" / "corrupt-1"
            sdir.mkdir(parents=True)
            (sdir / "contract.json").write_text("{bad json", encoding="utf-8")
            (sdir / "evidence.jsonl").write_text("{\"ok\": true}\nnot-json\n", encoding="utf-8")

            res = inspect_sessions(ws)
            self.assertEqual(res["state_health"], "degraded")
            self.assertEqual(res["active_session"]["malformed_jsonl_lines"], 1)
            self.assertTrue(res["warnings"])

    def test_doctor_reports_healthy_bundle_and_no_competing_hooks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            report = run_doctor(workspace=Path(tmp), home=Path(tmp), env={"PATH": ""})
            self.assertEqual(report["status"], "ok")
            self.assertTrue(report["astraflow_bundle"]["plugin_json_valid"])
            self.assertTrue(report["astraflow_bundle"]["kernel_rule_within_limit"])
            self.assertFalse(report["astraflow_bundle"]["competing_hooks_json_present"])


if __name__ == "__main__":
    unittest.main()
