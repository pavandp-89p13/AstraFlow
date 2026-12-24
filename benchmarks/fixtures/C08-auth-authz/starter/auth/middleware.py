"""Broken starter authorization checks (missing RBAC & tenant isolation)."""
from __future__ import annotations

from typing import Any


def authorize(user: dict[str, Any], action: str, resource_tenant_id: str) -> bool:
    # BUG: ignores role hierarchy and cross-tenant IDOR
    return bool(user and action and resource_tenant_id)
