"""Buggy tenant promo cache (shared default store + naive time expiry)."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any


class PromoCache:
    def __init__(self, store: dict[str, tuple[Any, datetime]] = {}) -> None:  # BUG: mutable default + no tenant isolation
        self._store = store

    def set(self, tenant_id: str, code: str, value: Any, ttl_seconds: int, now: datetime | None = None) -> None:
        ref = now if now is not None else datetime.now()  # BUG: naive local datetime
        self._store[code] = (value, ref + timedelta(seconds=ttl_seconds))  # BUG: ignores tenant_id

    def get(self, tenant_id: str, code: str, now: datetime | None = None) -> Any | None:
        entry = self._store.get(code)
        if entry is None:
            return None
        value, expires_at = entry
        ref = now if now is not None else datetime.now()
        if ref > expires_at:  # BUG: off-by-one boundary (should expire at >=) and naive vs aware crash
            self._store.pop(code, None)
            return None
        return value
