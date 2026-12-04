"""CLI worker: print the Stage 1 understanding JSON to stdout.

Usage: python -I -B engine/understand_worker.py <ifc> [--name N]
Output is canonical (sorted keys, no timestamps, no absolute paths).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ifc_understanding import understand  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("ifc")
    ap.add_argument("--name", default=None)
    ns = ap.parse_args(argv)
    result = understand(ns.ifc, ns.name)
    sys.stdout.write(json.dumps(result, sort_keys=True, separators=(",", ":"), ensure_ascii=True))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
