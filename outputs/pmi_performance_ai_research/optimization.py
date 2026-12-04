"""Isolated reuse and execution primitives. Values crossing the cache are immutable bytes."""
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
import re
from threading import BoundedSemaphore, Lock


@dataclass(frozen=True)
class CacheKey:
    operation: str
    sources: tuple[str, ...]
    configuration_sha256: str
    units: str
    engine_version: str
    model_sha256: str | None = None

    def __post_init__(self):
        if not self.operation or not self.sources or not self.units or not self.engine_version:
            raise ValueError("operation, version, units and ordered sources are required")
        fingerprints = (*self.sources, self.configuration_sha256)
        if self.model_sha256 is not None:
            fingerprints += (self.model_sha256,)
        if any(not re.fullmatch(r"[a-f0-9]{64}", digest) for digest in fingerprints):
            raise ValueError("cache fingerprints must be SHA-256 digests")


def fingerprint(content: bytes) -> str:
    return sha256(content).hexdigest()


class JobQueue:
    """Bounded local coalescing for CPU jobs or one GPU owner."""
    def __init__(self, *, workers=2, pending=4, max_bytes=32 * 2**20, max_entries=128):
        if workers < 1 or pending < 0 or max_bytes < 0 or max_entries < 1:
            raise ValueError("invalid worker, queue or cache limit")
        self.executor = ThreadPoolExecutor(max_workers=workers)
        self.slots = BoundedSemaphore(workers + pending)
        self.cache = OrderedDict()
        self.inflight = {}
        self.limit = max_bytes
        self.max_entries = max_entries
        self.bytes = 0
        self.lock = Lock()

    def submit(self, key, work):
        with self.lock:
            if key in self.cache:
                cached = Future()
                cached.set_result(self.cache[key])
                self.cache.move_to_end(key)
                return cached
            if key in self.inflight:
                return self.inflight[key]
            if not self.slots.acquire(blocking=False):
                raise RuntimeError("local computation queue is full")
            try:
                future = self.executor.submit(work)
            except BaseException:
                self.slots.release()
                raise
            self.inflight[key] = future
        # A completed future can invoke its callback immediately. Register it outside the lock.
        future.add_done_callback(lambda completed: self._finish(key, completed))
        return future

    def _finish(self, key, completed):
        with self.lock:
            try:
                if completed.cancelled() or completed.exception() is not None:
                    return
                result = completed.result()
                if not isinstance(result, bytes) or len(result) > self.limit:
                    return
                while self.cache and (self.bytes + len(result) > self.limit or len(self.cache) >= self.max_entries):
                    self.bytes -= len(self.cache.popitem(last=False)[1])
                self.cache[key] = result
                self.bytes += len(result)
            finally:
                self.inflight.pop(key)
                self.slots.release()

    def close(self):
        self.executor.shutdown(wait=True, cancel_futures=False)


def graph_rebuild_scope(old_nodes, new_nodes, old_edges, new_edges):
    """Conservative invalidation on old and new weakly connected components.

    Nodes map stable identities to full geometric/semantic digests. Edges are
    directed (source, target, relationship_digest) tuples. Unknown identity or
    context must trigger a full rebuild before using this helper.
    """
    affected = {key for key in old_nodes.keys() | new_nodes.keys() if old_nodes.get(key) != new_nodes.get(key)}
    for source, target, _ in old_edges ^ new_edges:
        affected.update((source, target))
    neighbors = {}
    for a, b, _ in old_edges | new_edges:
        neighbors.setdefault(a, set()).add(b)
        neighbors.setdefault(b, set()).add(a)
    remaining = list(affected)
    while remaining:
        node = remaining.pop()
        for key in neighbors.get(node, set()) - affected:
            affected.add(key)
            remaining.append(key)
    return affected


def evaluate_alternatives(queue, tasks, *, window):
    """Evaluate with bounded concurrency, returning the original alternative ordering.

    Each item is (computation key, callable). Include geometry, input and
    engineering-assumption revisions in that key. Stakeholder weights apply after
    this function returns. A window cannot exceed the queue's admitted capacity.
    """
    if window < 1:
        raise ValueError("alternative concurrency must be positive")
    tasks = iter(tasks)
    remaining = []
    for key, work in tasks:
        remaining.append(queue.submit(key, work))
        if len(remaining) == window:
            yield remaining.pop(0).result()
    for future in remaining:
        yield future.result()
