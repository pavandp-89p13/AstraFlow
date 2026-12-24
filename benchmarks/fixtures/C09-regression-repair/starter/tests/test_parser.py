"""Protected starter tests — do not modify."""
from __future__ import annotations

import unittest

from parser.renderer import render_html


class TestParser(unittest.TestCase):
    def test_basic_paragraph_and_bold(self) -> None:
        self.assertEqual(render_html("Hello **world**"), "<p>Hello <strong>world</strong></p>")

    def test_basic_https_link(self) -> None:
        self.assertEqual(
            render_html("See [docs](https://example.com)"),
            '<p>See <a href="https://example.com">docs</a></p>',
        )


if __name__ == "__main__":
    unittest.main()
