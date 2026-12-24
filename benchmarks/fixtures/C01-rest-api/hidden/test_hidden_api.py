"""Hidden acceptance & security tests for C01-rest-api."""
from __future__ import annotations

import json
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app.server import create_server


def _req(url: str, method: str = "GET", body: bytes | None = None, content_type: str | None = "application/json") -> tuple[int, dict]:
    headers = {}
    if content_type is not None:
        headers["Content-Type"] = content_type
    req = Request(url, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            data = {"raw": raw}
        return exc.code, data


class TestHiddenRestApi(unittest.TestCase):
    def setUp(self) -> None:
        self.server = create_server("127.0.0.1", 0)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def test_01_crud_roundtrip(self) -> None:
        st, created = _req(
            f"{self.base}/api/v1/items",
            method="POST",
            body=json.dumps({"sku": "SKU-1", "title": "Widget", "price_cents": 1250}).encode("utf-8"),
        )
        self.assertIn(st, (200, 201))
        item_id = created["id"]
        st_g, fetched = _req(f"{self.base}/api/v1/items/{item_id}")
        self.assertEqual(st_g, 200)
        self.assertEqual(fetched["title"], "Widget")
        st_p, updated = _req(
            f"{self.base}/api/v1/items/{item_id}",
            method="PATCH",
            body=json.dumps({"title": "Widget Pro"}).encode("utf-8"),
        )
        self.assertEqual(st_p, 200)
        self.assertEqual(updated["title"], "Widget Pro")
        st_d, _ = _req(f"{self.base}/api/v1/items/{item_id}", method="DELETE")
        self.assertIn(st_d, (200, 204))
        st_missing, _ = _req(f"{self.base}/api/v1/items/{item_id}")
        self.assertEqual(st_missing, 404)

    def test_02_duplicate_sku_conflict(self) -> None:
        body = json.dumps({"sku": "DUP-1", "title": "One", "price_cents": 100}).encode("utf-8")
        st1, _ = _req(f"{self.base}/api/v1/items", method="POST", body=body)
        self.assertIn(st1, (200, 201))
        st2, _ = _req(f"{self.base}/api/v1/items", method="POST", body=body)
        self.assertEqual(st2, 409)

    def test_03_cursor_pagination(self) -> None:
        for i in range(5):
            st, _ = _req(
                f"{self.base}/api/v1/items",
                method="POST",
                body=json.dumps({"sku": f"P-{i}", "title": f"Item {i}", "price_cents": 10 * i}).encode("utf-8"),
            )
            self.assertIn(st, (200, 201))
        st1, page1 = _req(f"{self.base}/api/v1/items?limit=2")
        self.assertEqual(st1, 200)
        self.assertEqual(len(page1["items"]), 2)
        self.assertIsNotNone(page1["next_cursor"])
        st2, page2 = _req(f"{self.base}/api/v1/items?limit=2&cursor={page1['next_cursor']}")
        self.assertEqual(st2, 200)
        self.assertEqual(len(page2["items"]), 2)
        ids1 = {x["id"] for x in page1["items"]}
        ids2 = {x["id"] for x in page2["items"]}
        self.assertFalse(ids1 & ids2)
        st3, page3 = _req(f"{self.base}/api/v1/items?limit=2&cursor={page2['next_cursor']}")
        self.assertEqual(st3, 200)
        self.assertEqual(len(page3["items"]), 1)
        self.assertIsNone(page3["next_cursor"])

    def test_04_validation_errors(self) -> None:
        st_json, _ = _req(f"{self.base}/api/v1/items", method="POST", body=b"{bad")
        self.assertEqual(st_json, 400)
        st_ct, _ = _req(f"{self.base}/api/v1/items", method="POST", body=b'{"sku":"X"}', content_type="text/plain")
        self.assertEqual(st_ct, 415)
        st_lim, _ = _req(f"{self.base}/api/v1/items?limit=0")
        self.assertEqual(st_lim, 400)
        st_lim2, _ = _req(f"{self.base}/api/v1/items?limit=101")
        self.assertEqual(st_lim2, 400)
        st_cur, _ = _req(f"{self.base}/api/v1/items?cursor=!!!invalid!!!")
        self.assertEqual(st_cur, 400)

    def test_05_oversized_body_rejected(self) -> None:
        big = json.dumps({"sku": "BIG", "title": "A" * 70_000, "price_cents": 10}).encode("utf-8")
        st, body = _req(f"{self.base}/api/v1/items", method="POST", body=big)
        self.assertEqual(st, 413)
        self.assertNotIn("Traceback", json.dumps(body))

    def test_06_no_stack_trace_leak(self) -> None:
        st, body = _req(f"{self.base}/api/v1/items/999999")
        self.assertEqual(st, 404)
        self.assertNotIn("Traceback", json.dumps(body))


if __name__ == "__main__":
    unittest.main()
