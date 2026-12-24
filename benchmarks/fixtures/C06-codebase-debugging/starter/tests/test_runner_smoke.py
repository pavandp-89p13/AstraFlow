"""Protected starter test — do not modify."""
from __future__ import annotations

import unittest

from runner.dlq import DeadLetterQueue
from runner.queue import JobQueue
from runner.worker import Worker


class TestRunnerSmoke(unittest.TestCase):
    def test_happy_path_job(self) -> None:
        q = JobQueue()
        dlq = DeadLetterQueue()
        seen = []
        w = Worker(q, dlq, lambda job: seen.append(job.job_id))
        q.enqueue("j1", {"x": 1})
        self.assertEqual(w.process_next(now=0.0), "completed")
        self.assertEqual(seen, ["j1"])


if __name__ == "__main__":
    unittest.main()
