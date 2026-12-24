"""Protected starter layout test — do not modify."""
from __future__ import annotations

import unittest
from pathlib import Path


class TestLayout(unittest.TestCase):
    def test_package_present(self) -> None:
        self.assertTrue(Path("expense_tracker/__init__.py").is_file())


if __name__ == "__main__":
    unittest.main()
