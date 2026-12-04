"""Reproduce the relevant IFC4 pairs directly from the pinned teammate ZIP."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from native_compare import compare


HERE = Path(__file__).resolve().parent
ARCHIVE_SHA256 = "859c901fa81bf719ef3e772dd07d490a0ad4bfa09c512e8e84b967625c3cb15f"
MEMBER = "PMI_Defect_Reports_20261201/repro/data/"
PINS = {
    "BASE_V1.ifc": "843d8536c7023ff4973255a82bd04d8c3a72b097dd4283ee5c42694b89b9d54e",
    "K10.ifc": "c2d7806b0c07685f283470c9da38fabdb84d4862314f3b03bcfa4a0890b53469",
    "K4a.ifc": "0def911a95f90cf10536d2cc4d415b6452c35a0ebfdba3a4478ec2e78867cf20",
    "K4b.ifc": "87c73180203b55881cb47a58bb4343f0078aae31e5ff595d9a2d899981618aae",
    "K8.ifc": "a3027cd9cae8390f47d1621a99e74f70aee6edd5cfa2f961b5327def4053446b",
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--out", type=Path, default=HERE / "evidence/ahmed_ifc4_controls_final.json")
    args = parser.parse_args(argv)
    if not args.out.resolve().is_relative_to(HERE):
        raise ValueError("Evidence destination must stay in the isolated IFC candidate directory.")
    if sha256(args.archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Ahmed archive digest mismatch.")
    with ZipFile(args.archive) as source:
        payload = {name: source.read(MEMBER + name) for name in PINS}
    for name, value in payload.items():
        if sha256(value).hexdigest() != PINS[name]:
            raise ValueError(f"Ahmed fixture digest mismatch: {name}")
    output = []
    for before, after in (("BASE_V1.ifc", "K10.ifc"), ("K4a.ifc", "K4b.ifc"), ("BASE_V1.ifc", "K8.ifc")):
        report = compare(payload[before], payload[after], before, after)
        output.append({
            "pair": [before, after], "counts": report["counts"], "channel_counts": report["channel_counts"],
            "changes": {row["global_id"]: {
                "label": row["original_name"] or row["revised_name"], "category": row["category"],
                "channels": sorted(row["changes"]),
                "computed_net_m3": [(row[side + "_values"] or {}).get("geometry", {}).get("mesh_volume_m3")
                                    for side in ("original", "revised")],
            } for row in report["rows"] if row["category"] != "unchanged"},
        })
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump({"archive_sha256": ARCHIVE_SHA256, "member_pins": PINS, "cases": output}, handle, indent=2)
    print([(row["pair"], row["counts"]) for row in output])


if __name__ == "__main__":
    main()
