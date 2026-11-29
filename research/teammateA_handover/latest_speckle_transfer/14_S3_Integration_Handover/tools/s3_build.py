"""S3 integration handover builder (read-only with respect to S1, S2 and A1-A6.1).

    <venv>/python -I -B tools/s3_build.py copy            # byte-exact copy of S1/S2/A6 sources + hash verification
    <venv>/python -I -B tools/s3_build.py analyze         # IFC register, identity crosswalk, quantity reconciliation
    <venv>/python -I -B tools/s3_build.py reproduce-ifc --workdir <empty scratch dir>
    <venv>/python -I -B tools/s3_build.py manifest        # SHA-256 manifest of the package
    <venv>/python -I -B tools/s3_build.py package         # ZIP + verification against the manifest

Run from 14_S3_Integration_Handover/. The originals in ../12_S1_*, ../13_S2_* and ../10_A6_* are only read.
Nothing here calls the PMI scheduler, the Speckle API or writes to the Speckle project.
"""
import csv
import hashlib
import json
import shutil
import subprocess
import sys
import uuid
import zipfile
from pathlib import Path

S3 = Path(__file__).resolve().parent.parent
ROOT = S3.parent                                  # PMI_Architectural_Validation/
SRC = S3 / "source"
EVID = S3 / "evidence"
TRANSFER = S3 / "_transfer"
ZIP_NAME = "PMI_S3_Integration_Handover_20261129.zip"
VERSIONS = {"V1": "dc8f18a010", "V2": "42e005c4d4"}
PROJECT, MODEL, SERVER = "ee5d87be2f", "a23d927f70", "https://app.speckle.systems"
IDS = ["B01", "B02", "B03", "B04", "C01", "C02", "C03", "C04", "S01"]

# Byte-exact copies. Directory entries copy the whole tree minus EXCLUDED names/suffixes.
SOURCES = ["12_S1_Speckle_Interoperability", "13_S2_Interactive_Demo",
           "10_A6_Integration_Adapter_Design/adapter/a6_adapter.py"]
EXCLUDED_DIRS = {"__pycache__", ".pytest_cache", ".venv", "venv", ".venv-speckle", ".git", "node_modules"}
EXCLUDED_SUFFIXES = {".pyc", ".rhl", ".tmp", ".bak", ".lock"}
EXCLUDED_NAMES = {".env", "credentials.json"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def excluded(rel):
    parts = Path(rel).parts
    name = parts[-1]
    return (any(p in EXCLUDED_DIRS for p in parts) or Path(name).suffix.lower() in EXCLUDED_SUFFIXES
            or name in EXCLUDED_NAMES or name.startswith("~$") or name.startswith(".env"))


def source_files():
    for entry in SOURCES:
        p = ROOT / entry
        files = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file())
        for f in files:
            rel = f.relative_to(ROOT).as_posix()
            yield rel, f, excluded(rel)


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


# ---------------------------------------------------------------- copy
def cmd_copy():
    log, skipped = [], []
    for rel, f, skip in source_files():
        if skip:
            skipped.append(rel)
            continue
        dst = SRC / rel
        src_hash = sha(f)
        if dst.exists() and sha(dst) != src_hash:
            raise SystemExit(f"REFUSED: {dst} exists with different content; not overwriting.")
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copy2(f, dst)            # copies bytes, mtime and the read-only attribute
        dst_hash = sha(dst)
        log.append({"path": rel, "size_bytes": f.stat().st_size, "sha256_original": src_hash,
                    "sha256_copy": dst_hash, "match": src_hash == dst_hash,
                    "read_only_original": not (f.stat().st_mode & 0o200),
                    "read_only_copy": not (dst.stat().st_mode & 0o200)})
    bad = [r for r in log if not r["match"] or r["read_only_original"] != r["read_only_copy"]]
    write_json(EVID / "S3_Source_Copy_Verification.json", {
        "description": "Byte-exact copies of validated S1/S2 deliverables and the A6 adapter referenced by the S1 A6 "
                       "assessment. Originals were only read.",
        "files_copied": len(log), "files_matching": sum(r["match"] for r in log), "mismatches": bad,
        "excluded_from_copy": skipped, "files": log})
    print(f"copied {len(log)} files, {len(bad)} mismatches, {len(skipped)} excluded")
    if bad:
        raise SystemExit(1)


# ---------------------------------------------------------------- analyze
def s1(*parts):
    return SRC / "12_S1_Speckle_Interoperability" / Path(*parts)


def rows(path):
    with Path(path).open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def ifc_record(label, path):
    import ifcopenshell
    import ifcopenshell.geom
    import ifcopenshell.guid
    import ifcopenshell.util.element as uel
    import ifcopenshell.util.shape
    import ifcopenshell.validate

    f = ifcopenshell.open(str(path))
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f, logger)
    express = {"run": False}
    try:
        lg2 = ifcopenshell.validate.json_logger()
        ifcopenshell.validate.validate(f, lg2, express_rules=True)
        express = {"run": True, "issues": len(lg2.statements),
                   "statements": [str(s.get("message", s))[:300] for s in lg2.statements][:20]}
    except Exception as exc:  # report, never hide
        express = {"run": False, "reason": f"{type(exc).__name__}: {str(exc)[:200]}"}
    ua = f.by_type("IfcProject")[0].UnitsInContext
    units = [{"unit_type": u.UnitType, "prefix": getattr(u, "Prefix", None), "name": getattr(u, "Name", None)}
             for u in ua.Units]
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    elements, storeys = [], {}
    for s in f.by_type("IfcBuildingStorey"):
        storeys[s.Name] = {"global_id": s.GlobalId, "elevation_m": s.Elevation}
    for el in sorted(f.by_type("IfcElement"), key=lambda e: e.Tag or e.Name):
        psets = uel.get_psets(el, psets_only=True)
        qtos = uel.get_psets(el, qtos_only=True)
        for d in (*psets.values(), *qtos.values()):
            d.pop("id", None)
        cont = el.ContainedInStructure
        mats = [m.RelatingMaterial for m in el.HasAssociations if m.is_a("IfcRelAssociatesMaterial")]
        shape = ifcopenshell.geom.create_shape(settings, el)
        v = shape.geometry.verts
        bbox = [[round(min(v[i::3]), 9) for i in range(3)], [round(max(v[i::3]), 9) for i in range(3)]]
        src = psets.get("PMI_Speckle_Source", {})
        app_id = src.get("SpeckleApplicationId")
        derived = ifcopenshell.guid.compress(uuid.UUID(app_id).hex) if app_id else None
        reps = el.Representation.Representations if el.Representation else ()
        elements.append({
            "pmi_element_id": el.Tag, "name": el.Name, "ifc_class": el.is_a(), "global_id": el.GlobalId,
            "predefined_type": getattr(el, "PredefinedType", None),
            "global_id_equals_compress_of_application_id": derived == el.GlobalId,
            "spatial_container": {"class": cont[0].RelatingStructure.is_a(), "name": cont[0].RelatingStructure.Name,
                                  "global_id": cont[0].RelatingStructure.GlobalId} if len(cont) == 1 else None,
            "containment_relations": len(cont),
            "materials": [{"entity": m.is_a(), "name": getattr(m, "Name", None),
                           "category": getattr(m, "Category", None)} for m in mats],
            "representation": [{"identifier": r.RepresentationIdentifier, "type": r.RepresentationType,
                                "items": [i.is_a() for i in r.Items]} for r in reps],
            "world_bbox_m": bbox,
            "ifcopenshell_geometry_volume_m3": ifcopenshell.util.shape.get_volume(shape.geometry),
            "property_sets": psets, "quantity_sets": qtos})
    spatial = {c: [{"name": e.Name, "global_id": e.GlobalId} for e in f.by_type(c)]
               for c in ("IfcProject", "IfcSite", "IfcBuilding", "IfcBuildingStorey")}
    ids = [e.GlobalId for e in f.by_type("IfcRoot")]
    return {
        "version_label": label, "file": path.name,
        "package_path": path.relative_to(S3).as_posix(), "sha256": sha(path), "size_bytes": path.stat().st_size,
        "schema": f.schema, "header": {"file_name": f.header.file_name.name,
                                       "time_stamp": f.header.file_name.time_stamp,
                                       "description": list(f.header.file_description.description)},
        "units": units, "spatial_structure": spatial,
        "storeys": storeys,
        "element_count": len(elements),
        "entity_classes": sorted({e["ifc_class"] for e in elements}),
        "class_counts": {c: sum(e["ifc_class"] == c for e in elements) for c in sorted({e["ifc_class"] for e in elements})},
        "all_root_global_ids_unique": len(ids) == len(set(ids)), "ifcroot_count": len(ids),
        "schema_validation": {"tool": f"ifcopenshell.validate {ifcopenshell.version}", "errors": len(logger.statements),
                              "express_rules": express},
        "speckle_source": {"server": SERVER, "project_id": PROJECT, "model_id": MODEL, "version_id": VERSIONS[label]},
        "global_id_methodology": (
            "Element GlobalIds are DERIVED: ifcopenshell.guid.compress(UUID(speckle application_id).hex), where "
            "application_id = Rhino object GUID. They are not source IFC GlobalIds (the Rhino/Speckle source has none). "
            "Non-element IfcRoot GlobalIds are uuid5(namespace 6f1d2c1e-1a7b-5c3d-9e8f-0a1b2c3d4e5f, "
            "'S1|<version>|<class>|<entity id>'), so project/site/building/storey/relationship GlobalIds DIFFER between V1 and V2."),
        "elements": elements}


def cmd_analyze():
    reg = {}
    for label in VERSIONS:
        reg[label] = ifc_record(label, s1("ifc_prototype", f"S1_{label}_prototype_IFC4.ifc"))
    audit = json.loads(s1("ifc_prototype", "S1_IFC_Prototype_Audit.json").read_text(encoding="utf-8"))
    checks = {}
    for label, r in reg.items():
        a = audit[label]
        checks[label] = {
            "sha256_equals_original_audit": r["sha256"] == a["sha256"],
            "element_count_equals_audit": r["element_count"] == a["elements"],
            "classes_equal_audit": r["entity_classes"] == a["classes"],
            "global_ids_equal_audit": {e["pmi_element_id"]: e["global_id"] for e in r["elements"]} == a["global_ids"],
            "schema_errors_equal_audit": r["schema_validation"]["errors"] == a["schema_errors"],
            "all_element_global_ids_derived_from_application_id": all(
                e["global_id_equals_compress_of_application_id"] for e in r["elements"]),
            "every_element_contained_in_one_storey": all(e["containment_relations"] == 1 for e in r["elements"]),
            "pset_speckle_version_matches": all(
                e["property_sets"]["PMI_Speckle_Source"]["SpeckleVersionId"] == VERSIONS[label] for e in r["elements"]),
        }
    g1 = {e["pmi_element_id"]: e["global_id"] for e in reg["V1"]["elements"]}
    g2 = {e["pmi_element_id"]: e["global_id"] for e in reg["V2"]["elements"]}
    st1 = {k: v["global_id"] for k, v in reg["V1"]["storeys"].items()}
    st2 = {k: v["global_id"] for k, v in reg["V2"]["storeys"].items()}
    write_json(S3 / "S3_IFC_Prototype_Register.json", {
        "status": "HYPOTHETICAL_PROTOTYPE — not canonical, not engineering-approved, never passed to the scheduler",
        "accepted_files_regenerated_in_place": False,
        "original_validation_report": "source/12_S1_Speckle_Interoperability/ifc_prototype/S1_IFC_Prototype_Audit.json",
        "conversion_script": "source/12_S1_Speckle_Interoperability/scripts/s1_ifc_prototype.py",
        "conversion_environment": "CPython 3.12.14, ifcopenshell 0.9.0.post1, specklepy 2026.9.3 (see source/12_S1_Speckle_Interoperability/audit/requirements-lock.txt)",
        "consistency_with_original_audit": checks,
        "element_global_ids_stable_v1_v2": g1 == g2,
        "storey_global_ids_stable_v1_v2": st1 == st2,
        "versions": reg})

    # ---- identity crosswalk (18 rows)
    cw = {r["pmi_element_id"]: r for r in rows(s1("handover", "S1_Element_Identity_Crosswalk.csv"))}
    norm = {lab: {e["pmi_element_id"]: e for e in json.loads(
        s1("normalized", f"S1_PMI_Normalized_{vid}.json").read_text(encoding="utf-8"))["elements"]}
        for lab, vid in VERSIONS.items()}
    ifc = {lab: {e["pmi_element_id"]: e for e in reg[lab]["elements"]} for lab in VERSIONS}
    out = []
    for pid in IDS:
        c = cw[pid]
        for lab, vid in VERSIONS.items():
            n, i = norm[lab][pid], ifc[lab][pid]
            out.append({
                "pmi_element_id": pid, "version_label": lab,
                "speckle_server": SERVER, "speckle_project_id": PROJECT, "speckle_model_id": MODEL,
                "speckle_version_id": vid, "speckle_referenced_object": f"bundle.{PROJECT}.{MODEL}.{vid}",
                "rhino_object_guid": c[f"{lab}_rhino_object_guid"],
                "speckle_application_id": c[f"{lab}_speckle_application_id"],
                "speckle_element_id": "NOT_AVAILABLE (2026.9 bundle objects carry no separate object id; application_id is the only object identity)",
                "speckle_version_specific_reference": c[f"{lab}_speckle_reference"],
                "embedded_3dm_object_id": c[f"{lab}_embedded_3dm_object_id"],
                "ifc_global_id": i["global_id"], "ifc_entity_class": i["ifc_class"],
                "ifc_spatial_container": i["spatial_container"]["name"],
                "structural_class": n["structural_class"], "storey": n["storey"], "section": n["section"],
                "viewer_selectable_object_id": "UNVERIFIED",
                "viewer_identity_note": ("Not manually verified in the official Speckle viewer. Speckle docs state bundle "
                                         "object identity in the viewer is applicationId; expected = speckle_application_id, UNVERIFIED."),
                "provenance_pmi_element_id": "CUSTOM_METADATA (Rhino user text PMI_ID) = object name",
                "provenance_rhino_object_guid": "SOURCE (Rhino document object id)",
                "provenance_speckle_application_id": "SOURCE (Speckle Rhino connector sets application_id = Rhino GUID)",
                "provenance_ifc_global_id": "DERIVED (ifcopenshell.guid.compress of application_id) in the S1 IFC4 prototype only",
                "provenance_embedded_3dm_object_id": "REGENERATED by the connector on every publish; never an identity",
                "verification_pmi_rhino_speckle": "VERIFIED (S1 retrieval by explicit version id; S1 tests)",
                "verification_ifc_global_id": "VERIFIED (re-read from IFC file; equals compress(application_id))",
                "verification_viewer": "UNVERIFIED",
                "stable_pmi_element_id_v1_v2": c["pmi_id_stable"], "stable_rhino_guid_v1_v2": c["rhino_guid_stable"],
                "stable_application_id_v1_v2": c["application_id_stable"],
                "stable_ifc_global_id_v1_v2": str(ifc["V1"][pid]["global_id"] == ifc["V2"][pid]["global_id"]),
                "stable_embedded_3dm_object_id_v1_v2": c["embedded_3dm_object_id_stable"],
                "stable_version_specific_reference_v1_v2": c["speckle_reference_stable"],
                "identifier_category_stable_source": "pmi_element_id; rhino_object_guid; speckle_application_id",
                "identifier_category_derived": "ifc_global_id",
                "identifier_category_regenerated": "embedded_3dm_object_id",
                "identifier_category_version_scoped": "speckle_version_id; speckle_version_specific_reference",
            })
    write_csv(S3 / "S3_Identity_Crosswalk.csv", out)
    write_json(S3 / "S3_Identity_Crosswalk.json", {
        "description": "Identity crosswalk for the nine-element S1 model across V1 and V2.",
        "stable_source_identifiers": ["pmi_element_id", "rhino_object_guid", "speckle_application_id"],
        "derived_identifiers": ["ifc_global_id (S1 IFC4 prototype only)"],
        "regenerated_identifiers": ["embedded_3dm_object_id"],
        "version_scoped_identifiers": ["speckle_version_id", "speckle_version_specific_reference"],
        "not_available": ["speckle_element_id (bundle format)"],
        "unverified": ["viewer_selectable_object_id"],
        "rows": out})

    # ---- quantity reconciliation
    rq = {(r["version"], r["pmi_element_id"]): r for r in rows(s1("handover", "S1_Quantity_Reconciliation.csv"))}
    refreg = rows(s1("reference", "S1_Reference_Quantity_Register.csv"))
    qrows = []
    tol = 1e-6
    for lab in VERSIONS:
        tot = {k: 0.0 for k in ("ifc_qto", "ifc_geom", "ifc_net")}
        for pid in IDS:
            q, e = rq[(lab, pid)], ifc[lab][pid]
            qto = next(iter(e["quantity_sets"].values()))["GrossVolume"]
            net = e["property_sets"]["PMI_Quantities_Hypothetical"]["NetVolumeHypothetical"]
            geom = e["ifcopenshell_geometry_volume_m3"]
            tot["ifc_qto"] += qto; tot["ifc_geom"] += geom; tot["ifc_net"] += net
            ref_g, ref_n = float(q["reference_gross_m3"]), float(q["reference_net_m3"])
            ok = all(abs(a - b) <= tol for a, b in ((qto, ref_g), (geom, ref_g), (net, ref_n)))
            qrows.append(_qrow(lab, pid, q, qto, geom, net, ok))
        q = rq[(lab, "TOTAL")]
        ref_g, ref_n = float(q["reference_gross_m3"]), float(q["reference_net_m3"])
        ok = all(abs(a - b) <= tol for a, b in ((tot["ifc_qto"], ref_g), (tot["ifc_geom"], ref_g), (tot["ifc_net"], ref_n)))
        qrows.append(_qrow(lab, "TOTAL", q, tot["ifc_qto"], tot["ifc_geom"], tot["ifc_net"], ok))
    write_csv(S3 / "S3_Quantity_Reconciliation.csv", qrows)
    print(json.dumps({"checks": checks, "globalid_stable": g1 == g2, "storey_gid_stable": st1 == st2,
                      "quantity_status": sorted({r["status"] for r in qrows}),
                      "express": {l: reg[l]["schema_validation"]["express_rules"].get("issues",
                                  reg[l]["schema_validation"]["express_rules"].get("reason")) for l in reg},
                      "reference_register_rows": len(refreg)}, indent=1))


def _qrow(lab, pid, q, qto, geom, net, ok):
    return {
        "version": lab, "speckle_version_id": VERSIONS[lab], "pmi_element_id": pid,
        "reference_gross_m3__REFERENCE_ANALYTIC_FROM_AUTHORED_DIMENSIONS": q["reference_gross_m3"],
        "rhino_brep_gross_m3__DERIVED_BY_RHINO_FROM_AUTHORED_SOLID": q["rhino_authored_gross_m3"],
        "speckle_connector_gross_m3__CONNECTOR_COMPUTED": q["speckle_connector_gross_m3"],
        "speckle_display_mesh_m3__DERIVED_BY_PMI_AUDIT": q["speckle_display_mesh_m3"],
        "speckle_net_m3__DERIVED_BY_PMI_HYPOTHETICAL_RULE": q["speckle_derived_net_m3"],
        "reference_net_m3__REFERENCE_ANALYTIC_HYPOTHETICAL_RULE": q["reference_net_m3"],
        "ifc_qto_gross_volume_m3__CONNECTOR_VALUE_TRANSCRIBED_BY_PMI_SCRIPT": round(qto, 9),
        "ifc_geometry_volume_m3__DERIVED_BY_IFCOPENSHELL_REMEASUREMENT": round(geom, 9),
        "ifc_pset_net_volume_hypothetical_m3__DERIVED_BY_PMI_HYPOTHETICAL_RULE": round(net, 9),
        "nandini_gross_m3__INDEPENDENT_USDZ_CHECK_TOTALS_ONLY": q["nandini_gross_m3"],
        "nandini_net_m3__INDEPENDENT_USDZ_CHECK_TOTALS_ONLY": q["nandini_net_m3"],
        "authored_quantity_takeoff": "NOT_APPLICABLE (Rhino has no authored quantity takeoff)",
        "tolerance_m3": 1e-6, "s1_status": q["status"],
        "status": "RECONCILED" if ok and q["status"] == "RECONCILED" else "NOT_RECONCILED",
        "net_convention": "HYPOTHETICAL SLAB > COLUMN > BEAM (not engineering-approved)"}


# ---------------------------------------------------------------- static predicates (Agent 1 milestone @72d1f5d)
# Re-statement of the qualification predicates in research/implementation/speckle_milestone/engineering.py and
# pmi_core/construction/classification.py, evaluated on the S1 prototypes. Agent 1 code is NOT imported or executed.
CR05 = r"\bihw\b|in het werk|in[- ]situ|cast[- ]in[- ]place|现场浇注|ter plaatse"
CR06 = r"beton|concrete|hormig|混凝土|砼|\bC\d{2}/\d{2}\b|\bHA-\d"


def cmd_predicates():
    import itertools
    import re
    reg = json.loads((S3 / "S3_IFC_Prototype_Register.json").read_text(encoding="utf-8"))["versions"]
    out = {"agent1_commit": "72d1f5d6c34cba46d261a9eb924f402a46156057",
           "method": "Static re-statement of Agent 1 predicates; Agent 1 code not executed.", "versions": {}}
    for lab, r in reg.items():
        els = r["elements"]
        mats = sorted({m["name"] for e in els for m in e["materials"]})
        material_rule = {m: ("CR05 cast_in_place_concrete -> scope candidate" if re.search(CR05, m, re.I)
                             else "CR06 concrete_method_unstated -> scope classification_only (no package)"
                             if re.search(CR06, m, re.I) else "other") for m in mats}
        overlaps = []
        for a, b in itertools.combinations(els, 2):
            d = [min(a["world_bbox_m"][1][i], b["world_bbox_m"][1][i]) - max(a["world_bbox_m"][0][i], b["world_bbox_m"][0][i])
                 for i in range(3)]
            if all(x > 1e-8 for x in d):
                overlaps.append({"pair": f"{a['pmi_element_id']}-{b['pmi_element_id']}",
                                 "overlap_volume_m3": round(d[0] * d[1] * d[2], 9)})
        net_names = [q for e in els for qs in e["quantity_sets"].values() for q in qs if q.lower() == "netvolume"]
        preds = [
            ("P01", "engineering.py:64", "schema == IFC4", r["schema"] == "IFC4", r["schema"]),
            ("P02", "engineering.py:64", "exactly one IfcBuildingStorey", len(r["storeys"]) == 1, sorted(r["storeys"])),
            ("P03", "engineering.py:68-70", "only IfcColumn/IfcBeam/IfcSlab and unique GlobalIds",
             set(r["entity_classes"]) <= {"IfcColumn", "IfcBeam", "IfcSlab"} and r["all_root_global_ids_unique"], r["class_counts"]),
            ("P04", "engineering.py:68", "manifest elements keyed by exactly these GlobalIds",
             None, "NOT_EVALUABLE: no manifest for the 9-element model exists (Nandini/Agent 1)"),
            ("P05", "engineering.py:71-74", "every element contained in exactly one IfcBuildingStorey",
             all(e["containment_relations"] == 1 and e["spatial_container"]["class"] == "IfcBuildingStorey" for e in els), "9/9"),
            ("P06", "classification.py:11-13,72; construction/engine.py:142", "material classifies as CR05 cast_in_place_concrete",
             all("CR05" in v for v in material_rule.values()), material_rule),
            ("P07", "engineering.py:113-116", "authored NetVolume (if any) equals represented body volume",
             not net_names, "no Qto NetVolume authored (GrossVolume only; net value is in custom pset PMI_Quantities_Hypothetical, not read as a quantity)"),
            ("P08", "engineering.py:193-195", "no positive bounding-box overlap between any two elements",
             not overlaps, {"overlapping_pairs": len(overlaps), "pairs": overlaps}),
            ("P09", "engineering.py:154", "concrete_specification == HA-25/P/20/XC2",
             None, "NOT_EVALUABLE from IFC: manifest value. Model designation is C30/37; any HA-25 choice is a declared hypothetical (Nandini), not derived from C30/37"),
            ("P10", "application.py:15-16,44", "source IFC SHA-256 registered in application.py",
             False, "application.py hard-codes speckle_frame.ifc d06a3a78...; S1 hashes are not registered (Agent 1 change)"),
            ("P11", "speckle_identity.py:114-136", "Speckle version exposes IFC GUID / IFC Attributes.GlobalId properties",
             False, "S1 versions are Rhino-published bundles without IFC GUID properties; identity join must use application_id -> derived GlobalId (S3 crosswalk)"),
        ]
        out["versions"][lab] = {"file": r["file"], "sha256": r["sha256"], "predicates": [
            {"id": i, "source": s, "predicate": p, "result": "PASS" if ok is True else "FAIL" if ok is False else "NOT_EVALUABLE",
             "evidence": ev} for i, s, p, ok, ev in preds]}
    write_json(EVID / "S3_Static_Qualification_Predicates.json", out)
    for lab, v in out["versions"].items():
        print(lab, [(p["id"], p["result"]) for p in v["predicates"]],
              sum(o["overlap_volume_m3"] for o in v["predicates"][7]["evidence"]["pairs"]))


# ---------------------------------------------------------------- reproduce IFC in scratch
def cmd_reproduce(workdir):
    work = Path(workdir).resolve()
    if work.exists() and any(work.iterdir()):
        raise SystemExit("workdir must be empty or absent")
    work.mkdir(parents=True, exist_ok=True)
    dst = work / "12_S1_Speckle_Interoperability"
    shutil.copytree(s1(), dst, ignore=shutil.ignore_patterns("__pycache__"))
    accepted = {lab: sha(s1("ifc_prototype", f"S1_{lab}_prototype_IFC4.ifc")) for lab in VERSIONS}
    accepted_audit = json.loads(s1("ifc_prototype", "S1_IFC_Prototype_Audit.json").read_text(encoding="utf-8"))
    proc = subprocess.run([sys.executable, "-I", "-B", str(dst / "scripts" / "s1_ifc_prototype.py")],
                          capture_output=True, text=True, cwd=str(dst))
    rebuilt = {lab: sha(dst / "ifc_prototype" / f"S1_{lab}_prototype_IFC4.ifc") for lab in VERSIONS}
    rebuilt_audit = json.loads((dst / "ifc_prototype" / "S1_IFC_Prototype_Audit.json").read_text(encoding="utf-8"))
    result = {
        "description": "S1 IFC4 conversion re-run on a scratch copy of S1 (accepted prototypes not regenerated in place).",
        "interpreter": sys.executable.replace(str(Path.home()), "~"), "python": sys.version.split()[0],
        "returncode": proc.returncode, "stderr_tail": proc.stderr[-1500:],
        "accepted_sha256": accepted, "rebuilt_sha256": rebuilt,
        "byte_identical": {lab: accepted[lab] == rebuilt[lab] for lab in VERSIONS},
        "audit_json_identical": accepted_audit == rebuilt_audit,
        "rebuilt_audit": rebuilt_audit}
    write_json(EVID / "S3_IFC_Reproduction_Check.json", result)
    print(json.dumps({k: result[k] for k in ("returncode", "byte_identical", "audit_json_identical")}))


# ---------------------------------------------------------------- manifest + package
MANIFEST = "S3_SHA256_Manifest.json"
SUMS = "SHA256SUMS.txt"


def package_files():
    for p in sorted(S3.rglob("*")):
        rel = p.relative_to(S3).as_posix()
        if p.is_file() and not rel.startswith("_transfer/") and rel not in (MANIFEST, SUMS) and not excluded(rel):
            yield rel, p


def cmd_manifest():
    files = [{"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p),
              **({"read_only": True} if not (p.stat().st_mode & 0o200) else {})} for rel, p in package_files()]
    write_json(S3 / MANIFEST, {"package": "14_S3_Integration_Handover", "generated_by": "tools/s3_build.py manifest",
                               "file_count": len(files), "excludes": [MANIFEST, SUMS, "_transfer/"], "files": files})
    (S3 / SUMS).write_text("".join(f"{f['sha256']}  {f['path']}\n" for f in files), encoding="utf-8")
    print(f"manifest: {len(files)} files")


def cmd_package():
    TRANSFER.mkdir(exist_ok=True)
    z = TRANSFER / ZIP_NAME
    if z.exists():
        z.unlink()
    members = [(rel, p) for rel, p in package_files()] + [(MANIFEST, S3 / MANIFEST), (SUMS, S3 / SUMS)]
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel, p in sorted(members):
            info = zipfile.ZipInfo(f"14_S3_Integration_Handover/{rel}", date_time=(2026, 11, 29, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3                                   # Unix mode bits are honoured by tar/unzip
            ro = not (p.stat().st_mode & 0o200)                      # keep the frozen V1 .3dm read-only
            info.external_attr = ((0o444 if ro else 0o644) << 16) | (0x01 if ro else 0)   # + MS-DOS read-only bit
            zf.writestr(info, p.read_bytes())
    subprocess.run([sys.executable, "-I", "-B", str(S3 / "tools" / "s3_verify.py"), "--zip", str(z)], check=True)
    (TRANSFER / (ZIP_NAME + ".sha256")).write_text(f"{sha(z)}  {ZIP_NAME}\n", encoding="utf-8")
    print(f"{z}  {sha(z)}  {z.stat().st_size} bytes")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "copy":
        cmd_copy()
    elif cmd == "analyze":
        cmd_analyze()
    elif cmd == "predicates":
        cmd_predicates()
    elif cmd == "reproduce-ifc" and sys.argv[2:3] == ["--workdir"]:
        cmd_reproduce(sys.argv[3])
    elif cmd == "manifest":
        cmd_manifest()
    elif cmd == "package":
        cmd_package()
    else:
        raise SystemExit(__doc__)
