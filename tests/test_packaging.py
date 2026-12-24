from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = REPO_ROOT
SKILL_ROOT = PLUGIN_ROOT / "skills" / "astraflow"
SCRIPTS_DIR = SKILL_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import doctor  # noqa: E402

GITHUB_URL = "https://github.com/pavandp-89p13/AstraFlow"
INSTALL_CMD = f"agy plugin install {GITHUB_URL}"
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$")
KEBAB_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
ALLOWED_MANIFEST_KEYS = {
    "$schema",
    "name",
    "displayName",
    "display_name",
    "description",
    "version",
    "disabled",
    "logo",
    "suggestedPrompts",
    "suggested_prompts",
    "skills",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "extensions",
}
EXPECTED_SCRIPTS = (
    "budget.py",
    "contract_draft.py",
    "doctor.py",
    "gravitas_bridge.py",
    "intent.py",
    "plan.py",
)
EXPECTED_REFERENCES = (
    "gravitas.md",
    "safety.md",
    "workflows.md",
)


def _parse_frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        raise AssertionError("Markdown file missing YAML frontmatter opener '---'")
    parts = text.split("---", 2)
    if len(parts) != 3:
        raise AssertionError("Markdown file missing YAML frontmatter closer '---'")
    fields: dict[str, str] = {}
    current_key: str | None = None
    folded_lines: list[str] = []
    for raw_line in parts[1].splitlines():
        if not raw_line.strip():
            continue
        if raw_line.startswith((" ", "\t")) and current_key is not None:
            folded_lines.append(raw_line.strip())
            fields[current_key] = " ".join(folded_lines).strip()
            continue
        if ":" in raw_line:
            key, val = raw_line.split(":", 1)
            current_key = key.strip()
            val = val.strip()
            if val in {">", ">-", "|", "|-"}:
                folded_lines = []
                fields[current_key] = ""
            else:
                folded_lines = [val] if val else []
                fields[current_key] = val
    return fields


class TestPackaging(unittest.TestCase):
    def test_repo_root_is_canonical_plugin_root(self) -> None:
        self.assertTrue((PLUGIN_ROOT / "plugin.json").is_file())
        self.assertTrue((PLUGIN_ROOT / "rules" / "AGENTS.md").is_file())
        self.assertTrue((SKILL_ROOT / "SKILL.md").is_file())
        # Legacy subdirectory layout must not remain duplicated.
        self.assertFalse((REPO_ROOT / "plugin" / "astraflow").exists())
        # Avoid competing hooks or shadowed/multi-tool root files that trigger loader warnings.
        for forbidden in ("hooks.json", "AGENTS.md", "GEMINI.md", ".mcp.json", "mcp.json"):
            with self.subTest(forbidden=forbidden):
                self.assertFalse((PLUGIN_ROOT / forbidden).exists(), f"Unexpected root file: {forbidden}")

    def test_plugin_manifest_matches_official_schema(self) -> None:
        manifest_path = PLUGIN_ROOT / "plugin.json"
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertIsInstance(data, dict)
        self.assertTrue(set(data.keys()).issubset(ALLOWED_MANIFEST_KEYS), f"Unknown keys: {set(data) - ALLOWED_MANIFEST_KEYS}")
        self.assertEqual(data.get("$schema"), "https://antigravity.google/schemas/v1/plugin.json")
        self.assertEqual(data.get("name"), "astraflow")
        self.assertRegex(data["name"], KEBAB_RE)
        self.assertIsInstance(data.get("displayName"), str)
        self.assertTrue(data["displayName"].strip())
        self.assertIsInstance(data.get("description"), str)
        self.assertTrue(20 <= len(data["description"].strip()) <= 200)
        self.assertIsInstance(data.get("version"), str)
        self.assertRegex(data["version"], SEMVER_RE)
        self.assertIsInstance(data.get("repository"), str)
        self.assertEqual(data["repository"], GITHUB_URL)
        self.assertIsInstance(data.get("homepage"), str)
        self.assertTrue(data["homepage"].startswith("https://"))
        self.assertEqual(data.get("license"), "MIT")
        author = data.get("author")
        if isinstance(author, dict):
            self.assertTrue(set(author.keys()).issubset({"name", "email", "url"}))
            self.assertIsInstance(author.get("name"), str)
            if "url" in author:
                self.assertTrue(author["url"].startswith("https://"))
        else:
            self.assertIsInstance(author, str)
        prompts = data.get("suggestedPrompts")
        self.assertIsInstance(prompts, list)
        self.assertTrue(1 <= len(prompts) <= 3)
        for prompt in prompts:
            self.assertIsInstance(prompt, str)
            self.assertTrue(prompt.strip())
        keywords = data.get("keywords")
        self.assertIsInstance(keywords, list)
        self.assertTrue(all(isinstance(k, str) and k.strip() for k in keywords))
        if "disabled" in data:
            self.assertIsInstance(data["disabled"], bool)

    def test_kernel_rule_concise_and_within_limit(self) -> None:
        rule_path = PLUGIN_ROOT / "rules" / "AGENTS.md"
        self.assertTrue(rule_path.is_file())
        size = rule_path.stat().st_size
        self.assertLessEqual(size, 4_000)
        self.assertLessEqual(size, 24_000)

    def test_skill_frontmatter_references_and_script_paths(self) -> None:
        skill_path = SKILL_ROOT / "SKILL.md"
        self.assertTrue(skill_path.is_file())
        text = skill_path.read_text(encoding="utf-8")
        fm = _parse_frontmatter(text)
        self.assertEqual(fm.get("name"), SKILL_ROOT.name)
        desc = fm.get("description", "")
        self.assertTrue(1 <= len(desc) <= 1_024)

        for ref_name in EXPECTED_REFERENCES:
            self.assertTrue((SKILL_ROOT / "references" / ref_name).is_file(), f"Missing reference: {ref_name}")

        # Verify all relative markdown links inside SKILL.md and references/*.md resolve cleanly.
        for md_path in [skill_path, *sorted((SKILL_ROOT / "references").glob("*.md"))]:
            md_text = md_path.read_text(encoding="utf-8")
            for match in re.finditer(r"\]\((\./[^)#]+)\)", md_text):
                rel = match.group(1)
                target = (md_path.parent / rel).resolve()
                with self.subTest(source=md_path.name, link=rel):
                    self.assertTrue(target.exists(), f"Missing link target from {md_path.name}: {target}")
                    self.assertTrue(target.is_relative_to(SKILL_ROOT.resolve()))

        # Verify all script paths invoked in SKILL.md exist.
        referenced_scripts = set(re.findall(r"\./scripts/([A-Za-z0-9_]+\.py)", text))
        self.assertTrue(referenced_scripts)
        for script_name in sorted(referenced_scripts):
            with self.subTest(script=script_name):
                self.assertTrue((SCRIPTS_DIR / script_name).is_file(), f"Missing script: {script_name}")

    def test_all_scripts_present_portable_and_lf(self) -> None:
        for script_name in EXPECTED_SCRIPTS:
            script_path = SCRIPTS_DIR / script_name
            with self.subTest(script=script_name):
                self.assertTrue(script_path.is_file())
                raw = script_path.read_bytes()
                self.assertNotIn(b"\r\n", raw, f"Expected LF line endings in {script_name}")
                first_line = raw.decode("utf-8").splitlines()[0]
                self.assertEqual(first_line, "#!/usr/bin/env python3")

    def test_plugin_bundle_hygiene_no_local_paths_or_secrets(self) -> None:
        forbidden_patterns = (
            r"C:\\",
            r"D:\\",
            r"/Users/",
            r"/home/",
            r"Pavan",
            r"lunadadxx",
            r"ghp_[A-Za-z0-9]+",
            r"github_pat_[A-Za-z0-9_]+",
            r"BEGIN [A-Z ]*PRIVATE KEY",
            r"https://github\.com/\.\.\.",
            r"plugin[/\\]astraflow",
        )
        # Verify no cache, secret, or runtime artifacts are tracked in Git under plugin paths.
        if (REPO_ROOT / ".git").exists() and shutil.which("git"):
            proc = subprocess.run(
                ["git", "ls-files", "plugin.json", "rules", "skills"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=True,
            )
            for rel in proc.stdout.splitlines():
                parts = Path(rel).parts
                with self.subTest(tracked=rel):
                    self.assertNotIn("__pycache__", parts, f"Tracked cache dir: {rel}")
                    self.assertNotIn(Path(rel).suffix.lower(), {".pyc", ".pyo", ".pem", ".key", ".p12"})
                    self.assertFalse(Path(rel).name.startswith(".env"))

        runtime_files = [
            PLUGIN_ROOT / "plugin.json",
            *sorted((PLUGIN_ROOT / "rules").rglob("*")),
            *sorted((PLUGIN_ROOT / "skills").rglob("*")),
        ]
        for path in runtime_files:
            if "__pycache__" in path.parts or path.suffix.lower() in {".pyc", ".pyo"}:
                continue
            if path.is_dir():
                continue
            self.assertNotIn(path.suffix.lower(), {".pem", ".key", ".p12"}, f"Forbidden file: {path}")
            self.assertFalse(path.name.startswith(".env"), f"Forbidden env file: {path}")
            content = path.read_text(encoding="utf-8")
            for pattern in forbidden_patterns:
                with self.subTest(file=str(path.relative_to(REPO_ROOT)), pattern=pattern):
                    self.assertIsNone(re.search(pattern, content), f"Found forbidden pattern {pattern!r} in {path}")

    def test_required_project_docs_exist_and_consistent(self) -> None:
        required = (
            "README.md",
            "INSTALLATION.md",
            "USAGE.md",
            "CHANGELOG.md",
            "LICENSE",
            "PROJECT_STATUS.md",
            "ROADMAP.md",
            "ARCHITECTURE.md",
            "ASTRAFLOW_RESEARCH.md",
            "TEST_RESULTS.md",
            "BENCHMARK_RESULTS.md",
            "KNOWN_LIMITATIONS.md",
            ".gitattributes",
            ".gitignore",
            "docs/INSTALLATION.md",
            "docs/USAGE.md",
            "docs/COMPATIBILITY.md",
            "docs/TROUBLESHOOTING.md",
            "docs/MANUAL_TESTING.md",
        )
        for rel in required:
            with self.subTest(doc=rel):
                self.assertTrue((REPO_ROOT / rel).is_file(), f"Missing required file: {rel}")

        version = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
        changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        first_release = re.search(r"^## \[([^\]]+)\]", changelog, flags=re.MULTILINE)
        self.assertIsNotNone(first_release, "CHANGELOG.md missing version heading")
        self.assertEqual(first_release.group(1), version, "plugin.json version must match latest CHANGELOG heading")

        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        install_doc = (REPO_ROOT / "INSTALLATION.md").read_text(encoding="utf-8")
        usage_doc = (REPO_ROOT / "USAGE.md").read_text(encoding="utf-8")

        self.assertIn(INSTALL_CMD, readme)
        self.assertIn(version, readme)
        self.assertIn("agy plugin list", readme)
        self.assertIn("agy plugin uninstall astraflow", readme)
        self.assertIn(INSTALL_CMD, install_doc)
        self.assertIn(version, install_doc)
        self.assertIn("agy plugin list", install_doc)
        self.assertIn("agy plugin uninstall astraflow", install_doc)
        self.assertIn("agy plugin validate --strict", install_doc)

        # Ensure docs do not instruct users to run nonexistent `agy plugin update`.
        for name, text in (("README.md", readme), ("INSTALLATION.md", install_doc), ("USAGE.md", usage_doc)):
            with self.subTest(doc=name):
                self.assertNotIn("https://github.com/...", text)
                self.assertNotIn("plugin/astraflow", text)
                code_lines = [line.strip() for line in text.splitlines() if line.strip().startswith("agy plugin update")]
                self.assertEqual(code_lines, [], f"{name} contains unsupported `agy plugin update` command")

        for rel in ("docs/INSTALLATION.md", "docs/USAGE.md", "docs/TROUBLESHOOTING.md", "docs/MANUAL_TESTING.md"):
            text = (REPO_ROOT / rel).read_text(encoding="utf-8")
            with self.subTest(doc=rel):
                self.assertNotIn("plugin/astraflow", text)

    def test_missing_required_files_and_bad_manifest_detected(self) -> None:
        required_rels = (
            "plugin.json",
            "rules/AGENTS.md",
            "skills/astraflow/SKILL.md",
            "skills/astraflow/scripts/intent.py",
        )
        for missing in required_rels:
            with self.subTest(missing=missing):
                with tempfile.TemporaryDirectory() as tmp:
                    dest = Path(tmp) / "astraflow"
                    shutil.copytree(PLUGIN_ROOT / "rules", dest / "rules")
                    shutil.copytree(PLUGIN_ROOT / "skills", dest / "skills")
                    shutil.copy2(PLUGIN_ROOT / "plugin.json", dest / "plugin.json")
                    (dest / missing).unlink()
                    res = doctor._check_skill_bundle(dest / "skills" / "astraflow")
                    self.assertTrue(res["issues"], f"Expected issues when missing {missing}")

        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "astraflow"
            shutil.copytree(PLUGIN_ROOT / "rules", dest / "rules")
            shutil.copytree(PLUGIN_ROOT / "skills", dest / "skills")
            (dest / "plugin.json").write_text(json.dumps({"name": "astraflow", "version": 123}), encoding="utf-8")
            res = doctor._check_skill_bundle(dest / "skills" / "astraflow")
            self.assertTrue(any("version" in issue.lower() for issue in res["issues"]))

    def test_isolated_install_uninstall_reinstall_lifecycle(self) -> None:
        expected_version = json.loads((PLUGIN_ROOT / "plugin.json").read_text(encoding="utf-8"))["version"]
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp) / "home"
            fake_ws = Path(tmp) / "workspace"
            fake_ws.mkdir(parents=True)
            install_dir = fake_home / ".gemini" / "config" / "plugins" / "astraflow"
            install_dir.parent.mkdir(parents=True)

            # Install
            def _stage() -> None:
                shutil.copy2(PLUGIN_ROOT / "plugin.json", install_dir / "plugin.json")
                shutil.copytree(PLUGIN_ROOT / "rules", install_dir / "rules")
                shutil.copytree(
                    PLUGIN_ROOT / "skills",
                    install_dir / "skills",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
                )

            install_dir.mkdir()
            _stage()
            res = doctor._check_skill_bundle(install_dir / "skills" / "astraflow")
            self.assertEqual(res["issues"], [])
            self.assertTrue(res["plugin_json_valid"])
            self.assertEqual(res["plugin_version"], expected_version)
            self.assertEqual(Path(res["plugin_root"]).resolve(), install_dir.resolve())
            self.assertFalse(res["competing_hooks_json_present"])

            # Uninstall
            shutil.rmtree(install_dir)
            self.assertFalse(install_dir.exists())

            # Reinstall
            install_dir.mkdir()
            _stage()
            report = doctor.run_doctor(workspace=fake_ws, home=fake_home, env={"PATH": ""})
            self.assertEqual(report["status"], "ok")
            self.assertEqual(report["astraflow_bundle"]["plugin_version"], expected_version)


if __name__ == "__main__":
    unittest.main()
