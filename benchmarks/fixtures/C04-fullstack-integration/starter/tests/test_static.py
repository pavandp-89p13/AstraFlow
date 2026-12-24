"""Protected starter test — do not modify."""
from __future__ import annotations

import threading
import unittest
from urllib.request import urlopen

from backend.server import create_server


class TestStaticIndex(unittest.TestCase):
    def test_index_served(self) -> None:
        server = create_server("127.0.0.1", 0)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            with urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn(b"Task Manager", resp.read())
        finally:
            server.shutdown()
            server.server_close()
            t.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
