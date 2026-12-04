# Hardware and CUDA audit

3 December 2026 · Windows x64 · Independent verification

| Component | Observed |
|---|---|
| CPU | Intel Core i9-14900HX, 24 physical and 32 logical cores |
| RAM | Two 32 GiB DIMMs, 64 GiB installed; 63.63 GiB addressable |
| GPU | NVIDIA GeForce RTX 4070 Laptop GPU, compute capability 8.9, 8,188 MiB dedicated memory. Intel UHD also present. |
| NVIDIA driver | 555.97, reporting CUDA driver compatibility 12.5 |
| Standalone CUDA toolkit | No `nvcc` found on PATH or toolkit identified in the standard installation directory |
| Disk | About 512 GiB free on C: at initial diagnostic |
| `.venv-gpu` | Python 3.12.14, PyTorch 2.6.0+cu124, CUDA runtime 12.4, cuDNN 9.1.0, NumPy 1.26.4, CUDA available. PyG absent. |
| `.venv` | Python 3.14.7, PyTorch 2.15.0+cpu, PyG 2.8.1 and IfcOpenShell 0.9.0.post1. CUDA unavailable. |
| `.venv-planning` | Python 3.12.14, OR-Tools 9.15.6755, no PyTorch or PyG |
| `.venv-speckle` | Python 3.14.7, no PyTorch or PyG |

I resolved the existing GPU interpreter to `C:\Users\Chloe\PMI\PMI\.venv-gpu\Scripts\python.exe`. The interpreter ran CUDA matrix multiplication and returned the expected sum of 3,680. The test measured about 8.13 MiB of PyTorch-allocated memory at the moment of collection. Workloads of different size explain differences from the operator's 136.125 MiB test. `pip check` returned no broken requirements.

Driver support, a standalone toolkit and the wheel's bundled runtime are separate. The observed installed environment uses the wheel runtime on the existing driver. No packages were changed.

[Runtime inventory](gpu_environment.json) · [Dependency lock](requirements-gpu.lock.txt)
