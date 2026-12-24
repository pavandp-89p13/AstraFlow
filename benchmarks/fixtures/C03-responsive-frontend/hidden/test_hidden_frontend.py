"""Hidden structural, accessibility, responsive, and XSS checks for C03-responsive-frontend."""
from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


class TestHiddenFrontend(unittest.TestCase):
    def _read(self, rel: str) -> str:
        p = Path.cwd() / rel
        self.assertTrue(p.is_file(), f"Missing {rel}")
        return p.read_text(encoding="utf-8")

    def test_semantic_html_and_viewport(self) -> None:
        html = self._read("web/index.html")
        low = html.lower()
        self.assertIn('name="viewport"', low)
        for tag in ("<header", "<main", "<footer"):
            self.assertIn(tag, low, f"Missing landmark {tag}>")
        self.assertIn("aria-live", low)
        self.assertIn("aria-pressed", low)
        self.assertNotRegex(low, r"https?://(?!localhost|127\.0\.0\.1)")

    def test_responsive_css_accessibility_and_motion(self) -> None:
        css = self._read("web/styles.css")
        low = css.lower()
        self.assertIn("@media", low)
        self.assertIn("prefers-reduced-motion", low)
        self.assertIn(":focus-visible", low)
        self.assertTrue("grid" in low or "flex" in low)

    def test_js_syntax_and_no_xss_sinks(self) -> None:
        js = self._read("web/app.js")
        self.assertTrue(len(js.strip()) > 100, "web/app.js appears incomplete")
        self.assertIn("services.json", js)
        for sink in ("innerHTML", "outerHTML", "document.write", "insertAdjacentHTML", "eval("):
            self.assertNotIn(sink, js, f"Unsafe DOM sink found: {sink}")
        self.assertIn("textContent", js)
        self.assertIn("aria-pressed", js)
        if shutil.which("node"):
            proc = subprocess.run(["node", "--check", str(Path.cwd() / "web/app.js")], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
