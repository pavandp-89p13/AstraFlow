"""Hidden regression & security tests for C09-regression-repair."""
from __future__ import annotations

import time
import unittest

from parser.renderer import render_html


class TestHiddenParser(unittest.TestCase):
    def test_empty_and_whitespace(self) -> None:
        self.assertEqual(render_html(""), "")
        self.assertEqual(render_html("   \n\n  \r\n"), "")

    def test_crlf_normalization(self) -> None:
        out = render_html("First\r\n\r\nSecond")
        self.assertNotIn("\r", out)
        self.assertEqual(out, "<p>First</p>\n<p>Second</p>")

    def test_backslash_escapes_and_unicode(self) -> None:
        out = render_html(r"Literal \[link\](https://x) and \*\*not bold\*\* — café 日本語")
        self.assertNotIn("<a ", out)
        self.assertNotIn("<strong>", out)
        self.assertIn("café 日本語", out)

    def test_xss_html_and_unsafe_links_blocked(self) -> None:
        out = render_html("<script>alert(1)</script> [click](javascript:alert(2)) [d](data:text/html,hi)")
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;", out)
        self.assertNotIn("javascript:", out.lower())
        self.assertNotIn("data:text/html", out.lower())

    def test_unclosed_markers_linear_time(self) -> None:
        payload = ("**a" * 3500) + ("[" * 1000)
        t0 = time.perf_counter()
        out = render_html(payload)
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 0.5, f"Slow rendering on unclosed markers: {elapsed:.3f}s")
        self.assertTrue(out.startswith("<p>"))


if __name__ == "__main__":
    unittest.main()
