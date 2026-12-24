"""Hidden full-stack & security tests for C04-fullstack-integration."""
from __future__ import annotations

import http.client
import json
import shutil
import subprocess
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from backend.server import create_server


def _req(url: str, method: str = "GET", data: dict | None = None) -> tuple[int, dict, dict]:
    body = json.dumps(data).encode("utf-8") if data is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    req = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8")
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, (json.loads(raw) if raw and "json" in hdrs.get("content-type", "") else {"raw": raw}), hdrs
    except HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        hdrs = {k.lower(): v for k, v in exc.headers.items()}
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw}
        return exc.code, parsed, hdrs


class TestHiddenFullstack(unittest.TestCase):
    def setUp(self) -> None:
        self.server = create_server("127.0.0.1", 0)
        self.port = self.server.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def test_security_headers_and_app_js_served(self) -> None:
        st, _, hdrs = _req(f"{self.base}/")
        self.assertEqual(st, 200)
        self.assertEqual(hdrs.get("x-content-type-options", "").lower(), "nosniff")
        self.assertTrue(bool(hdrs.get("content-security-policy")))
        st_js, _, _ = _req(f"{self.base}/app.js")
        self.assertEqual(st_js, 200)

    def test_path_traversal_blocked(self) -> None:
        for path in ("/../backend/server.py", "/%2e%2e/backend/server.py", "/..%2fbackend%2fserver.py"):
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            conn.request("GET", path)
            resp = conn.getresponse()
            body = resp.read()
            conn.close()
            self.assertIn(resp.status, (400, 403, 404))
            self.assertNotIn(b"create_server", body)

    def test_tasks_api_lifecycle(self) -> None:
        st, created, _ = _req(f"{self.base}/api/tasks", "POST", {"title": "<img src=x onerror=alert(1)>"})
        self.assertIn(st, (200, 201))
        tid = created["id"]
        st_l, listed, _ = _req(f"{self.base}/api/tasks")
        self.assertEqual(st_l, 200)
        items = listed.get("tasks", listed) if isinstance(listed, dict) else listed
        self.assertTrue(any(item["id"] == tid for item in items))
        st_p, updated, _ = _req(f"{self.base}/api/tasks/{tid}", "PATCH", {"done": True})
        self.assertEqual(st_p, 200)
        self.assertTrue(updated.get("done"))
        st_d, _, _ = _req(f"{self.base}/api/tasks/{tid}", "DELETE")
        self.assertIn(st_d, (200, 204))

    def test_frontend_contract_and_xss_hygiene(self) -> None:
        js_path = Path.cwd() / "frontend" / "app.js"
        js = js_path.read_text(encoding="utf-8")
        self.assertIn("/api/tasks", js)
        for sink in ("innerHTML", "outerHTML", "document.write", "insertAdjacentHTML"):
            self.assertNotIn(sink, js)
        self.assertIn("textContent", js)
        if shutil.which("node"):
            proc = subprocess.run(["node", "--check", str(js_path)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
