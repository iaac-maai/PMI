"""build_workbooks: Build the quantity workbooks in 03_Reference_Quantities/

Log file: scripts/logs/build_workbooks.log
"""
import logging
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "scripts" / "logs" / "build_workbooks.log"
logging.basicConfig(filename=LOG, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")


def main():
    logging.info("start")
    raise NotImplementedError("TODO: Build the quantity workbooks in 03_Reference_Quantities/")


if __name__ == "__main__":
    main()
