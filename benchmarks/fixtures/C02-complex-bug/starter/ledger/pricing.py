"""Buggy float-based pricing calculator."""
from __future__ import annotations


def total_cents(items: list[tuple[float, int]], discount_percent: float = 0.0) -> int:
    # BUG: binary float rounding drift (e.g. 0.1 + 0.2, 19.99 * 3, 15% discount)
    subtotal = 0.0
    for unit_price, qty in items:
        if qty < 0 or unit_price < 0:
            raise ValueError("price and qty must be non-negative")
        subtotal += unit_price * qty
    discounted = subtotal * (1.0 - discount_percent / 100.0)
    return int(discounted * 100)
