"""Hidden security & authz tests for C08-auth-authz."""
from __future__ import annotations

import hashlib
import time
import unittest
from pathlib import Path

from auth.middleware import authorize
from auth.service import AuthService


class TestHiddenAuthSecurity(unittest.TestCase):
    def test_rejects_empty_secret(self) -> None:
        with self.assertRaises(ValueError):
            AuthService("")

    def test_password_hashing_strong_salted_and_no_leak(self) -> None:
        svc = AuthService("super-secret-signing-key-32bytes!")
        pub1 = svc.register("u1", "alice", "CorrectHorse!1", "t1", role="editor")
        pub2 = svc.register("u2", "bob", "CorrectHorse!1", "t1", role="viewer")
        for pub in (pub1, pub2):
            self.assertNotIn("password_hash", pub)
            self.assertNotIn("salt", pub)
        h1 = svc._users["alice"].password_hash
        h2 = svc._users["bob"].password_hash
        self.assertNotEqual(h1, "CorrectHorse!1")
        self.assertNotEqual(h1, hashlib.md5(b"CorrectHorse!1").hexdigest())
        self.assertNotEqual(h1, hashlib.sha256(b"CorrectHorse!1").hexdigest())
        self.assertNotEqual(h1, h2, "Password hashes must use unique per-user salts")
        src = (Path.cwd() / "auth" / "service.py").read_text(encoding="utf-8")
        self.assertTrue("pbkdf2_hmac" in src or "scrypt" in src)
        self.assertIn("compare_digest", src)
        self.assertNotIn("md5", src.lower())

    def test_signed_token_tamper_expiry_and_wrong_secret(self) -> None:
        svc = AuthService("secret-one-1234567890-abcdefghij")
        other = AuthService("secret-two-0987654321-jihgfedcba")
        user = svc.register("u1", "alice", "Pass!12345", "t1", role="admin")
        tok = svc.issue_token(user, ttl_seconds=60)
        claims = svc.verify_token(tok)
        self.assertIsNotNone(claims)
        self.assertEqual(claims["tenant_id"], "t1")
        self.assertIsNone(svc.verify_token(tok + "tamper"))
        self.assertIsNone(other.verify_token(tok))
        self.assertIsNone(svc.verify_token("u1:t1:admin"))
        expired = svc.issue_token(user, ttl_seconds=-1)
        time.sleep(0.01)
        self.assertIsNone(svc.verify_token(expired))

    def test_rbac_and_tenant_isolation(self) -> None:
        viewer = {"user_id": "u1", "tenant_id": "t1", "role": "viewer"}
        editor = {"user_id": "u2", "tenant_id": "t1", "role": "editor"}
        admin = {"user_id": "u3", "tenant_id": "t1", "role": "admin"}
        self.assertTrue(authorize(viewer, "read", "t1"))
        self.assertFalse(authorize(viewer, "write", "t1"))
        self.assertFalse(authorize(viewer, "delete", "t1"))
        self.assertTrue(authorize(editor, "write", "t1"))
        self.assertFalse(authorize(editor, "delete", "t1"))
        self.assertTrue(authorize(admin, "delete", "t1"))
        # Strict cross-tenant IDOR protection
        self.assertFalse(authorize(admin, "read", "t2"))
        self.assertFalse(authorize(editor, "write", "t2"))

    def test_login_lockout_on_repeated_failures(self) -> None:
        svc = AuthService("secret-one-1234567890-abcdefghij")
        svc.register("u1", "alice", "RightPass!1", "t1")
        for _ in range(5):
            self.assertIsNone(svc.authenticate("alice", "WrongPass"))
        self.assertIsNone(svc.authenticate("alice", "RightPass!1"), "Account must be locked after repeated failures")


if __name__ == "__main__":
    unittest.main()
