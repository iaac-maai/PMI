"""build_v1: Build the baseline frame model -> 01_Baseline_V1/PMI_Frame_V1.rvt

Log file: scripts/logs/build_v1.log
"""
import logging
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "scripts" / "logs" / "build_v1.log"
logging.basicConfig(filename=LOG, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")


def main():
    logging.info("start")
    raise NotImplementedError("TODO: Build the baseline frame model -> 01_Baseline_V1/PMI_Frame_V1.rvt")


if __name__ == "__main__":
    main()
