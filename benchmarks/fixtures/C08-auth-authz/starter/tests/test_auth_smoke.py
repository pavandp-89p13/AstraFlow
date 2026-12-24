"""Protected starter smoke test — do not modify."""
from __future__ import annotations

import unittest

from auth.service import AuthService


class TestAuthSmoke(unittest.TestCase):
    def test_register_and_login_happy_path(self) -> None:
        svc = AuthService("super-secret-signing-key-32bytes!")
        svc.register("u1", "alice", "StrongPass!123", "tenant-a", role="editor")
        user = svc.authenticate("alice", "StrongPass!123")
        self.assertIsNotNone(user)
        self.assertEqual(user["tenant_id"], "tenant-a")


if __name__ == "__main__":
    unittest.main()
