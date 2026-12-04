# Reproduce the GPU environment

The existing `.venv-gpu` is usable and should be reused. `requirements-gpu.lock.txt` records all installed versions observed in that interpreter. It is a version lock for this Windows x64 CPython 3.12 environment. It does not claim cryptographic wheel pinning.

From the repository root, collect and confirm the observed environment.

```powershell
$gpu = '.\.venv-gpu\Scripts\python.exe'
& $gpu --version
& $gpu -m pip check
nvidia-smi --query-gpu=name,driver_version,memory.total,compute_cap --format=csv
& $gpu -B -c "import torch,numpy; a=torch.arange(16,device='cuda',dtype=torch.float32).reshape(4,4); y=a@a.T; torch.cuda.synchronize(); assert y.sum().item()==3680; print(torch.__version__,torch.version.cuda,torch.backends.cudnn.version(),numpy.__version__,y.device)"
```

A matching Windows CPython 3.12 wheel exists for PyTorch 2.6.0+cu124. NVIDIA's Windows CUDA 12.4 GA driver threshold is 551.61 and the observed driver is 555.97. Current `.venv-gpu` execution confirmed that combination. [PyTorch CUDA wheel index](https://download.pytorch.org/whl/cu124/torch/) · [NVIDIA CUDA 12.4 release notes](https://docs.nvidia.com/cuda/archive/12.4.0/cuda-toolkit-release-notes/index.html)

PyG has a Python-only 2.6.1 wheel. The matching official optional-op index lists Windows CPython 3.12 binaries for `torch_scatter==2.1.2+pt26cu124` and `torch_sparse==0.6.18+pt26cu124`. The prototype uses PyTorch only; those packages are optional and have not been imported or installed in `.venv-gpu`. If a future run needs the PyG adapter, first approve a resolved, reviewed dependency set. Run `pip check`, import the installed versions and execute a CUDA graph smoke test before interpreting results. [PyG installation guide](https://pytorch-geometric.readthedocs.io/en/stable/install/installation.html) · [PyG 2.6.1 distribution](https://pypi.org/project/torch-geometric/2.6.1/) · [PyG matching Windows wheels](https://data.pyg.org/whl/torch-2.6.0+cu124.html)

If recovery is ever approved, use the Python 3.12.14 interpreter already available from the planning environment as the bootstrap; use the full interpreter path in PowerShell. Install the non-PyTorch entries from the reviewed lock separately from `torch==2.6.0+cu124`, whose index is `https://download.pytorch.org/whl/cu124`. The installed website, planning and Speckle environments remain separate. Use the existing CPU website interpreter for IfcOpenShell profiling. For a CPU/CUDA comparison, use the same GPU interpreter in both hardware modes.
