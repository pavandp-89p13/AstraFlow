"""Buggy priority queue (drops idempotency check and breaks FIFO tie-breaking)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Job:
    job_id: str
    payload: Any
    priority: int = 0
    attempts: int = 0
    max_attempts: int = 3
    idempotency_key: str | None = None
    last_error: str | None = None
    ready_at: float = 0.0
    seq: int = field(default=0)


class JobQueue:
    def __init__(self) -> None:
        self._jobs: list[Job] = []
        self._counter = 0

    def enqueue(
        self,
        job_id: str,
        payload: Any,
        priority: int = 0,
        max_attempts: int = 3,
        idempotency_key: str | None = None,
        ready_at: float = 0.0,
    ) -> Job:
        self._counter += 1
        job = Job(
            job_id=job_id,
            payload=payload,
            priority=priority,
            max_attempts=max_attempts,
            idempotency_key=idempotency_key,
            ready_at=ready_at,
            seq=self._counter,
        )
        self._jobs.append(job)
        return job

    def dequeue(self, now: float = 0.0) -> Job | None:
        ready = [j for j in self._jobs if j.ready_at <= now]
        if not ready:
            return None
        # BUG: breaks ties in reverse (LIFO) order instead of FIFO
        ready.sort(key=lambda j: (j.priority, j.seq), reverse=True)
        chosen = ready[0]
        self._jobs.remove(chosen)
        return chosen
