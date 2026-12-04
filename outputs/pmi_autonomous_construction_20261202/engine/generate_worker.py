"""Subprocess entry point: python -I -B generate_worker.py <ifc> --name N [--binding path.json] -> JSON on stdout.
Exit 0 ok, 2 rejected model (JSON {"error":...}). The server runs this with a timeout so a bad model cannot hang the service."""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from engine.generator import canonical, generate_from_ifc  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ifc")
    parser.add_argument("--name")
    parser.add_argument("--binding")
    args = parser.parse_args()
    binding = json.loads(Path(args.binding).read_text(encoding="utf-8")) if args.binding else None
    try:
        result = generate_from_ifc(args.ifc, args.name, binding)
    except Exception as exc:  # noqa: BLE001  (report, never crash the service)
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}))
        return 2
    sys.stdout.write(canonical(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
