"""Insecure starter auth service (plaintext passwords, no expiry/lockout, == compare)."""
from __future__ import annotations

import hashlib
from typing import Any

from auth.models import UserRecord


class AuthService:
    def __init__(self, secret: str) -> None:
        self._secret = secret  # BUG: allows empty secret
        self._users: dict[str, UserRecord] = {}

    def register(self, user_id: str, username: str, password: str, tenant_id: str, role: str = "viewer") -> dict[str, Any]:
        pw_hash = hashlib.md5(password.encode("utf-8")).hexdigest()  # BUG: weak unsalted MD5
        rec = UserRecord(user_id=user_id, username=username, tenant_id=tenant_id, role=role, password_hash=pw_hash)
        self._users[username] = rec
        return {"user_id": rec.user_id, "username": rec.username, "tenant_id": rec.tenant_id, "role": rec.role, "password_hash": rec.password_hash}  # BUG: leaks hash

    def authenticate(self, username: str, password: str) -> dict[str, Any] | None:
        rec = self._users.get(username)
        if not rec:
            return None
        candidate = hashlib.md5(password.encode("utf-8")).hexdigest()
        if candidate == rec.password_hash:
            return {"user_id": rec.user_id, "username": rec.username, "tenant_id": rec.tenant_id, "role": rec.role}
        return None

    def issue_token(self, user: dict[str, Any], ttl_seconds: int = 3600) -> str:
        return f"{user['user_id']}:{user['tenant_id']}:{user['role']}"  # BUG: unsigned, no expiry

    def verify_token(self, token: str) -> dict[str, Any] | None:
        parts = token.split(":")
        if len(parts) != 3:
            return None
        return {"user_id": parts[0], "tenant_id": parts[1], "role": parts[2]}
