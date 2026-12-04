"""Lead helper: run the full pipeline on IFC files and print what was generated (no output files)."""
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from engine.generator import generate_from_ifc  # noqa: E402

for path in sys.argv[1:]:
    t0 = time.time()
    try:
        r = generate_from_ifc(path)
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        print("FAILED", path, type(exc).__name__, exc)
        continue
    d = r["data"]
    print("=====", Path(path).name, f"{time.time() - t0:.1f}s", d["binding"]["model_sha256"][:10])
    print(" elements", len(d["elements"]), "unsupported", len(d["unsupported"]), "foundation", d["foundation_present"], "meshes", len(r["meshes"]))
    print(" phases:", [p["name"] for p in d["phases"]])
    print(" wbs nodes", len(d["wbs"]["nodes"]), "activities", len(d["activities"]), "edges", len(d["dependencies"]["edges"]),
          "layers", len(d["sequence"]["layers"]), "unresolved", len(d["unresolved_relationships"]))
    print(" checks", json.dumps(d["dependencies"].get("checks"))[:300])
