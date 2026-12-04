"""Inventory accepted IFC sources and export independent synthetic project-pair controls."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import ifcopenshell
from export_pairs import make_pair, read_ifc, sha


def family_hint(path):
    if "/stage3_8b_v1/SYN-BLD-" in path:
        return "stage3-synthetic-building"
    if "/stage3_8b_v1/SYN-BRG-" in path:
        return "stage3-synthetic-bridge"
    if "/PMI_Architectural_Validation/" in path:
        return "teammate-a-architectural-frame"
    if any(label in path for label in ("/controlled_frame.ifc","/stage5_4c/scheduled.ifc")):
        return "controlled-r0"
    if "/latest_speckle_transfer/" in path:
        return "teammate-a-speckle-s1-s4-lineage"
    if "/speckle_milestone/" in path:
        return "speckle-milestone"
    return "legacy-unverified-lineage"


def inspect_registered(repo, manifest):
    rows = []
    for path, digest in manifest.items():
        if not path.lower().endswith(".ifc"):
            continue
        row = {"path":path,"registered_sha256":digest,"provenance_family_hint":family_hint(path),
               "supervised_labels_eligible":False}
        try:
            raw=(repo/path).read_bytes()
        except OSError as error:
            row.update(status="unreadable",reason=type(error).__name__)
        else:
            observed=sha(raw)
            row["observed_sha256"]=observed
            if observed != digest:
                row["status"]="hash_mismatch"
            else:
                try:
                    model=ifcopenshell.file.from_string(raw.decode("utf-8-sig"))
                    elements={e.GlobalId for e in model.by_type("IfcElement") if e.GlobalId}
                    row.update(status="match_parsed",schema=model.schema,project_guids=sorted(
                               p.GlobalId for p in model.by_type("IfcProject") if p.GlobalId),
                               element_guids=elements,element_count=len(elements))
                except (RuntimeError, ValueError, UnicodeError) as error:
                    row.update(status="match_parse_unavailable",reason=type(error).__name__)
        rows.append(row)
    parents=list(range(len(rows)))
    def find(i):
        while parents[i] != i:
            parents[i]=parents[parents[i]]
            i=parents[i]
        return i
    seen={}
    for index,row in enumerate(rows):
        if row["status"] != "match_parsed":
            continue
        tokens=[("digest",row["observed_sha256"])]
        tokens += [("project_guid",g) for g in row.get("project_guids",[])]
        tokens += [("element_guid",g) for g in row.pop("element_guids",set())]
        hint=row["provenance_family_hint"]
        if hint != "legacy-unverified-lineage":
            tokens.append(("declared_provenance_family",hint))
        for token in tokens:
            k=seen.setdefault(token,index)
            parents[find(index)]=find(k)
    group_names={}
    for i,row in enumerate(rows):
        if row["status"] == "match_parsed":
            number=group_names.setdefault(find(i),len(group_names)+1)
            row["conservative_group_id"]=f"registered-component-{number:02}"
        else:
            row["conservative_group_id"]=None
    return rows


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    root=Path(__file__).resolve().parent
    if not a.out.resolve().is_relative_to(root) or a.out.resolve()==root:
        parser.error("output must be a new directory inside isolated research candidate")
    manifest_path=a.repo/".claude/skills/pmi-regression-runner/scripts/integrity_manifest.json"
    payload=manifest_path.read_bytes()
    manifest=json.loads(payload)["files"]
    inventory=inspect_registered(a.repo,manifest)
    a.out.mkdir(exist_ok=False)
    report={"manifest_sha256":sha(payload),"count":len(inventory),"status_counts":dict(Counter(row["status"] for row in inventory)),
            "rows":inventory}
    (a.out/"registered_ifc_inventory.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    outputs=[]
    for stem,family in (("SYN-BLD-001","stage3-synthetic-building"),("SYN-BRG-001","stage3-synthetic-bridge")):
        revisions={}
        for i in range(3):
            rel=f"data/processed/ifc4d/stage3_8b_v1/{stem}-V{i}/as_provided.ifc"
            revisions[i]=read_ifc(a.repo/rel,manifest[rel])
        for i in (1,2):
            pair=make_pair(revisions[0],revisions[i],"V0",f"V{i}",project=family)
            pair["source_collection"]="pmi-stage3-synthetic-generator"
            pair["fixture_provenance"]="Stage 3.8b as-provided snapshots; derived representations excluded"
            name=f"{stem}_V0_V{i}.json"
            target=a.out/name
            target.write_text(json.dumps(pair,allow_nan=False),encoding="utf-8")
            outputs.append({"path":name,"family":family,"sha256":sha(target.read_bytes()),"labels":0,
                            "elements":len(pair["submission_features"]["elements"])})
    (a.out/"synthetic_pairs_inventory.json").write_text(json.dumps(outputs,indent=2),encoding="utf-8")
    print(json.dumps({"registered":report["status_counts"],"pairs":outputs},indent=2))


if __name__=="__main__":
    main()
