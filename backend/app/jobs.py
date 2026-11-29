"""In-process job queue (asyncio + thread pool). Concurrency 1 by default: one recording at a time."""

from __future__ import annotations

import asyncio
import logging
from concurrent.futures import ThreadPoolExecutor

from .config import get_settings

log = logging.getLogger(__name__)


class JobQueue:
    def __init__(self, concurrency: int = 1):
        self.concurrency = max(1, concurrency)
        self.queue: asyncio.Queue[int] = asyncio.Queue()
        self._workers: list[asyncio.Task] = []
        self._executor = ThreadPoolExecutor(max_workers=self.concurrency, thread_name_prefix="ecr-job")
        self.in_flight: set[int] = set()

    async def start(self) -> None:
        for i in range(self.concurrency):
            self._workers.append(asyncio.create_task(self._worker(i)))

    async def stop(self) -> None:
        for w in self._workers:
            w.cancel()
        self._executor.shutdown(wait=False, cancel_futures=True)

    def submit(self, assessment_id: int) -> None:
        self.queue.put_nowait(assessment_id)

    @property
    def pending(self) -> int:
        return self.queue.qsize()

    async def _worker(self, idx: int) -> None:
        from .services import run_assessment_job

        loop = asyncio.get_running_loop()
        while True:
            assessment_id = await self.queue.get()
            self.in_flight.add(assessment_id)
            try:
                await loop.run_in_executor(self._executor, run_assessment_job, assessment_id)
            except Exception:  # pragma: no cover - run_assessment_job handles its own errors
                log.exception("worker %s crashed on assessment %s", idx, assessment_id)
            finally:
                self.in_flight.discard(assessment_id)
                self.queue.task_done()


_queue: JobQueue | None = None


def get_queue() -> JobQueue:
    global _queue
    if _queue is None:
        _queue = JobQueue(get_settings().job_concurrency)
    return _queue
