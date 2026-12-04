"""Synthetic, same-runtime CPU/CUDA comparison. No stored model or dataset is loaded."""
import argparse
import csv
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import importlib.metadata
import json
from pathlib import Path
import shutil
import subprocess
from threading import Event, Thread
import time

import numpy
import torch
from torch import nn

OUT = Path(__file__).resolve().parent


class ProcessMemory(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("page_faults", wintypes.DWORD)] + [
        (name, ctypes.c_size_t) for name in ("peak_working_set", "working_set", "peak_pool_paged", "pool_paged",
                                            "peak_pool_nonpaged", "pool_nonpaged", "pagefile", "peak_pagefile")
    ]


def peak_working_set():
    if not hasattr(ctypes, "windll"):
        return None
    counts = ProcessMemory()
    counts.cb = ctypes.sizeof(counts)
    kernel = ctypes.windll.kernel32
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi = ctypes.windll.psapi
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemory), wintypes.DWORD]
    return counts.peak_working_set / 2**20 if psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counts), counts.cb) else None


@dataclass
class Utilization:
    samples: list[int]

    def __enter__(self):
        self.stop = Event()
        self.thread = None
        if shutil.which("nvidia-smi"):
            self.thread = Thread(target=self.collect, daemon=True)
            self.thread.start()
        return self

    def collect(self):
        while not self.stop.is_set():
            try:
                report = subprocess.run(["nvidia-smi", "--id=0", "--query-gpu=utilization.gpu",
                                         "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5, check=True)
                self.samples.append(int(report.stdout.strip()))
            except (OSError, ValueError, subprocess.SubprocessError):
                return
            self.stop.wait(.08)

    def __exit__(self, *exc):
        self.stop.set()
        if self.thread is not None:
            self.thread.join()


def model(size):
    return nn.Sequential(nn.Linear(size, size), nn.ReLU(), nn.Linear(size, size),
                         nn.ReLU(), nn.Linear(size, 16))


def environment():
    p = torch.cuda.get_device_properties(0) if torch.cuda.is_available() else None
    imports = {d.metadata["Name"]: d.version for d in importlib.metadata.distributions()}
    return {
        "torch": torch.__version__, "cuda_runtime": torch.version.cuda, "cudnn_integer": torch.backends.cudnn.version(),
        "numpy": numpy.__version__, "cuda_available": p is not None,
        "gpu": None if p is None else {"name": p.name, "capability": [p.major, p.minor], "memory_bytes": p.total_memory,
                                       "multiprocessors": p.multi_processor_count},
        "dependencies": dict(sorted(imports.items(), key=lambda pair: pair[0].lower())),
        "torch_threads": torch.get_num_threads(),
    }


def workload(device, precision, phase, *, batch, size, seconds):
    cuda = device.type == "cuda"
    train = phase == "optimizer_step"
    torch.manual_seed(86127)
    net = model(size).to(device)
    x = torch.randn(batch, size).to(device)
    y = torch.randn(batch, 16).to(device)
    net.train(train)
    optimizer = torch.optim.SGD(net.parameters(), lr=1e-4)
    use_amp = precision == "amp_fp16"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp and train)

    def step():
        if train:
            optimizer.zero_grad(set_to_none=True)
        with torch.set_grad_enabled(train), torch.autocast(device_type=device.type, dtype=torch.float16, enabled=use_amp):
            output = net(x)
            loss = (output.float() - y).square().mean() if train else None
        if train:
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
        return output

    for _ in range(10):
        output = step()
    if cuda:
        torch.cuda.synchronize(device)
        torch.cuda.reset_peak_memory_stats(device)
    count = 0
    with Utilization([]) if cuda else UtilizationDisabled() as usage:
        start = time.perf_counter()
        while time.perf_counter() - start < seconds:
            for _ in range(8):
                output = step()
                count += 1
            if cuda:
                torch.cuda.synchronize(device)
        elapsed = time.perf_counter() - start
    peak_device = torch.cuda.max_memory_allocated(device) / 2**20 if cuda else None
    sample_count = len(usage.samples)
    return {
        "device": device.type, "precision": precision, "phase": phase, "batch": batch,
        "features": size, "iterations": count, "seconds": elapsed, "ms_per_batch": 1000 * elapsed / count,
        "samples_per_second": count * batch / elapsed, "cpu_process_peak_mib": peak_working_set(),
        "gpu_allocator_peak_mib": peak_device, "gpu_utilization_samples": sample_count,
        "gpu_utilization_mean_pct": sum(usage.samples) / sample_count if sample_count else None,
        "finite": bool(torch.isfinite(output).all()),
    }


class UtilizationDisabled:
    samples = ()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return None


def numerical_equivalence():
    torch.manual_seed(86127)
    cpu = model(256).eval()
    x = torch.randn(64, 256)
    with torch.inference_mode():
        expected = cpu(x)
        gpu = cpu.to("cuda")
        x_gpu = x.to("cuda")
        actual = gpu(x_gpu).cpu()
        with torch.autocast("cuda", dtype=torch.float16):
            mixed = gpu(x_gpu).float().cpu()
    return {
        "fp32_pass": torch.allclose(actual, expected, rtol=2e-5, atol=2e-6),
        "fp32_max_abs_error": (expected - actual).abs().max().item(),
        "amp_fp16_pass": torch.allclose(mixed, expected, rtol=1e-2, atol=5e-4),
        "amp_fp16_max_abs_error": (expected - mixed).abs().max().item(),
        "scope": "synthetic untrained MLP forward only",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=1.1)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    if args.seconds <= 0 or args.threads <= 0:
        parser.error("seconds and threads must be positive")
    torch.set_num_threads(args.threads)
    torch.set_num_interop_threads(1)
    config = environment()
    if not config["cuda_available"]:
        raise SystemExit("CUDA is unavailable in this interpreter")
    config["numerical_equivalence"] = numerical_equivalence()
    rows = []
    for device, precision in (("cpu", "fp32"), ("cuda", "fp32"), ("cuda", "amp_fp16")):
        for batch, size in [(8, 16), (64, 256), (512, 512)]:
            for phase in ("inference", "optimizer_step"):
                row = workload(torch.device(device), precision, phase, batch=batch, size=size, seconds=args.seconds)
                if not row["finite"]:
                    raise ArithmeticError(row)
                rows.append(row)
    (OUT / "gpu_environment.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    with (OUT / "CPU_GPU_BENCHMARKS.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(config["numerical_equivalence"], indent=2))


if __name__ == "__main__":
    main()
