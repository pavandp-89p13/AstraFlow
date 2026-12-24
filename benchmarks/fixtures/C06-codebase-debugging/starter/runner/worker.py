"""Buggy worker (swallows exceptions and retries poison jobs forever)."""
from __future__ import annotations

from typing import Callable

from runner.dlq import DeadLetterQueue
from runner.queue import Job, JobQueue
from runner.retry import compute_backoff


class Worker:
    def __init__(self, queue: JobQueue, dlq: DeadLetterQueue, handler: Callable[[Job], None]) -> None:
        self.queue = queue
        self.dlq = dlq
        self.handler = handler
        self.completed: list[str] = []

    def process_next(self, now: float = 0.0) -> str:
        job = self.queue.dequeue(now=now)
        if job is None:
            return "idle"
        job.attempts += 1
        try:
            self.handler(job)
            self.completed.append(job.job_id)
            return "completed"
        except Exception:  # BUG: swallows error and re-enqueues unconditionally
            delay = compute_backoff(job.attempts)
            job.ready_at = now + delay
            self.queue._jobs.append(job)
            return "retried"
