"""C03 integration reference. No filesystem, web, or model dependencies."""
from dataclasses import dataclass
from hashlib import sha256
import json
from threading import RLock
from uuid import uuid4

from optimization import CacheKey, JobQueue


VERSION = "pmi.compute/1"


def canonical_digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class Context:
    project_id: str
    revision_epoch: str
    authorization_epoch: str

    def __post_init__(self):
        if not (self.project_id and self.revision_epoch and self.authorization_epoch):
            raise ValueError("project, revision and authorization epochs are required")


def operation_key(operation, ctx, sources, config, *, units, engine, schema,
                  model_sha256=None, preprocessing_sha256=None):
    sources = tuple(sources)
    if not schema or not isinstance(config, dict) or not sources:
        raise ValueError("sources, typed configuration and a result schema are required")
    if bool(model_sha256) != bool(preprocessing_sha256):
        raise ValueError("model and preprocessing hashes must be supplied together")
    config_sha = canonical_digest({"schema": schema, "project": ctx.project_id, "permissions": ctx.authorization_epoch,
                                   "config": config, "preprocessing": preprocessing_sha256})
    # Hashes are validated by CacheKey. Including the preprocessing hash as an ordered identity also validates it.
    ordered = sources + ((preprocessing_sha256,) if preprocessing_sha256 else ())
    return CacheKey(operation, ordered, config_sha, units, engine, model_sha256)


@dataclass
class _Receipt:
    principal: str
    context: Context
    future: object
    cancelled: bool = False


class ProjectJobs:
    """Local reference. The caller implements current context and authentication."""
    def __init__(self, check_context, *, workers=2, pending=4, max_receipts=128):
        if max_receipts < 1:
            raise ValueError("receipt limit must be positive")
        self.check_context = check_context
        self.queue = JobQueue(workers=workers, pending=pending)
        self.receipts = {}
        self.max_receipts = max_receipts
        self.lock = RLock()

    def submit(self, principal, ctx, operation, sources, config, work, **key_options):
        if not self.check_context(principal, ctx):
            raise PermissionError("active project context required")
        with self.lock:
            if len(self.receipts) >= self.max_receipts:
                raise RuntimeError("job receipt capacity reached")
            key = operation_key(operation, ctx, sources, config, **key_options)
            future = self.queue.submit(key, work)
            job_id = uuid4().hex
            self.receipts[job_id] = _Receipt(principal, ctx, future)
            return job_id

    def _owned(self, principal, job_id):
        row = self.receipts.get(job_id)
        if row is None or row.principal != principal:
            raise LookupError("unknown job")
        return row

    def inspect(self, principal, job_id):
        with self.lock:
            row = self._owned(principal, job_id)
            if not self.check_context(principal, row.context):
                raise PermissionError("project context changed")
            if row.cancelled:
                return {"state": "cancelled", "result": None}
            future = row.future
            if not future.done():
                return {"state": "running" if future.running() else "queued", "result": None}
            if future.cancelled() or future.exception() is not None:
                return {"state": "failed", "result": None}
            payload = future.result()
            if not isinstance(payload, bytes):
                return {"state": "failed", "result": None}
            return {"state": "ready", "result": payload, "sha256": sha256(payload).hexdigest()}

    def cancel(self, principal, job_id):
        with self.lock:
            row = self._owned(principal, job_id)
            row.cancelled = True

    def forget(self, principal, job_id):
        # A caller may discard its handle after authorizations or revisions change.
        with self.lock:
            self._owned(principal, job_id)
            del self.receipts[job_id]

    def close(self):
        self.queue.close()


@dataclass(frozen=True)
class Calibration:
    runtime: str
    workload: str
    cpu_ms: float
    cuda_ms: float
    equivalent: bool


def inference_backend(calibration, *, runtime, workload, cuda_ready, gpu_slot, device_resident):
    """Select a backend only for an exact, measured and equivalent workload."""
    if (calibration is None or calibration.runtime != runtime or calibration.workload != workload
            or not calibration.equivalent or not (cuda_ready and gpu_slot and device_resident)):
        return "cpu"
    return "cuda" if 0 < calibration.cuda_ms < 0.8 * calibration.cpu_ms else "cpu"
