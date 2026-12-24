"""Protected starter test — do not modify."""
from __future__ import annotations

import json
import threading
import unittest
from urllib.request import urlopen

from app.server import create_server


class TestHealth(unittest.TestCase):
    def test_health_endpoint(self) -> None:
        server = create_server("127.0.0.1", 0)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            with urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(json.loads(resp.read().decode("utf-8")), {"status": "ok"})
        finally:
            server.shutdown()
            server.server_close()
            t.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
