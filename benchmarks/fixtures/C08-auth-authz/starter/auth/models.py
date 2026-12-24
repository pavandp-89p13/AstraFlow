"""Auth data models."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class UserRecord:
    user_id: str
    username: str
    tenant_id: str
    role: str  # "viewer" | "editor" | "admin"
    password_hash: str
    failed_attempts: int = 0
    locked: bool = False
