"""validate_ifc: validate the IFC exports of every model version.

For each IFC file it checks:
  1. The file opens and its schema matches the file name (_IFC4 / _IFC2X3).
  2. Schema validation with ifcopenshell.validate (errors are counted).
  3. GlobalIds are unique.
  4. Spatial structure: one IfcProject, IfcSite, IfcBuilding, and at least one
     IfcBuildingStorey; every structural element is contained in a storey.
  5. Element counts and volumes (from BaseQuantities) for columns, beams, slabs.

Then it compares:
  - IFC4 vs IFC2X3 of the same version (counts and volumes must agree).
  - Each revision vs the V1 baseline (deltas are reported, not failed).

Outputs:
  - <version folder>/evidence/<file stem>_validation.json  (one per IFC file)
  - 04_Documentation/IFC_Validation_Report.md               (summary of all)
  - scripts/logs/validate_ifc.log

Usage:
  python validate_ifc.py                 # all versions under the project root
  python validate_ifc.py path/a.ifc ...  # only the given files (no report)
  python validate_ifc.py --skip-schema   # faster: skip ifcopenshell.validate

Exit code is 1 when any check fails, so it can gate other scripts.
"""
import argparse
import json
import logging
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import ifcopenshell
import ifcopenshell.util.element as ue
import ifcopenshell.util.unit as uu
import ifcopenshell.validate

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "scripts" / "logs" / "validate_ifc.log"
REPORT = ROOT / "04_Documentation" / "IFC_Validation_Report.md"

VERSION_DIRS = {
    "V1": ROOT / "01_Baseline_V1",
    "V2_Columns": ROOT / "02_Revisions" / "V2_Columns",
    "V3_Slab": ROOT / "02_Revisions" / "V3_Slab",
    "V4_Beams": ROOT / "02_Revisions" / "V4_Beams",
}
STRUCTURAL = ["IfcColumn", "IfcBeam", "IfcSlab"]
COUNTED = STRUCTURAL + ["IfcWall", "IfcFooting", "IfcMember", "IfcBuildingStorey"]
VOLUME_KEYS = ["NetVolume", "GrossVolume", "Volume"]
VOLUME_TOL = 0.001  # m3, allowed IFC4 vs IFC2X3 difference per class

log = logging.getLogger("validate_ifc")


def setup_logging():
    LOG.parent.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = logging.FileHandler(LOG, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    log.setLevel(logging.INFO)
    log.handlers[:] = [fh, sh]


def expected_schema(path):
    name = path.stem.upper()
    if name.endswith("_IFC2X3"):
        return "IFC2X3"
    if name.endswith("_IFC4"):
        return "IFC4"
    return None


def element_volume(el, scale):
    """Volume in m3 from the element's quantity sets, or None."""
    qtos = ue.get_psets(el, qtos_only=True)
    for key in VOLUME_KEYS:
        for qto in qtos.values():
            val = qto.get(key)
            if isinstance(val, (int, float)):
                return val * scale
    return None


def volume_scale(f):
    try:
        return uu.calculate_unit_scale(f, "VOLUMEUNIT")
    except Exception:
        return uu.calculate_unit_scale(f) ** 3


def schema_errors(f):
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f, logger)
    return [s.get("message", str(s)) for s in logger.statements]


def validate_file(path, skip_schema=False):
    res = {"file": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
           "checks": {}, "counts": {}, "volumes_m3": {}, "missing_volume": {},
           "notes": []}
    checks = res["checks"]

    try:
        f = ifcopenshell.open(str(path))
    except Exception as e:
        checks["opens"] = False
        res["notes"].append(f"Cannot open: {e}")
        return res
    checks["opens"] = True

    res["schema"] = f.schema
    exp = expected_schema(path)
    checks["schema_matches_name"] = exp is None or f.schema.upper() == exp
    if exp is None:
        res["notes"].append("File name has no _IFC4/_IFC2X3 suffix; schema not checked.")

    if skip_schema:
        res["schema_errors"] = None
    else:
        errs = schema_errors(f)
        res["schema_errors"] = len(errs)
        res["schema_error_samples"] = errs[:20]
        checks["schema_valid"] = not errs

    gids = Counter(e.GlobalId for e in f.by_type("IfcRoot"))
    dupes = [g for g, n in gids.items() if n > 1]
    checks["unique_globalids"] = not dupes
    if dupes:
        res["notes"].append(f"{len(dupes)} duplicate GlobalIds, e.g. {dupes[:5]}")

    for cls in ["IfcProject", "IfcSite", "IfcBuilding"]:
        checks[f"one_{cls}"] = len(f.by_type(cls)) == 1
    checks["has_storeys"] = len(f.by_type("IfcBuildingStorey")) > 0

    uncontained = []
    scale = volume_scale(f)
    for cls in COUNTED:
        els = f.by_type(cls)
        res["counts"][cls] = len(els)
        if cls not in STRUCTURAL:
            continue
        total, missing = 0.0, 0
        for el in els:
            c = ue.get_container(el)
            if c is None or not c.is_a("IfcBuildingStorey"):
                uncontained.append(f"{cls} {el.GlobalId}")
            v = element_volume(el, scale)
            if v is None:
                missing += 1
            else:
                total += v
        res["volumes_m3"][cls] = round(total, 4)
        res["missing_volume"][cls] = missing
    checks["elements_in_storeys"] = not uncontained
    if uncontained:
        res["notes"].append(f"{len(uncontained)} elements not in a storey, e.g. {uncontained[:5]}")
    if any(res["missing_volume"].values()):
        res["notes"].append("Some elements have no volume quantity; export with "
                            "'Export base quantities' on.")

    res["passed"] = all(checks.values())
    return res


def compare(a, b, label):
    """Differences between two results; returns a list of strings."""
    diffs = []
    for cls in COUNTED:
        ca, cb = a["counts"].get(cls), b["counts"].get(cls)
        if ca != cb:
            diffs.append(f"{label}: {cls} count {ca} vs {cb}")
    for cls in STRUCTURAL:
        va, vb = a["volumes_m3"].get(cls), b["volumes_m3"].get(cls)
        if va is not None and vb is not None and abs(va - vb) > VOLUME_TOL:
            diffs.append(f"{label}: {cls} volume {va} vs {vb} m3")
    return diffs


def find_ifcs(folder):
    return sorted(p for p in folder.glob("*.ifc"))


def write_json(res, path):
    out = path.parent / "evidence" / f"{path.stem}_validation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    return out


def write_report(results, pair_diffs, rev_deltas):
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# IFC Validation Report", "",
             f"Generated {datetime.now():%Y-%m-%d %H:%M} by scripts/validate_ifc.py", "",
             "## Files", "",
             "| Version | File | Schema | Schema errors | Passed | Columns | Beams | Slabs |",
             "|---|---|---|---|---|---|---|---|"]
    for ver, items in results.items():
        if not items:
            lines.append(f"| {ver} | (no IFC files) | | | | | | |")
        for r in items:
            c = r["counts"]
            lines.append(
                f"| {ver} | {Path(r['file']).name} | {r.get('schema', '?')} | "
                f"{r.get('schema_errors', 'n/a')} | {'yes' if r.get('passed') else 'NO'} | "
                f"{c.get('IfcColumn', '')} | {c.get('IfcBeam', '')} | {c.get('IfcSlab', '')} |")
    lines += ["", "## Failed checks and notes", ""]
    any_notes = False
    for items in results.values():
        for r in items:
            failed = [k for k, v in r["checks"].items() if not v]
            if failed or r["notes"]:
                any_notes = True
                lines.append(f"- **{Path(r['file']).name}**: "
                             + "; ".join([f"failed {k}" for k in failed] + r["notes"]))
    if not any_notes:
        lines.append("None.")
    lines += ["", "## IFC4 vs IFC2X3 consistency", ""]
    lines += [f"- {d}" for d in pair_diffs] or ["All pairs agree."]
    lines += ["", "## Revisions vs V1 baseline (IFC4)", "",
              "| Version | Class | Count V1 | Count | Volume V1 (m3) | Volume (m3) |",
              "|---|---|---|---|---|---|"]
    lines += rev_deltas or ["| (no data) | | | | | |"]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def pick(items, schema):
    return next((r for r in items if r.get("schema", "").upper() == schema), None)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--skip-schema", action="store_true")
    args = ap.parse_args()
    setup_logging()
    log.info("start")

    if args.files:
        groups = {"(given)": [p.resolve() for p in args.files]}
    else:
        groups = {v: find_ifcs(d) for v, d in VERSION_DIRS.items()}

    ok = True
    results = {}
    for ver, paths in groups.items():
        results[ver] = []
        if not paths:
            log.warning("%s: no IFC files found", ver)
        for p in paths:
            log.info("%s: validating %s", ver, p.name)
            r = validate_file(p, args.skip_schema)
            results[ver].append(r)
            out = write_json(r, p)
            ok &= bool(r.get("passed"))
            log.info("%s: %s -> %s (%s)", ver, p.name,
                     "PASS" if r.get("passed") else "FAIL", out.relative_to(ROOT)
                     if out.is_relative_to(ROOT) else out)
            for n in r["notes"]:
                log.warning("  %s", n)

    if args.files:
        log.info("done (%s)", "PASS" if ok else "FAIL")
        return 0 if ok else 1

    pair_diffs = []
    for ver, items in results.items():
        a, b = pick(items, "IFC4"), pick(items, "IFC2X3")
        if a and b:
            pair_diffs += compare(a, b, ver)
        elif items:
            pair_diffs.append(f"{ver}: missing IFC4 or IFC2X3 file")
    ok &= not pair_diffs
    for d in pair_diffs:
        log.warning("%s", d)

    rev_deltas = []
    base = pick(results.get("V1", []), "IFC4")
    if base:
        for ver, items in results.items():
            r = pick(items, "IFC4")
            if ver == "V1" or not r:
                continue
            for cls in STRUCTURAL:
                rev_deltas.append(
                    f"| {ver} | {cls} | {base['counts'][cls]} | {r['counts'][cls]} | "
                    f"{base['volumes_m3'][cls]} | {r['volumes_m3'][cls]} |")

    write_report(results, pair_diffs, rev_deltas)
    log.info("report: %s", REPORT.relative_to(ROOT))
    log.info("done (%s)", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
