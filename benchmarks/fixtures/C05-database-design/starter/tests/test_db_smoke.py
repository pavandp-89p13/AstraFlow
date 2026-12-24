"""Protected starter test — do not modify."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from db.repository import init_db


class TestDbSmoke(unittest.TestCase):
    def test_init_db_runs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            init_db(Path(tmp) / "app.db")


if __name__ == "__main__":
    unittest.main()
