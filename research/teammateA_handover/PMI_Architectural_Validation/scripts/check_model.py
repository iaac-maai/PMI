"""check_model: Check model elements, levels and parameters; write evidence/

Log file: scripts/logs/check_model.log
"""
import logging
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "scripts" / "logs" / "check_model.log"
logging.basicConfig(filename=LOG, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")


def main():
    logging.info("start")
    raise NotImplementedError("TODO: Check model elements, levels and parameters; write evidence/")


if __name__ == "__main__":
    main()
