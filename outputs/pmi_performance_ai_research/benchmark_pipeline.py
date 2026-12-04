"""Time registered hypothetical-fixture computation in the repository CPU environment."""
import argparse
import csv
import ctypes
from ctypes import wintypes
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
import tempfile
import time

import ifcopenshell

from optimization import CacheKey, JobQueue, fingerprint

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[1]
COPY = OUT.parent / "pmi_di2_independent_checkpoint_copy_20261203"
sys.path.insert(0, str(COPY))

import assessment
import geometry_evidence as geometry
import impact_server
import project_memory
from inference.duration_mlp import DurationModel


def memory_peak():
    class ProcessMemory(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (f"field{i}", ctypes.c_size_t) for i in range(8)
        ]
    counters = ProcessMemory()
    counters.cb = ctypes.sizeof(counters)
    if not hasattr(ctypes, "windll"):
        return None
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    api = ctypes.windll.psapi
    api.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemory), wintypes.DWORD]
    return counters.field0 / 2**20 if api.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb) else None


class Benchmarks:
    def __init__(self):
        self.rows = []

    def measure(self, name, mode, action, repeat=5, batch=1):
        samples = []
        result = None
        for _ in range(repeat):
            start = time.perf_counter_ns()
            for _ in range(batch):
                result = action()
            samples.append((time.perf_counter_ns() - start) / 1e6 / batch)
        self.rows.append({"operation": name, "mode": mode, "samples": repeat, "repeats_per_sample": batch,
                          "median_ms": round(median(samples), 6), "min_ms": round(min(samples), 6),
                          "max_ms": round(max(samples), 6), "process_peak_working_set_mib": memory_peak()})
        return result


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def run():
    bench = Benchmarks()
    paths = [geometry.MODEL_DIR / geometry.MODELS[v]["file"] for v in ("V1", "V3")]
    names = [p.name for p in paths]
    digests = [sha256(p.read_bytes()).hexdigest() for p in paths]
    assert digests == [geometry.MODELS[v]["sha256"] for v in ("V1", "V3")]
    p = paths[-1]
    bench.measure("source IFC read plus SHA-256", "filesystem warm", lambda: sha256(p.read_bytes()).hexdigest())
    bench.measure("IFC import", "new parse, OS file cache warm", lambda: ifcopenshell.open(str(p)))
    raw, _ = bench.measure("geometry, parse and Qto", "uncached", lambda: geometry._boxes(p))
    contacts = bench.measure("all-pairs contact detection", "fresh scan of resident geometry", lambda: geometry._contacts(raw))
    bench.measure("net/gross and formwork quantities", "resident geometry and contacts",
                  lambda: (geometry._surfaces(raw, contacts), geometry._total(raw)))
    bench.measure("registered geometry pipeline", "first in-process request", lambda: geometry.load("V3"), repeat=1)
    bench.measure("registered geometry pipeline", "existing in-process cache hit", lambda: geometry.load("V3"), batch=500)
    bench.measure("ordered IFC revision comparison", "uncached candidate route",
                  lambda: impact_server.compare_uploads(paths, names, digests), repeat=3)
    generated = bench.measure("untimed graph generation", "fresh worker, V3",
                              lambda: impact_server.autonomous.run_generation(p, p.name, digests[-1]), repeat=3)
    assert generated["data"]["binding"]["model_sha256"] == digests[-1]
    def compare():
        return impact_server.compute(paths, names, digests, "benchmark", "benchmark")[0]
    response = bench.measure("full untimed revision impact", "new computation", compare, repeat=3)
    assert response["context"]["d13_active"]
    key = CacheKey("untimed-impact", tuple(digests), fingerprint(b"{}"), "SI", "pmi-construction-impact/1")
    queue = JobQueue(workers=1, max_bytes=96 * 2**20)
    def deterministic_payload(body):
        # Restrict cacheable content to deterministic values, excluding request-local references.
        return compact({k: body["data"][k] for k in ("counts", "graph_changes", "impacts")})
    try:
        expected = deterministic_payload(response)
        first = queue.submit(key, lambda: deterministic_payload(compare())).result()
        assert first == expected
        cached = bench.measure("verified ordered revision content cache", "hit, immutable bytes",
                               lambda: queue.submit(key, lambda: b"miss").result(), batch=300)
        assert cached == expected
    finally:
        queue.close()
    net = bench.measure("pinned MLP checkpoint load", "first object, CPU", DurationModel, repeat=1)
    assert net.available
    import numpy as np
    descriptors = np.array([[9600, 28000, 2, 52, 17, 1, 2700, 160, 1950],
                            [9600, 28000, 2, 52, 19, 1, 2700, 160, 1950]], dtype=float)
    bench.measure("manual descriptor scaling", "resident input", lambda: net._scaled(descriptors), batch=500)
    singles = bench.measure("pinned MLP CPU inference", "two singles, manual fixture",
                             lambda: [net.forward(descriptors[i:i+1])[0] for i in range(2)], batch=100)
    batched = bench.measure("pinned MLP CPU inference", "two rows in one call, manual fixture",
                             lambda: net.forward(descriptors), batch=100)
    assert np.allclose(singles, batched, atol=1e-4, rtol=0)
    with tempfile.TemporaryDirectory(prefix="pmi-performance-") as directory:
        mem = project_memory.Memory(Path(directory))
        try:
            assessment.adopt_proposed(mem, {"actor": "Research benchmark"}, "professional")
            def alternatives():
                return assessment.alternatives(mem, "V3", {"formwork_areas": [50, 100, 150]}, policy="cost")
            evaluated = bench.measure("preliminary alternatives", "warm geometry, four enumerated scenarios", alternatives)
            assert evaluated["combinations"] == 4 and evaluated["scope"] == "hypothetical_fixture_only"
        finally:
            mem.close()
    return bench.rows, {"fixtures": digests, "mlp_batch_abs_error": float(np.max(np.abs(np.array(singles)-batched))),
                        "cache_bytes_equivalent": True, "cpu_runtime": sys.version, "note": "CPM and CP-SAT excluded from the multistorey profile"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    rows, evidence = run()
    with (OUT / "PERFORMANCE_BENCHMARKS.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    (OUT / "pipeline_equivalence.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    for row in rows:
        print(f"{row['median_ms']:10.4f} ms  {row['operation']} ({row['mode']})")
