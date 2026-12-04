"""Shared tiny smoke-seed run for C01 tests (non-official; seed 999; families F1/F3 + F5/F7 only).

Built once per process into a temporary directory, never under outputs/. Two training epochs on one
base project per family: the numbers are meaningless and only exercise stage mechanics.
"""
import copy
import functools
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import pipeline as PL  # noqa: E402
import train as T  # noqa: E402

TMP = tempfile.mkdtemp(prefix="pmi_ai_c01_")


def tiny_cfg():
    cfg = copy.deepcopy(T.SMOKE)
    cfg.update(epochs=2, patience=1, seeds=[0, 1], boot_n=200)
    return cfg


@functools.lru_cache(maxsize=None)
def frozen_run() -> str:
    """Run select, final_fit and freeze once (in-process, unsupervised, smoke mode)."""
    os.environ.setdefault("PYTHONHASHSEED", "0")
    rd = PL.init_run("smoke", "frozen", TMP, tiny_cfg())
    for stage in ("select", "final_fit", "freeze"):
        PL.run_stage_unsupervised(rd, stage)
    return rd


def copy_run(name: str) -> str:
    dst = os.path.join(TMP, "runs", name)
    shutil.copytree(frozen_run(), dst)
    return dst
