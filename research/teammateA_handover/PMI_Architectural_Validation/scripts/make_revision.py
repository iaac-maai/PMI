"""make_revision: Create a revision (V2_Columns, V3_Slab, V4_Beams) from V1 into 02_Revisions/

Log file: scripts/logs/make_revision.log
"""
import logging
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "scripts" / "logs" / "make_revision.log"
logging.basicConfig(filename=LOG, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")


def main():
    logging.info("start")
    raise NotImplementedError("TODO: Create a revision (V2_Columns, V3_Slab, V4_Beams) from V1 into 02_Revisions/")


if __name__ == "__main__":
    main()
