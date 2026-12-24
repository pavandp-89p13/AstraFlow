"""Protected characterization tests — do not modify."""
from __future__ import annotations

import unittest

from billing.processor import process_invoice


class TestBilling(unittest.TestCase):
    def test_standard_invoice(self) -> None:
        res = process_invoice({
            "currency": "USD",
            "region": "US-CA",
            "coupon": "SAVE10",
            "items": [{"name": "Book", "qty": 2, "unit_price": "19.99"}],
        })
        self.assertEqual(res["subtotal"], "39.98")
        self.assertEqual(res["discount"], "4.00")
        self.assertEqual(res["tax"], "2.97")
        self.assertEqual(res["total"], "38.95")

    def test_refund_and_exempt(self) -> None:
        res = process_invoice({
            "currency": "EUR",
            "region": "EU",
            "tax_exempt": True,
            "refund": True,
            "items": [{"name": "Seat", "qty": 1, "unit_price": "10.00"}],
        })
        self.assertEqual(res["tax"], "0.00")
        self.assertEqual(res["total"], "-10.00")


if __name__ == "__main__":
    unittest.main()
