"""Protected starter test — do not modify."""
from __future__ import annotations

import unittest

from ledger.pricing import total_cents
from ledger.service import LedgerService


class TestBasicLedger(unittest.TestCase):
    def test_simple_credit_and_debit(self) -> None:
        svc = LedgerService()
        svc.create_account("a1", 1000)
        self.assertEqual(svc.credit("a1", 500), 1500)
        self.assertEqual(svc.debit("a1", 200), 1300)

    def test_simple_pricing(self) -> None:
        self.assertEqual(total_cents([(10.0, 2)], 0.0), 2000)


if __name__ == "__main__":
    unittest.main()
