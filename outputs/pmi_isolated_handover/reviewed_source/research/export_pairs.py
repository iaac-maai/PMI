"""Read-only registered fixture export. Archive outputs and labels remain separate."""
import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re

PINS = {
    "V1": "279c053900f2571efa1ccc0683e04c9e03d82f5b238309e6dd94ee826ad4d4e7",
    "V2": "ada8b3415024541c45f5cd80d2a703c60a511928dd5a1cdcaf836ec4b48d132c",
    "V3": "e88b3d057599a0df9f2d06b6da4ff03036d482bcf343ee8b3d44a849565d5077",
}
PROJECT = "ahmed-multistorey"
R0_PIN = "8932ed0e043a1fb1252e51b223166c5c15b81f4969018a7e18c49e2802282c2c"
GEOMETRY_FIELDS = ("dx","dy","dz","volume_m3","area_m2")
ROLES = ("original", "revision")


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def pairs_of_links(model, relation, left, right, undirected=False):
    edges = set()
    for rel in model.by_type(relation):
        a,b = getattr(rel,left,None), getattr(rel,right,None)
        if a is None or b is None or not getattr(a,"GlobalId",None) or not getattr(b,"GlobalId",None):
            continue
        nodes = (a.GlobalId,b.GlobalId)
        edges.add(tuple(sorted(nodes)) if undirected else nodes)
    return sorted(edges)


def geometry(entity, settings):
    from ifcopenshell import geom
    from ifcopenshell.util import shape as util
    try:
        shaped = geom.create_shape(settings, entity)
        g = shaped.geometry
    except (RuntimeError, ValueError):
        return None
    vertices = util.get_vertices(g)
    triangles = util.get_faces(g)
    if not len(vertices) or not len(triangles):
        return None
    lo, hi = vertices.min(axis=0), vertices.max(axis=0)
    # Triangle order and winding do not affect this representation fingerprint.
    points = [tuple(round(float(v), 7) for v in point) for point in vertices]
    canonical_faces = sorted(tuple(sorted(points[i] for i in triangle)) for triangle in triangles)
    volume = util.get_volume(g)
    return {"minimum_m": [round(float(v),7) for v in lo],
            "maximum_m": [round(float(v),7) for v in hi],
            **{name: round(float(value),7) for name, value in zip(GEOMETRY_FIELDS, [*(hi-lo),volume,util.get_area(g)])},
            "volume_basis":"absolute_triangle_volume_sum_unqualified",
            "mesh_sha256":sha(json.dumps(canonical_faces,separators=(",",":")).encode())}


def read_ifc(path, expected):
    import ifcopenshell
    from ifcopenshell import geom
    from ifcopenshell.util import element, unit
    original = path.read_bytes()
    if sha(original) != expected:
        raise ValueError(f"{path.name}: source digest mismatch")
    # Read the authenticated bytes directly so a changed path cannot swap the parse input.
    model = ifcopenshell.file.from_string(original.decode("utf-8-sig"))
    settings = geom.settings()
    settings.set("use-world-coords", True)
    nodes = {}
    raw_elements = model.by_type("IfcElement")
    for entity in raw_elements:
        gid = entity.GlobalId
        if not gid or gid in nodes:
            raise ValueError("Missing or repeated IFC element GUID")
        container = element.get_container(entity)
        qsets = element.get_psets(entity, qtos_only=True, should_inherit=False)
        authored = {name:{k:v for k,v in values.items() if k != "id"}
                    for name,values in qsets.items()}
        row = {"guid":gid,"class":entity.is_a(),"geometry":geometry(entity,settings),
               "authored_quantities":authored or None,
               "authored_quantity_basis":"raw_authored_values_unit_resolution_pending",
               "container": None if container is None else {"guid":container.GlobalId,
                            "name":container.Name,"class":container.is_a()},
               "metadata":{"name":entity.Name,"description":entity.Description,
                           "object_type":entity.ObjectType,
                           "predefined_type":getattr(entity,"PredefinedType",None)}}
        nodes[gid] = row
    if sha(path.read_bytes()) != expected:
        raise ValueError("Source changed during extraction")
    return {"ifc_sha256":expected,"schema":model.schema,"length_unit_to_m":unit.calculate_unit_scale(model),
            "nodes":nodes,"storeys":sorted(({"guid":s.GlobalId,"name":s.Name,"elevation_in_source_units":s.Elevation}
                                          for s in model.by_type("IfcBuildingStorey")),key=lambda s:s["guid"]),
            "declared_connections":pairs_of_links(model,"IfcRelConnectsElements","RelatingElement","RelatedElement",True),
            "declared_task_precedence":pairs_of_links(model,"IfcRelSequence","RelatingProcess","RelatedProcess")}


def compare_element(a,b, identical_bytes=False):
    if a is None or b is None:
        return {"classification":"added_by_guid" if a is None else "removed_by_guid","changed_fields":[]}
    changed = [key for key in ("class","container","metadata","authored_quantities") if a[key]!=b[key]]
    ga,gb = a["geometry"],b["geometry"]
    if ga is None or gb is None:
        gs = "missing"
    elif ga["mesh_sha256"] == gb["mesh_sha256"]:
        gs = "same_triangulated_surface"
    elif any(ga[key] != gb[key] for key in GEOMETRY_FIELDS + ("minimum_m","maximum_m")):
        gs = "shape_descriptors_changed"
        changed.append("geometry")
    else:
        gs = "descriptor_equal_surface_equivalence_unresolved"
    if identical_bytes:
        classification = "identical_source_bytes"
    elif changed:
        classification = "modified_observed_fields"
    elif gs in {"missing","descriptor_equal_surface_equivalence_unresolved"}:
        classification = "unresolved"
    else:
        classification = "unchanged_observed_fields"
    return {"classification":classification,"geometry_state":gs,"changed_fields":changed}


def edge_delta(a,b):
    a,b=set(a),set(b)
    return {"added":sorted(b-a),"removed":sorted(a-b),"original":sorted(a),"revised":sorted(b)}


def bind_stage(side, key, stages):
    record = stages.get(key)
    if record is None:
        return None
    stage=record.get("stage")
    if type(stage) is not int or stage not in range(8) or not record.get("evidence_ref") or record.get("ifc_sha256")!=side["ifc_sha256"]:
        raise ValueError(f"Unbound stage declaration for {key}")
    return {"stage":stage,"evidence_ref":record["evidence_ref"],"ifc_sha256":side["ifc_sha256"]}


def load_engine(path, a, b):
    if path is None:
        return {"status":"unavailable","reason":"no registered archive for ordered pair"}
    payload=path.read_bytes()
    record=json.loads(payload)
    c,d=record["context"],record["data"]
    if (c["baseline_sha256"],c["revised_sha256"]) != (a,b):
        raise ValueError("Archive is bound to another ordered pair")
    if c.get("real_project_eligible") is not False or c.get("d13_active") is not True:
        raise ValueError("Unexpected archive qualification scope")
    selected = {name:d["graph_changes"][name] for name in ("interfaces","dependencies","storeys")}
    fields = ("baseline_graph_sha256","revised_graph_sha256","impact_rule_version","autonomous_generation_version")
    return {"status":"archived_deterministic_only","source":str(path),"source_sha256":sha(payload),
            "baseline_sha256": a,"revised_sha256": b, **{k:c[k] for k in fields},
            "graph_changes":selected,"archived_counts":d["counts"]}


def make_pair(a,b,old,new,archive=None,stages=None,project=PROJECT):
    rows = []
    identical = a["ifc_sha256"] == b["ifc_sha256"]
    for gid in sorted(a["nodes"].keys() | b["nodes"].keys()):
        before,after=a["nodes"].get(gid),b["nodes"].get(gid)
        rows.append({"guid":gid,"original":before,"revision":after,**compare_element(before,after,identical)})
    revisions = {}
    for key, side, ident in zip(ROLES,(a,b),(old,new)):
        revisions[key]={"id":ident,"sha256":side["ifc_sha256"],"schema":side["schema"],
                        "length_unit_to_m":side["length_unit_to_m"],"storeys":side["storeys"],
                        "introduction_stage":bind_stage(side,ident,stages or {})}
    return {"contract":"pmi-revision-pair-research/1","project_id":project,"revision_family_id":project,
            "ifc_engine_version":version("ifcopenshell"),"scope":"hypothetical_fixture_only","real_project_eligible":False,
            "submission_features":{"availability":"reconstructed_from_submission_bytes; actual submission snapshot unverified",
                                   "revisions":revisions,"elements":rows,"identical_bytes":identical,
                                   "declared_connections":edge_delta(a["declared_connections"],b["declared_connections"]),
                                   "declared_task_precedence":edge_delta(a["declared_task_precedence"],b["declared_task_precedence"])},
            "deterministic_outputs":load_engine(archive,a["ifc_sha256"],b["ifc_sha256"]),
            "independently_reviewed_outcomes":{"status":"unavailable","labels":[],
               "reason":"Independent inventory checks validate extraction only; no authorized observed change outcomes"}}


def assert_independent_splits(records):
    tracked = {}
    for partition, record in records:
        if partition not in {"train","validation","test"}:
            raise ValueError("Unknown partition")
        group_ids=[("project",record["project_id"]),("family",record["revision_family_id"])]
        group_ids.extend(("source",v["sha256"]) for v in record["submission_features"]["revisions"].values())
        for key in group_ids:
            if not key[1]:
                raise ValueError("Missing group identity")
            if tracked.setdefault(key,partition) != partition:
                raise ValueError(f"Partition leakage: {key[0]} {key[1]}")


def to_pyg(record):
    """Submission-only numeric feature fields with explicit validity masks and no label tensor."""
    import torch
    from torch_geometric.data import Data
    from torch_geometric.utils import coalesce
    part = record["submission_features"]
    values,masks,indexes=[],[],{}
    for node in part["elements"]:
        indexes[node["guid"]]=len(values)
        vector=[]
        for role in ROLES:
            row=node[role]
            g=row["geometry"] if row is not None else None
            vector.extend(g.get(name) if g is not None else None for name in GEOMETRY_FIELDS)
        values.append([v if v is not None else 0 for v in vector])
        masks.append([v is not None for v in vector])
    def edge_index(pairs, bidirectional=False):
        indexed = [(indexes[a],indexes[b]) for a,b in pairs if a in indexes and b in indexes]
        if bidirectional:
            indexed += [(b,a) for a,b in indexed if a != b]
        return coalesce(torch.tensor(indexed,dtype=torch.long).reshape(-1,2).T.contiguous(),
                        num_nodes=len(indexes))
    width = len(ROLES) * len(GEOMETRY_FIELDS)
    return Data(x=torch.tensor(values,dtype=torch.float).reshape(-1,width),
                x_valid=torch.tensor(masks,dtype=torch.bool).reshape(-1,width),
                node_guid=list(indexes),
                edge_index=edge_index(part["declared_connections"]["revised"],bidirectional=True),
                original_edge_index=edge_index(part["declared_connections"]["original"],bidirectional=True))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--ifc-dir",type=Path,required=True)
    parser.add_argument("--evidence-dir",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--r0-ifc",type=Path)
    parser.add_argument("--stage-declarations",type=Path)
    args=parser.parse_args()
    # Restrict writes to the declared new directory within the isolated candidate.
    root=Path(__file__).resolve().parent
    if not args.out.resolve().is_relative_to(root) or args.out.resolve() == root:
        parser.error("--out must be a new directory inside the exporter scratch directory")
    records={key:read_ifc(args.ifc_dir/f"PMI_Multistorey_{key}.ifc",digest) for key,digest in PINS.items()}
    stages=json.loads(args.stage_declarations.read_bytes()) if args.stage_declarations else {}
    pairs=[(PROJECT,old,new) for old,new in (("V1","V1"),("V1","V2"),("V1","V3"),("V3","V1"))]
    if args.r0_ifc is not None:
        records["R0"]=read_ifc(args.r0_ifc,R0_PIN)
        pairs.append(("controlled-r0","R0","R0"))
    args.out.mkdir(exist_ok=False)
    inventory=[]
    for project,old,new in pairs:
        name = {("V1","V2"):"ahmedreal_M1_M2.json",("V1","V3"):"ahmedreal_M1_M3.json"}.get((old,new))
        pair=make_pair(records[old],records[new],old,new,args.evidence_dir/name if name else None,stages,project)
        fields=pair["submission_features"]
        dest=args.out/f"{old}_{new}.json"
        with dest.open("x",encoding="utf-8") as handle:
            json.dump(pair,handle,ensure_ascii=True,allow_nan=False)
        inventory.append({"pair":f"{old}->{new}","path":dest.name,"sha256":sha(dest.read_bytes()),
                          "element_counts":dict(Counter(row["classification"] for row in fields["elements"])),
                          "storeys":[len(v["storeys"]) for v in fields["revisions"].values()],
                          "missing_geometry":[sum(row[k] is not None and row[k]["geometry"] is None
                                                  for row in fields["elements"]) for k in ROLES],
                          "declared_links":{name:[len(fields[name][x]) for x in ("original","revised")]
                                            for name in ("declared_connections","declared_task_precedence")},
                          "engine":pair["deterministic_outputs"]["status"],"supervised_labels":0})
    with (args.out/"inventory.json").open("x",encoding="utf-8") as handle:
        json.dump(inventory,handle,indent=2)
    print(json.dumps(inventory,indent=2))


if __name__=="__main__":
    main()
