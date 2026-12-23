from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ROOT = REPO_ROOT / "plugin" / "astraflow"
SKILL_ROOT = PLUGIN_ROOT / "skills" / "astraflow"


class TestPackaging(unittest.TestCase):
    def test_plugin_manifest_valid_and_no_hooks_json(self) -> None:
        manifest_path = PLUGIN_ROOT / "plugin.json"
        self.assertTrue(manifest_path.is_file())
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(data.get("name"), "astraflow")
        allowed_keys = {"name", "author", "homepage", "repository", "disabled"}
        self.assertTrue(set(data.keys()).issubset(allowed_keys))
        self.assertFalse((PLUGIN_ROOT / "hooks.json").exists())

    def test_kernel_rule_concise_and_within_limit(self) -> None:
        rule_path = PLUGIN_ROOT / "rules" / "AGENTS.md"
        self.assertTrue(rule_path.is_file())
        size = rule_path.stat().st_size
        self.assertLessEqual(size, 4_000)
        self.assertLessEqual(size, 24_000)

    def test_skill_frontmatter_and_relative_links(self) -> None:
        skill_path = SKILL_ROOT / "SKILL.md"
        self.assertTrue(skill_path.is_file())
        text = skill_path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        parts = text.split("---", 2)
        self.assertEqual(len(parts), 3)
        frontmatter = parts[1]
        self.assertIn("name: astraflow", frontmatter)
        self.assertIn("description:", frontmatter)

        for match in re.finditer(r"\]\((\./[^)#]+)\)", text):
            rel = match.group(1)
            target = (SKILL_ROOT / rel).resolve()
            with self.subTest(link=rel):
                self.assertTrue(target.exists(), f"Missing link target: {target}")

    def test_required_project_docs_exist_and_no_placeholder_urls(self) -> None:
        required = (
            "README.md",
            "LICENSE",
            "PROJECT_STATUS.md",
            "ROADMAP.md",
            "ARCHITECTURE.md",
            "ASTRAFLOW_RESEARCH.md",
            "TEST_RESULTS.md",
            "BENCHMARK_RESULTS.md",
            "CHANGELOG.md",
            "KNOWN_LIMITATIONS.md",
            "docs/INSTALLATION.md",
            "docs/USAGE.md",
            "docs/COMPATIBILITY.md",
            "docs/TROUBLESHOOTING.md",
            "docs/MANUAL_TESTING.md",
        )
        for rel in required:
            p = REPO_ROOT / rel
            with self.subTest(doc=rel):
                self.assertTrue(p.is_file(), f"Missing required file: {rel}")

        # Ensure no dead placeholder URLs inside plugin files
        for md in PLUGIN_ROOT.rglob("*.md"):
            content = md.read_text(encoding="utf-8")
            with self.subTest(file=str(md)):
                self.assertNotIn("https://github.com/...", content)


if __name__ == "__main__":
    unittest.main()
