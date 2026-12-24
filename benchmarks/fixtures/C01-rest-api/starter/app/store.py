"""Starter in-memory item store (to be completed by candidate)."""
from __future__ import annotations

import threading
from typing import Any


class ItemStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._items: dict[int, dict[str, Any]] = {}
        self._next_id = 1

    def count(self) -> int:
        with self._lock:
            return len(self._items)
