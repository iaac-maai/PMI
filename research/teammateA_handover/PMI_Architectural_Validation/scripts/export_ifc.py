"""export_ifc: Export a version to IFC4 and IFC2X3 next to its .rvt

Log file: scripts/logs/export_ifc.log
"""
import logging
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "scripts" / "logs" / "export_ifc.log"
logging.basicConfig(filename=LOG, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")


def main():
    logging.info("start")
    raise NotImplementedError("TODO: Export a version to IFC4 and IFC2X3 next to its .rvt")


if __name__ == "__main__":
    main()
