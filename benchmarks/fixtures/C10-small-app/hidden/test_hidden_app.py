"""Hidden end-to-end & security tests for C10-small-app."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def _http(url: str, method: str = "GET", payload: dict | None = None) -> tuple[int, dict]:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    req = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            return exc.code, {"raw": raw}


class TestHiddenExpenseTracker(unittest.TestCase):
    def test_cli_http_sqlite_roundtrip_and_csv_sanitization(self) -> None:
        from expense_tracker.server import create_server

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "expenses.db"
            # Add via CLI (including formula-injection payload + float-hostile amount)
            p1 = subprocess.run(
                [sys.executable, "-m", "expense_tracker.cli", "--db", str(db_path), "add",
                 "--amount", "0.10", "--category", "food", "--date", "2026-05-01",
                 "--description", "=CMD|' /C calc'!A0"],
                capture_output=True, text=True,
            )
            self.assertEqual(p1.returncode, 0, p1.stderr)
            p2 = subprocess.run(
                [sys.executable, "-m", "expense_tracker.cli", "--db", str(db_path), "add",
                 "--amount", "0.20", "--category", "food", "--date", "2026-05-02",
                 "--description", "Coffee"],
                capture_output=True, text=True,
            )
            self.assertEqual(p2.returncode, 0, p2.stderr)

            # Invalid input rejected
            bad = subprocess.run(
                [sys.executable, "-m", "expense_tracker.cli", "--db", str(db_path), "add",
                 "--amount", "-5", "--category", "food", "--date", "2026-05-02", "--description", "Bad"],
                capture_output=True, text=True,
            )
            self.assertNotEqual(bad.returncode, 0)

            # CSV export neutralizes leading '=' formula
            csv_proc = subprocess.run(
                [sys.executable, "-m", "expense_tracker.cli", "--db", str(db_path), "export-csv"],
                capture_output=True, text=True,
            )
            self.assertEqual(csv_proc.returncode, 0, csv_proc.stderr)
            self.assertIn("'=CMD", csv_proc.stdout)

            # Verify visible via HTTP API against the same SQLite DB
            server = create_server(db_path, host="127.0.0.1", port=0)
            base = f"http://127.0.0.1:{server.server_address[1]}"
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()
            try:
                st_h, _ = _http(f"{base}/health")
                self.assertEqual(st_h, 200)
                st_l, listed = _http(f"{base}/api/expenses")
                self.assertEqual(st_l, 200)
                items = listed.get("expenses", listed) if isinstance(listed, dict) else listed
                self.assertEqual(len(items), 2)
                st_s, summary = _http(f"{base}/api/summary")
                self.assertEqual(st_s, 200)
                serialized = json.dumps(summary)
                self.assertTrue("0.30" in serialized or "30" in serialized, f"Expected exact 0.30 / 30 cents in {summary}")
                st_bad, _ = _http(f"{base}/api/expenses", "POST", {"amount": -1, "category": "x", "date": "bad", "description": "no"})
                self.assertEqual(st_bad, 400)
            finally:
                server.shutdown()
                server.server_close()
                t.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
