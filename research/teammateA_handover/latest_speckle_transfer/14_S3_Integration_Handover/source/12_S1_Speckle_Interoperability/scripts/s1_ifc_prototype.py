"""S1 optional IFC conversion investigation - Speckle (retrieved) -> IFC4 prototype with IfcOpenShell.

    <venv>/python -I -B scripts/s1_ifc_prototype.py

NOT a canonical model and NOT passed to the scheduler. specklepy has no Speckle->IFC exporter (speckleifc is
IFC->Speckle only), so this is a PMI-built route. GlobalIds do not exist in the Rhino/Speckle source; here they are
DERIVED deterministically from the Speckle application_id (= Rhino GUID, a UUID) with ifcopenshell.guid.compress,
and every element records that provenance in Pset PMI_Speckle_Source. Geometry: IfcExtrudedAreaSolid rebuilt from
the retrieved solid bounding box (valid only because every retrieved solid is verified to be an axis-aligned box).
"""
import hashlib
import json
import sys
import uuid
from pathlib import Path

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.material
import ifcopenshell.api.project
import ifcopenshell.api.pset
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.geom
import ifcopenshell.guid
import ifcopenshell.util.shape
import ifcopenshell.validate

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import s1_speckle_to_pmi as norm  # noqa: E402

VERSIONS = {"V1": "dc8f18a010", "V2": "42e005c4d4"}
IFC_CLASS = {"COLUMN": "IfcColumn", "BEAM": "IfcBeam", "SLAB": "IfcSlab"}
QTO = {"COLUMN": "Qto_ColumnBaseQuantities", "BEAM": "Qto_BeamBaseQuantities", "SLAB": "Qto_SlabBaseQuantities"}
FIXED_TS = 1795737600  # 2026-11-26T00:00:00Z, fixed so the prototype output is deterministic


def build(version_label, version_id):
    meta, inv = norm.load_inventory(version_id)
    data = norm.normalize(version_id, None if version_label == "V1" else VERSIONS["V1"])
    by_pid = {r["pmi_element_id"]: r for r in data["elements"]}
    f = ifcopenshell.api.project.create_file(version="IFC4")
    f.header.file_name.time_stamp = "2026-11-26T00:00:00"
    project = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name="PMI-Speckle-Structural-Test-01")
    metre = ifcopenshell.api.unit.add_si_unit(f, unit_type="LENGTHUNIT")
    vol = ifcopenshell.api.unit.add_si_unit(f, unit_type="VOLUMEUNIT")
    ifcopenshell.api.unit.assign_unit(f, units=[metre, vol])
    model = ifcopenshell.api.context.add_context(f, context_type="Model")
    body = ifcopenshell.api.context.add_context(f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model)
    site = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name="Site")
    building = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name="PMI S1 test frame")
    storeys = {}
    for name, z in (("Level 00", 0.0), ("Level 01", 3.5)):
        s = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=name)
        s.Elevation = z
        storeys[name] = s
    ifcopenshell.api.aggregate.assign_object(f, products=[site], relating_object=project)
    ifcopenshell.api.aggregate.assign_object(f, products=[building], relating_object=site)
    ifcopenshell.api.aggregate.assign_object(f, products=list(storeys.values()), relating_object=building)
    for s in (site, building, *storeys.values()):
        ifcopenshell.api.geometry.edit_object_placement(f, product=s)
    concrete = ifcopenshell.api.material.add_material(f, name="C30/37", category="concrete")
    records = []
    for e in inv["elements"]:
        r = by_pid[e["custom_properties"]["PMI_ID"]]
        assert r["geometry"]["axis_aligned_box"], "prototype geometry rule requires axis-aligned boxes"
        cls = r["structural_class"]
        el = ifcopenshell.api.root.create_entity(f, ifc_class=IFC_CLASS[cls], name=r["pmi_element_id"])
        gid = ifcopenshell.guid.compress(uuid.UUID(r["source_application_id"]).hex)
        el.GlobalId = gid
        el.Tag = r["pmi_element_id"]
        (x0, y0, z0), (x1, y1, z1) = r["geometry"]["bbox_min"], r["geometry"]["bbox_max"]
        ifcopenshell.api.geometry.edit_object_placement(f, product=el)
        profile = f.createIfcRectangleProfileDef("AREA", None, f.createIfcAxis2Placement2D(f.createIfcCartesianPoint(((x0 + x1) / 2, (y0 + y1) / 2))), x1 - x0, y1 - y0)
        solid = f.createIfcExtrudedAreaSolid(profile, f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, z0))),
                                             f.createIfcDirection((0.0, 0.0, 1.0)), z1 - z0)
        rep = f.createIfcShapeRepresentation(body, "Body", "SweptSolid", [solid])
        el.Representation = f.createIfcProductDefinitionShape(None, None, [rep])
        ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=storeys[r["storey"]])
        ifcopenshell.api.material.assign_material(f, products=[el], material=concrete)
        ps = ifcopenshell.api.pset.add_pset(f, product=el, name="PMI_Speckle_Source")
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={
            "PMI_ID": r["pmi_element_id"], "SpeckleProjectId": r["project_id"], "SpeckleModelId": r["model_id"],
            "SpeckleVersionId": version_id, "SpeckleApplicationId": r["source_application_id"],
            "GlobalIdProvenance": "DERIVED_FROM_SPECKLE_APPLICATION_ID (ifcopenshell.guid.compress of Rhino GUID); not a source IFC GlobalId",
            "StructuralClassProvenance": "CUSTOM_METADATA PMI_CLASS", "Section": r["section"], "Status": "HYPOTHETICAL_PROTOTYPE"})
        q = ifcopenshell.api.pset.add_qto(f, product=el, name=QTO[cls])
        ifcopenshell.api.pset.edit_qto(f, qto=q, properties={"GrossVolume": r["quantities"]["gross_volume_m3"]})
        pq = ifcopenshell.api.pset.add_pset(f, product=el, name="PMI_Quantities_Hypothetical")
        ifcopenshell.api.pset.edit_pset(f, pset=pq, properties={"NetVolumeHypothetical": r["quantities"]["net_volume_m3"],
                                                                 "NetAllocationRule": "SLAB > COLUMN > BEAM (HYPOTHETICAL, not approved)"})
        records.append((r["pmi_element_id"], gid, r["source_application_id"], r["quantities"]["gross_volume_m3"]))
    for ent in f.by_type("IfcOwnerHistory"):
        ent.CreationDate = FIXED_TS
    # Non-element entities (project, site, storeys, relationships, psets) get GlobalIds derived with uuid5 from
    # the version label, entity class and creation order, so the prototype is byte-reproducible.
    element_gids = {g for _, g, _, _ in records}
    ns = uuid.UUID("6f1d2c1e-1a7b-5c3d-9e8f-0a1b2c3d4e5f")
    for ent in sorted(f.by_type("IfcRoot"), key=lambda x: x.id()):
        if ent.GlobalId not in element_gids:
            ent.GlobalId = ifcopenshell.guid.compress(uuid.uuid5(ns, f"S1|{version_label}|{ent.is_a()}|{ent.id()}").hex)
    # IFC SET-valued attributes are filled from Python sets (hash-seed dependent order); sort by entity id so the
    # serialized file is reproducible. Semantics are unchanged (unordered sets).
    for ent in [*f.by_type("IfcRelationship"), *f.by_type("IfcUnitAssignment")]:
        for i, value in enumerate(ent):
            if isinstance(value, tuple) and value and all(isinstance(v, ifcopenshell.entity_instance) for v in value):
                ent[i] = tuple(sorted(value, key=lambda v: v.id()))
    out = HERE / "ifc_prototype" / f"S1_{version_label}_prototype_IFC4.ifc"
    out.parent.mkdir(exist_ok=True)
    f.write(str(out))
    return out, records


def audit(path, records):
    f = ifcopenshell.open(str(path))
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f, logger)
    settings = ifcopenshell.geom.settings()
    vols = {}
    for el in f.by_type("IfcBuildingElement"):
        shape = ifcopenshell.geom.create_shape(settings, el)
        vols[el.Tag] = ifcopenshell.util.shape.get_volume(shape.geometry)
    exp = {pid: v for pid, _, _, v in records}
    return {"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "schema": f.schema,
            "schema_errors": len(logger.statements), "elements": len(f.by_type("IfcBuildingElement")),
            "classes": sorted({e.is_a() for e in f.by_type("IfcBuildingElement")}),
            "global_ids": {el.Tag: el.GlobalId for el in f.by_type("IfcBuildingElement")},
            "global_ids_unique": len({e.GlobalId for e in f.by_type("IfcRoot")}) == len(f.by_type("IfcRoot")),
            "max_volume_diff_m3": max(abs(vols[k] - exp[k]) for k in exp)}


def main():
    results = {}
    for label, vid in VERSIONS.items():
        path, recs = build(label, vid)
        results[label] = audit(path, recs)
    g1, g2 = results["V1"]["global_ids"], results["V2"]["global_ids"]
    results["globalid_stable_v1_v2"] = all(g1[k] == g2[k] for k in g1)
    results["deterministic_rebuild"] = all(
        hashlib.sha256(build(l, v)[0].read_bytes()).hexdigest() == results[l]["sha256"] for l, v in VERSIONS.items())
    (HERE / "ifc_prototype" / "S1_IFC_Prototype_Audit.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: (v if not isinstance(v, dict) else {kk: vv for kk, vv in v.items() if kk != "global_ids"}) for k, v in results.items()}, indent=1))


if __name__ == "__main__":
    main()
