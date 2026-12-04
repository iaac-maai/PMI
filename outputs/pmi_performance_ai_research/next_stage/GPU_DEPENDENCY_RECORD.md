# GPU dependency record

I resolved compatible public Windows wheels under the pre-existing Torch and NumPy constraints, reviewed the dry-run plan, then installed 18 new packages exclusively in `.venv-gpu`. The additions lock includes SHA-256 hashes for each exact wheel. It excludes Torch, and the installation used `--no-deps`. PyTorch remained 2.6.0+cu124. Its version file, module entry file and CUDA DLL SHA-256 values matched the pre-install audit, and every pre-existing package retained its previous version. `pip check` passed. The other three environments were not package targets.

```powershell
$gpu = '.\.venv-gpu\Scripts\python.exe'
& $gpu -m pip --isolated install --no-cache-dir --only-binary=:all: --no-deps --require-hashes --index-url https://pypi.org/simple -r outputs/pmi_performance_ai_research/next_stage/requirements-pyg-additions.lock.txt
& $gpu -m pip check
& $gpu -B outputs/pmi_performance_ai_research/next_stage/graphsage_smoke.py
```

This install sequence assumes the audited base CUDA environment already exists. The GPU full lock is the observed final version list. The independently validated PyG core package is 2.6.1. No optional compiled PyG extensions were installed. The CUDA smoke ran the actual Cambridge GraphSAGE with original, batched, graph normalization, batch normalization, no-edge, shuffled-edge and linear controls on generated data. The GPU interpreter is a local environment only. Its site-packages appear as untracked files under the current ignore rules. Do not stage them.

[PyG 2.6.1 distribution](https://pypi.org/project/torch-geometric/2.6.1/) · [PyG installation guide](https://pytorch-geometric.readthedocs.io/en/stable/install/installation.html) · [Installation receipt](pyg-install-receipt.json) · [Final lock](requirements-gpu.lock.txt) · [Smoke and binary evidence](graphsage_smoke.json)
