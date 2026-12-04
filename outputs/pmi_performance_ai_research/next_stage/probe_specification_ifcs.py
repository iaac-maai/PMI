"""Use read-only retained IFC specification samples as out-of-domain controls."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import time

from spatial import extract, features


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "data" / "raw" / "IFC4.x-specification-models-main" / "models"
CASES = (
    ("basic-geometric-shape/extruded-solid/extruded-solid.ifc", "unsupported_units"),
    ("tessellated-shape/slab-tessellated-unique-vertices/slab-tessellated-unique-vertices.ifc", "partial"),
    ("tessellated-shape/beam-curved-i-shape-tessellated/beam-curved-i-shape-tessellated.ifc", "partial"),
)


def main():
    rows = []
    for source, expected in CASES:
        raw = (SOURCE / source).read_bytes()
        times = []
        for _ in range(3):
            start = time.perf_counter()
            try:
                extracted = features(extract(raw))
            except ValueError as exc:
                if str(exc) != "fixture prototype supports metre units only":
                    raise
                status = "unsupported_units"
                extracted = {"coverage": status, "prediction": {"status": "unavailable", "value": None,
                                                                "reason": str(exc)}}
            else:
                status = extracted["coverage"]
                assert extracted["unsupported_elements"] > 0
            times.append((time.perf_counter() - start) * 1000)
            assert status == expected and extracted["prediction"]["value"] is None
        rows.append({"retained_path": str((SOURCE / source).relative_to(ROOT).as_posix()), "source_sha256": sha256(raw).hexdigest(),
                     "ifc_bytes": len(raw), "expected_status": expected, "observed": extracted, "median_ms": median(times)})
    (HERE / "specification_ifc_controls.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"{len(rows)} retained specification IFC coverage and availability controls passed")


if __name__ == "__main__":
    main()
