"""Dead-letter queue."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class DeadLetterEntry:
    job_id: str
    payload: Any
    attempts: int
    last_error: str


class DeadLetterQueue:
    def __init__(self) -> None:
        self.entries: list[DeadLetterEntry] = []

    def push(self, job_id: str, payload: Any, attempts: int, last_error: str) -> None:
        self.entries.append(DeadLetterEntry(job_id=job_id, payload=payload, attempts=attempts, last_error=last_error))
