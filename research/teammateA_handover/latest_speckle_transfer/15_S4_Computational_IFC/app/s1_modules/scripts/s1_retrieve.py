"""S1 - retrieve explicit Speckle versions with the supported SDK and write raw snapshots + normalized inventories.

    <venv>/python -I scripts/s1_retrieve.py --project ee5d87be2f --model a23d927f70 --version dc8f18a010 [--version ...]

Authentication: the account stored locally by the Speckle desktop connector (get_default_account()).
No token is read from, or written to, any project file. Versions are never chosen automatically.

Per version, writes retrieved/<version_id>/:
  version_metadata.json      GraphQL version record (no credentials)
  raw/                       the bundle artefacts exactly as downloaded (parquet) + raw_manifest.json (SHA-256)
  inventory.json             normalized inventory (one record per element object; display meshes, collections and
                             definitions are attributes of the element, never separate inventory rows)
"""
import argparse
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

import rhino3dm
from gql import gql
from specklepy.api import operations
from specklepy.api.client import SpeckleClient
from specklepy.api.credentials import get_default_account

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / "retrieved"
VERSION_Q = gql("""query($p:String!,$m:String!,$v:String!){ project(id:$p){ id name visibility workspaceId
  model(id:$m){ id name version(id:$v){ id createdAt sourceApplication referencedObject message authorUser{ name } } } } }""")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def representation(referenced_object):
    if referenced_object.startswith("bundle."):
        return "BUNDLE"
    if len(referenced_object) == 32 and all(c in "0123456789abcdef" for c in referenced_object):
        return "OBJECT_GRAPH"
    return "UNKNOWN"


def mesh_audit(mesh):
    """Weld by position, then check closure/orientation and integrate signed volume (divergence theorem)."""
    v = mesh.vertices
    pts = [(v[i], v[i + 1], v[i + 2]) for i in range(0, len(v), 3)]
    key = {}
    weld = []
    for p in pts:
        k = tuple(round(c, 9) for c in p)
        weld.append(key.setdefault(k, len(key)))
    f, i, tris, polys = mesh.faces, 0, [], 0
    while i < len(f):
        n = f[i] if f[i] >= 3 else f[i] + 3          # Speckle: 0 -> triangle, 1 -> quad (legacy), else n
        idx = [weld[j] for j in f[i + 1:i + 1 + n]]
        polys += 1
        tris += [(idx[0], idx[k], idx[k + 1]) for k in range(1, n - 1)]
        i += 1 + n
    edges = Counter()
    for a, b, c in tris:
        for e in ((a, b), (b, c), (c, a)):
            edges[e] += 1
    closed = all(edges[(b, a)] == 1 and c == 1 for (a, b), c in edges.items())
    P = list(key)
    vol = sum(P[a][0] * (P[b][1] * P[c][2] - P[b][2] * P[c][1]) - P[a][1] * (P[b][0] * P[c][2] - P[b][2] * P[c][0])
              + P[a][2] * (P[b][0] * P[c][1] - P[b][1] * P[c][0]) for a, b, c in tris) / 6.0
    xs, ys, zs = zip(*P)
    return {"vertices_raw": len(pts), "vertices_welded": len(P), "faces_raw": polys, "triangles": len(tris),
            "closed_and_consistently_oriented": closed, "euler_characteristic": len(P) - len(edges) // 2 + len(tris),
            "signed_volume_m3": round(vol, 9), "volume_valid": closed and vol > 0,
            "bbox_min": [min(xs), min(ys), min(zs)], "bbox_max": [max(xs), max(ys), max(zs)], "units": mesh.units}


def solid_audit(content):
    f = rhino3dm.File3dm.FromByteArray(bytes(content))
    out = {"encoding": "embedded .3dm", "sha256": sha(bytes(content)), "objects": len(f.Objects),
           "units": str(f.Settings.ModelUnitSystem)}
    if len(f.Objects) == 1:
        ob = f.Objects[0]
        g = ob.Geometry
        bb = g.GetBoundingBox()
        out.update(geometry_type=type(g).__name__, is_solid=bool(getattr(g, "IsSolid", False)),
                   faces=len(g.Faces) if hasattr(g, "Faces") else None, embedded_object_id=str(ob.Attributes.Id),
                   bbox_min=[bb.Min.X, bb.Min.Y, bb.Min.Z], bbox_max=[bb.Max.X, bb.Max.Y, bb.Max.Z])
    return out


def retrieve(account, project_id, model_id, version_id):
    client = SpeckleClient(host=account.serverInfo.url)
    client.authenticate_with_account(account)
    meta = client.httpclient.execute(VERSION_Q, variable_values={"p": project_id, "m": model_id, "v": version_id})
    ver = meta["project"]["model"]["version"]
    rep = representation(ver["referencedObject"])
    target = OUT / version_id
    if target.exists():
        shutil.rmtree(target)
    (target / "raw").mkdir(parents=True)
    record = {"server_url": account.serverInfo.url, "project": {k: meta["project"][k] for k in ("id", "name", "visibility", "workspaceId")},
              "model": {"id": meta["project"]["model"]["id"], "name": meta["project"]["model"]["name"]},
              "version": ver, "representation": rep,
              "viewer_url": f"{account.serverInfo.url}/projects/{project_id}/models/{model_id}@{version_id}",
              "model_url": f"{account.serverInfo.url}/projects/{project_id}/models/{model_id}"}
    (target / "version_metadata.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    if rep != "BUNDLE":
        raise SystemExit(f"{version_id}: representation {rep}; object-graph receive path not exercised in S1 (no such version exists).")

    with operations.receive3(account, project_id, model_id, version_id, mark_received=False) as m:
        raw = {}
        for f in sorted(m.files):
            p = Path(f)
            dst = target / "raw" / p.name
            shutil.copy2(p, dst)
            raw[p.name] = {"sha256": sha(dst.read_bytes()), "size_bytes": dst.stat().st_size}
        import pyarrow.parquet as pq
        bundle_meta = pq.read_table(next(Path(f) for f in m.files if f.endswith(".envelope.meta.parquet"))).to_pylist()[0]
        (target / "raw" / "raw_manifest.json").write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
        materials = {mat.k if hasattr(mat, "k") else i: mat.name for i, mat in enumerate(m.materials)}
        elements = []
        for o in sorted(m.objects, key=lambda x: x.name or ""):
            props = {k: o.properties[k] for k in m.property_paths if o.properties.get(k) is not None} \
                if hasattr(o.properties, "get") else dict(o.properties)
            roots = dict(o.root_properties)
            geoms = []
            for g in o.geometries:
                entry = {"role": str(g.role).split(".")[-1], "type": g.type, "transform": g.transform,
                         "placement": g.placement, "material": getattr(g.effective_material, "name", None)}
                if entry["role"] == "DISPLAY" and g.is_sgeo:
                    entry["mesh"] = mesh_audit(g.decode())
                elif entry["type"] == "3dm":
                    entry["solid"] = solid_audit(g.content)
                geoms.append(entry)
            elements.append({
                "application_id": o.application_id, "name": o.name, "speckle_type": roots.get("speckle_type"),
                "speckle_reference": f"{version_id}:{o.application_id}",
                "collection_path": list(o.collection_path or []), "level": getattr(o.level, "name", None),
                "object_material": getattr(o.material, "name", None),
                "definition": o.definition, "placements": len(o.placements or []), "parent": o.parent,
                "custom_properties": {k: v for k, v in props.items() if k.startswith("PMI_")},
                "connector_properties": {k: v for k, v in props.items() if not k.startswith("PMI_")},
                "root_properties": {k: v for k, v in roots.items() if not k.startswith("properties.")},
                "geometries": geoms,
            })
        inventory = {"version_id": version_id, "representation": rep, "receive_method": "operations.receive3",
                     "units": m.units, "bundle_meta": bundle_meta,
                     "counts": {"objects": len(m.objects), "collections": len(m.collections), "definitions": len(m.definitions),
                                "levels": len(m.levels), "materials": len(m.materials),
                                "geometries": sum(len(e["geometries"]) for e in elements)},
                     "collections": [getattr(c, "name", None) for c in m.collections],
                     "materials": sorted(set(materials.values())), "property_paths": list(m.property_paths),
                     "elements": elements}
    (target / "inventory.json").write_text(json.dumps(inventory, indent=2, default=str) + "\n", encoding="utf-8")
    return record, inventory


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--version", action="append", required=True)
    a = ap.parse_args()
    account = get_default_account()
    for vid in a.version:
        rec, inv = retrieve(account, a.project, a.model, vid)
        print(vid, rec["representation"], inv["counts"], rec["viewer_url"])


if __name__ == "__main__":
    main()
