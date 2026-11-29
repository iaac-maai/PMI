#! python 3
"""S1 Task 2 - author PMI-Speckle-Structural-Test-01 in Rhino 8 (RhinoCommon, CPython 3).

Run inside Rhino 8:   _-RunPythonScript "<path>\\s1_rhino_author.py"
Mode is chosen by the env var PMI_S1_MODE ("V1" default, or "V2"), or by the file model/next_mode.txt.

V1: new geometry from model/PMI-Speckle-Structural-Test-01_definition.json, saved as model/..._V1.3dm
V2: modifies ONLY C01-C04 in the open V1 document with doc.Objects.Replace (Rhino object GUIDs and
    attributes are preserved, no delete/recreate), saved as model/..._V2.3dm
Both modes export model/authored_<V>.json: the authoring-side inventory used by the S1 preservation audit.
"""
import json
import os
from pathlib import Path

import Rhino
import scriptcontext as sc
import System

HERE = Path(__file__).resolve().parent.parent if "__file__" in globals() else Path(os.environ["PMI_S1_ROOT"])
MODEL = HERE / "model"
DEF = json.loads((MODEL / "PMI-Speckle-Structural-Test-01_definition.json").read_text(encoding="utf-8"))
NAME = DEF["model_name"]
LAYER_OF = {"COLUMN": "Level 00::Columns", "BEAM": "Level 01::Beams", "SLAB": "Level 01::Slab"}


def mode():
    m = os.environ.get("PMI_S1_MODE")
    f = MODEL / "next_mode.txt"
    if not m and f.exists():
        m = f.read_text(encoding="utf-8").strip()
    return m or "V1"


def layer_index(doc, path):
    full = f"{NAME}::{path}"
    idx = doc.Layers.FindByFullPath(full, -1)
    if idx >= 0:
        return idx
    parent = System.Guid.Empty
    built = []
    for part in full.split("::"):
        built.append(part)
        i = doc.Layers.FindByFullPath("::".join(built), -1)
        if i < 0:
            layer = Rhino.DocObjects.Layer()
            layer.Name = part
            if parent != System.Guid.Empty:
                layer.ParentLayerId = parent
            i = doc.Layers.Add(layer)
        parent = doc.Layers[i].Id
    return i


def material_index(doc):
    name = f"Concrete {DEF['material']}"
    i = doc.Materials.Find(name, True)
    if i >= 0:
        return i
    m = Rhino.DocObjects.Material()
    m.Name = name
    return doc.Materials.Add(m)


def brep_for(e):
    lo, hi = e["box_min"], e["box_max"]
    bbox = Rhino.Geometry.BoundingBox(Rhino.Geometry.Point3d(*lo), Rhino.Geometry.Point3d(*hi))
    return Rhino.Geometry.Box(bbox).ToBrep()


def user_text(attr, e, version):
    vals = {
        "PMI_ID": e["pmi_id"], "PMI_CLASS": e["structural_class"], "PMI_STOREY": e["storey"],
        "PMI_MATERIAL": e["material"], "PMI_MODEL": NAME, "PMI_AUTHORED_VERSION": version,
        "PMI_SECTION": e.get("section_mm", f"{e.get('thickness_mm', '')} mm"),
        "PMI_STATUS": "HYPOTHETICAL_RESEARCH_INPUT",
    }
    for k, v in vals.items():
        attr.SetUserString(k, str(v))


def export_inventory(doc, version):
    rows = []
    for obj in doc.Objects:
        pid = obj.Attributes.GetUserString("PMI_ID")
        if not pid:
            continue
        g = obj.Geometry
        brep = g if isinstance(g, Rhino.Geometry.Brep) else None
        vmp = Rhino.Geometry.VolumeMassProperties.Compute(brep) if brep and brep.IsSolid else None
        bb = g.GetBoundingBox(True)
        mat_index = obj.Attributes.MaterialIndex
        rows.append({
            "pmi_id": pid, "rhino_object_id": str(obj.Id), "name": obj.Attributes.Name,
            "layer": doc.Layers[obj.Attributes.LayerIndex].FullPath,
            "user_text": {k: obj.Attributes.GetUserString(k) for k in obj.Attributes.GetUserStrings().AllKeys},
            "geometry_type": type(g).__name__, "is_solid": bool(brep and brep.IsSolid),
            "faces": brep.Faces.Count if brep else None,
            "volume_m3": vmp.Volume if vmp else None,
            "bbox_min": [bb.Min.X, bb.Min.Y, bb.Min.Z], "bbox_max": [bb.Max.X, bb.Max.Y, bb.Max.Z],
            "material": doc.Materials[mat_index].Name if mat_index >= 0 else None,
        })
    rows.sort(key=lambda r: r["pmi_id"])
    out = {"version": version, "rhino_version": str(Rhino.RhinoApp.Version), "units": str(doc.ModelUnitSystem),
           "absolute_tolerance": doc.ModelAbsoluteTolerance, "document": doc.Path, "elements": rows}
    (MODEL / f"authored_{version}.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return rows


def author_v1(doc):
    doc.AdjustModelUnitSystem(Rhino.UnitSystem.Meters, False)
    doc.ModelAbsoluteTolerance = 0.0001
    mat = material_index(doc)
    for e in DEF["versions"]["V1"]:
        attr = Rhino.DocObjects.ObjectAttributes()
        attr.Name = e["pmi_id"]
        attr.LayerIndex = layer_index(doc, LAYER_OF[e["structural_class"]])
        attr.MaterialIndex = mat
        attr.MaterialSource = Rhino.DocObjects.ObjectMaterialSource.MaterialFromObject
        user_text(attr, e, "V1")
        doc.Objects.AddBrep(brep_for(e), attr)


def make_v2(doc):
    targets = {e["pmi_id"]: e for e in DEF["versions"]["V2"] if e["structural_class"] == "COLUMN"}
    log = []
    for obj in list(doc.Objects):
        pid = obj.Attributes.GetUserString("PMI_ID")
        if pid in targets:
            before = str(obj.Id)
            ok = doc.Objects.Replace(obj.Id, brep_for(targets[pid]))
            new = doc.Objects.FindId(obj.Id)
            attr = new.Attributes.Duplicate()
            attr.SetUserString("PMI_SECTION", targets[pid]["section_mm"])
            attr.SetUserString("PMI_AUTHORED_VERSION", "V2")
            doc.Objects.ModifyAttributes(new, attr, True)
            log.append({"pmi_id": pid, "replaced": bool(ok), "id_before": before, "id_after": str(new.Id)})
    (MODEL / "v2_regeneration_log.json").write_text(json.dumps(log, indent=2) + "\n", encoding="utf-8")


def main():
    doc = sc.doc
    m = mode()
    if m == "V1":
        author_v1(doc)
    else:
        make_v2(doc)
    doc.Views.Redraw()
    path = str(MODEL / f"{NAME}_{m}.3dm")
    if m == "V2":
        # Re-point the open document to the V2 file so a later Ctrl+S cannot overwrite the frozen V1 source.
        # The in-memory document (and the Speckle publish card stored in it) is kept.
        if not doc.SaveAs(path):
            raise RuntimeError(f"SaveAs failed: {path}")
    else:
        doc.WriteFile(path, Rhino.FileIO.FileWriteOptions())
    rows = export_inventory(doc, m)
    Rhino.RhinoApp.WriteLine(f"PMI S1 {m}: {len(rows)} elements written to {path}")


main()
