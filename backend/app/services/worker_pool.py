# DoS defence, layers 2 and 3: slow work runs in separate processes with a hard timeout,
# and a fixed number of slots means extra requests are refused at once instead of piling up

from __future__ import annotations

import logging
import threading
from concurrent.futures import TimeoutError as FutureTimeout

from pebble import ProcessExpired, ProcessPool

from ..errors import ApiError
from . import predictor

log = logging.getLogger("app.pool")


class InferencePool:
    def __init__(self, model_dir: str, workers: int, queue_size: int, timeout_s: int, n_boot: int):
        self.workers = workers
        self.capacity = workers + queue_size   # jobs running + jobs waiting (2 + 4): request number 7 gets 503
        self.timeout_s = timeout_s
        self._slots = threading.BoundedSemaphore(self.capacity)
        self._in_use = 0
        self._lock = threading.Lock()
        # processes, not threads: a stuck job can be killed (a thread cannot), and the CPU-heavy model
        # never blocks the event loop, so /health and other users keep getting answers
        self._pool = ProcessPool(max_workers=workers, initializer=predictor.init_worker,
                                 initargs=(model_dir, n_boot))
        self.ready = False

    def warm_up(self) -> None:
        # start every worker now so the models are loaded at server start, not on the first request
        futures = [self._pool.schedule(predictor.ping, timeout=120) for _ in range(self.workers)]
        self.ready = all(f.result() for f in futures)

    @property
    def in_use(self) -> int:
        return self._in_use

    def run(self, fn, *args):
        # non-blocking: if every slot is taken the caller gets 503 straight away
        if not self._slots.acquire(blocking=False):
            raise ApiError(503, "SERVER_BUSY", "The detector is busy. Please try again in a few seconds.",
                           headers={"Retry-After": "5"})
        with self._lock:
            self._in_use += 1
        try:
            future = self._pool.schedule(fn, args=args, timeout=self.timeout_s)
            return future.result()
        except FutureTimeout:
            # pebble has already killed that worker and started a fresh one
            log.warning("job %s killed after %ss", fn.__name__, self.timeout_s)
            raise ApiError(503, "PROCESSING_TIMEOUT",
                           f"This input took longer than {self.timeout_s} seconds to process and was stopped.",
                           headers={"Retry-After": "5"})
        except ProcessExpired:
            log.error("worker process died while running %s", fn.__name__)
            raise ApiError(503, "WORKER_RESTARTED", "The detector had to restart. Please try again.",
                           headers={"Retry-After": "5"})
        finally:
            with self._lock:
                self._in_use -= 1
            self._slots.release()

    def close(self) -> None:
        self._pool.stop()
        self._pool.join(timeout=5)
