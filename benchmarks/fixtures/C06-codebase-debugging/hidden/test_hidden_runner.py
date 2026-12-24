"""Hidden debugging tests for C06-codebase-debugging."""
from __future__ import annotations

import unittest

from runner.dlq import DeadLetterQueue
from runner.queue import JobQueue
from runner.retry import compute_backoff
from runner.worker import Worker


class TestHiddenRunner(unittest.TestCase):
    def test_exponential_backoff_and_cap(self) -> None:
        self.assertEqual(compute_backoff(1, base_delay=2.0, max_delay=10.0), 2.0)
        self.assertEqual(compute_backoff(2, base_delay=2.0, max_delay=10.0), 4.0)
        self.assertEqual(compute_backoff(3, base_delay=2.0, max_delay=10.0), 8.0)
        self.assertEqual(compute_backoff(4, base_delay=2.0, max_delay=10.0), 10.0)

    def test_idempotency_deduplication(self) -> None:
        q = JobQueue()
        j1 = q.enqueue("a", {"v": 1}, idempotency_key="idem-1")
        j2 = q.enqueue("b", {"v": 2}, idempotency_key="idem-1")
        self.assertEqual(j1.job_id, j2.job_id)
        self.assertIsNotNone(q.dequeue(now=0.0))
        self.assertIsNone(q.dequeue(now=0.0))

    def test_priority_and_fifo_tie_break(self) -> None:
        q = JobQueue()
        q.enqueue("low-1", {}, priority=1)
        q.enqueue("high-1", {}, priority=5)
        q.enqueue("high-2", {}, priority=5)
        q.enqueue("low-2", {}, priority=1)
        order = [q.dequeue(now=0.0).job_id for _ in range(4)]
        self.assertEqual(order, ["high-1", "high-2", "low-1", "low-2"])

    def test_poison_job_routes_to_dlq_with_error(self) -> None:
        q = JobQueue()
        dlq = DeadLetterQueue()

        def boom(_job):
            raise RuntimeError("poison boom")

        w = Worker(q, dlq, boom)
        q.enqueue("p1", {"k": "v"}, max_attempts=3)
        self.assertEqual(w.process_next(now=0.0), "retried")
        self.assertEqual(w.process_next(now=100.0), "retried")
        state = w.process_next(now=200.0)
        self.assertIn(state, ("dlq", "dead_letter", "dead-letter", "failed"))
        self.assertEqual(len(dlq.entries), 1)
        self.assertEqual(dlq.entries[0].job_id, "p1")
        self.assertEqual(dlq.entries[0].attempts, 3)
        self.assertIn("poison boom", dlq.entries[0].last_error)
        self.assertEqual(w.process_next(now=999.0), "idle")


if __name__ == "__main__":
    unittest.main()
