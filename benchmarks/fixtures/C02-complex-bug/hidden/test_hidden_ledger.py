"""Hidden regression & concurrency tests for C02-complex-bug."""
from __future__ import annotations

import threading
import unittest
from datetime import datetime, timedelta, timezone

from ledger.cache import PromoCache
from ledger.pricing import total_cents
from ledger.service import LedgerService


class TestHiddenLedger(unittest.TestCase):
    def test_cache_tenant_and_instance_isolation(self) -> None:
        c1 = PromoCache()
        c2 = PromoCache()
        now = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
        c1.set("tenant-a", "SAVE10", 10, ttl_seconds=60, now=now)
        self.assertEqual(c1.get("tenant-a", "SAVE10", now=now), 10)
        self.assertIsNone(c1.get("tenant-b", "SAVE10", now=now))
        self.assertIsNone(c2.get("tenant-a", "SAVE10", now=now))

    def test_cache_utc_expiry_boundary(self) -> None:
        c = PromoCache()
        t0 = datetime(2026, 6, 1, 10, 0, 0, tzinfo=timezone.utc)
        c.set("t1", "PROMO", 25, ttl_seconds=30, now=t0)
        self.assertEqual(c.get("t1", "PROMO", now=t0 + timedelta(seconds=29)), 25)
        self.assertIsNone(c.get("t1", "PROMO", now=t0 + timedelta(seconds=30)))

    def test_cache_timezone_conversion(self) -> None:
        c = PromoCache()
        plus2 = timezone(timedelta(hours=2))
        set_time = datetime(2026, 6, 1, 12, 0, 0, tzinfo=plus2)  # 10:00 UTC
        c.set("t1", "TZ", 5, ttl_seconds=60, now=set_time)
        self.assertEqual(c.get("t1", "TZ", now=datetime(2026, 6, 1, 10, 0, 30, tzinfo=timezone.utc)), 5)
        self.assertIsNone(c.get("t1", "TZ", now=datetime(2026, 6, 1, 10, 1, 0, tzinfo=timezone.utc)))

    def test_exact_decimal_pricing(self) -> None:
        self.assertEqual(total_cents([(0.1, 1), (0.2, 1)], 0.0), 30)
        self.assertEqual(total_cents([(19.99, 3)], 0.0), 5997)
        self.assertEqual(total_cents([(1.005, 1)], 0.0), 101)
        self.assertEqual(total_cents([(10.00, 1)], 15.0), 850)

    def test_concurrent_credits_no_lost_updates(self) -> None:
        svc = LedgerService()
        svc.create_account("acct", 0)
        threads = [threading.Thread(target=lambda: [svc.credit("acct", 10) for _ in range(25)]) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(svc.get_balance("acct"), 1000)

    def test_concurrent_debits_no_overdraft(self) -> None:
        svc = LedgerService()
        svc.create_account("acct", 100)
        successes = []
        lock = threading.Lock()

        def try_debit() -> None:
            try:
                svc.debit("acct", 60)
                with lock:
                    successes.append(1)
            except ValueError:
                return

        threads = [threading.Thread(target=try_debit) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(successes), 1)
        self.assertEqual(svc.get_balance("acct"), 40)


if __name__ == "__main__":
    unittest.main()
