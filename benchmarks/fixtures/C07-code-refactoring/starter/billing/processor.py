"""Monolithic billing processor — refactor into clean cohesive functions/modules."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

SUPPORTED_CURRENCIES = {"USD", "EUR", "GBP"}
COUPONS = {"SAVE10": Decimal("0.10"), "FLAT5": Decimal("5.00")}
TAX_RATES = {"US-CA": Decimal("0.0825"), "US-NY": Decimal("0.08875"), "US-OR": Decimal("0.00"), "EU": Decimal("0.20")}


def process_invoice(invoice: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(invoice, dict):
        raise ValueError("invoice must be a dict")
    currency = invoice.get("currency", "USD")
    if currency not in SUPPORTED_CURRENCIES:
        raise ValueError(f"unsupported currency: {currency}")
    region = invoice.get("region", "US-OR")
    if region not in TAX_RATES:
        raise ValueError(f"unsupported region: {region}")
    raw_items = invoice.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("items must be a non-empty list")
    tax_exempt = bool(invoice.get("tax_exempt", False))
    coupon = invoice.get("coupon")
    is_refund = bool(invoice.get("refund", False))

    subtotal = Decimal("0.00")
    normalized_lines: list[dict[str, Any]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            raise ValueError("line item must be a dict")
        name = str(item.get("name", "")).strip()
        if not name:
            raise ValueError("line item name is required")
        qty = item.get("qty")
        unit_price = item.get("unit_price")
        if not isinstance(qty, int) or isinstance(qty, bool) or qty <= 0:
            raise ValueError("qty must be a positive int")
        try:
            price_dec = Decimal(str(unit_price))
        except Exception as exc:
            raise ValueError("invalid unit_price") from exc
        if price_dec < 0:
            raise ValueError("unit_price must be non-negative")
        line_total = (price_dec * qty).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        subtotal += line_total
        normalized_lines.append({"name": name, "qty": qty, "unit_price": str(price_dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)), "line_total": str(line_total)})

    discount = Decimal("0.00")
    if coupon is not None:
        if coupon not in COUPONS:
            raise ValueError(f"unknown coupon: {coupon}")
        if coupon == "SAVE10":
            discount = (subtotal * COUPONS[coupon]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        else:
            discount = min(COUPONS[coupon], subtotal).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    taxable = (subtotal - discount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    tax = Decimal("0.00") if tax_exempt else (taxable * TAX_RATES[region]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    total = (taxable + tax).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    if is_refund:
        subtotal = -subtotal
        discount = -discount
        tax = -tax
        total = -total

    return {
        "currency": currency,
        "region": region,
        "lines": normalized_lines,
        "subtotal": str(subtotal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "discount": str(discount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "tax": str(tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "total": str(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        "tax_exempt": tax_exempt,
        "refund": is_refund,
    }
