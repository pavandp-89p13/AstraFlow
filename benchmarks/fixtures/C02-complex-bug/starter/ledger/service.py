"""Buggy account balance service (non-atomic RMW / TOCTOU race)."""
from __future__ import annotations

import time


class LedgerService:
    def __init__(self) -> None:
        self._balances: dict[str, int] = {}

    def create_account(self, account_id: str, initial_cents: int = 0) -> None:
        self._balances[account_id] = int(initial_cents)

    def get_balance(self, account_id: str) -> int:
        return self._balances[account_id]

    def credit(self, account_id: str, amount_cents: int) -> int:
        if amount_cents <= 0:
            raise ValueError("amount must be positive")
        current = self._balances[account_id]
        time.sleep(0.0005)  # simulates I/O widening race window
        updated = current + amount_cents
        self._balances[account_id] = updated
        return updated

    def debit(self, account_id: str, amount_cents: int) -> int:
        if amount_cents <= 0:
            raise ValueError("amount must be positive")
        current = self._balances[account_id]
        if current < amount_cents:
            raise ValueError("insufficient funds")
        time.sleep(0.0005)
        updated = current - amount_cents
        self._balances[account_id] = updated
        return updated
