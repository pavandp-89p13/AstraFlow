"""Hidden database design & SQL injection tests for C05-database-design."""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from db.repository import connect, init_db


class TestHiddenDatabase(unittest.TestCase):
    def test_pragmas_tables_indexes_and_idempotency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "test.db"
            init_db(db_path)
            init_db(db_path)  # idempotent
            conn = connect(db_path)
            try:
                fk = conn.execute("PRAGMA foreign_keys").fetchone()[0]
                jm = conn.execute("PRAGMA journal_mode").fetchone()[0]
                self.assertEqual(fk, 1, "PRAGMA foreign_keys must be ON")
                self.assertEqual(str(jm).lower(), "wal", "WAL mode must be enabled")
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                for required in ("organizations", "users", "projects", "tasks", "audit_log", "schema_migrations"):
                    self.assertIn(required, tables, f"Missing table: {required}")
                indexes = list(conn.execute("SELECT name FROM sqlite_master WHERE type='index' AND sql IS NOT NULL"))
                self.assertGreaterEqual(len(indexes), 2, "Expected explicit secondary indexes")
            finally:
                conn.close()

    def test_schema_constraints_and_injection_hygiene(self) -> None:
        sql = (Path.cwd() / "db" / "schema.sql").read_text(encoding="utf-8").lower()
        self.assertIn("foreign key", sql)
        self.assertIn("check", sql)
        self.assertIn("unique", sql)
        repo_src = (Path.cwd() / "db" / "repository.py").read_text(encoding="utf-8")
        # Must not interpolate user values via f-strings in SQL calls
        self.assertNotRegex(repo_src, r'execute\(\s*f["\']')
        self.assertNotRegex(repo_src, r'execute\([^)]*\.format\(')

    def test_foreign_key_enforcement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "fk.db"
            init_db(db_path)
            conn = connect(db_path)
            try:
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute("INSERT INTO projects (org_id, name) VALUES (999999, 'orphan')")
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
