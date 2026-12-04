"""Read labelled-ready, feature-only PyG samples. Existing fixtures permit no supervised fitting."""
from itertools import chain
import json
import math
from pathlib import Path
import torch
from torch_geometric.data import HeteroData
from torch import nn

FIELDS=("dx","dy","dz","volume_m3","area_m2")
ROLE_AXES=(("original","original"),("revision","revised"))
TARGETS=("element_impact","activity_impact","phase_impact","duration_displacement","additional_resources")


def masked(value):
    valid=(not isinstance(value,bool) and isinstance(value,(int,float)) and math.isfinite(value))
    return (value if valid else 0.0, valid)


def tensor_edges(links, left, right, symmetric=False):
    edges={(left[a],right[b]) for a,b in links if a in left and b in right}
    if symmetric:
        edges |= {(b,a) for a,b in edges}
    return torch.tensor(sorted(edges),dtype=torch.long).reshape(-1,2).T.contiguous()


def load_graph(path):
    record=json.loads(Path(path).read_bytes())
    if record.get("contract")!="pmi-revision-pair-research/1":
        raise ValueError("Unsupported fixture contract")
    features=record["submission_features"]
    if record["independently_reviewed_outcomes"].get("labels"):
        raise ValueError("No reviewed target has been admitted to this candidate")
    rows=features["elements"]
    graph=HeteroData()
    indices={}
    for side,axis in ROLE_AXES:
        side_rows=[row for row in rows if row[side] is not None]
        nodes={row["guid"]:i for i,row in enumerate(side_rows)}
        indices[side]=nodes
        vectors=[]; valid_mask=[]; deltas=[]; delta_mask=[]
        for row in side_rows:
            present=(row[side].get("geometry") or {})
            other=(row["original"] or {}).get("geometry") or {}
            revised=(row["revision"] or {}).get("geometry") or {}
            values=[masked(present.get(key)) for key in FIELDS]
            change=[]
            for key in FIELDS:
                a,a_ok=masked(other.get(key))
                b,b_ok=masked(revised.get(key))
                change.append((b-a if a_ok and b_ok else 0.0, a_ok and b_ok))
            vectors.append([value for value,_ in values])
            valid_mask.append([ok for _,ok in values])
            deltas.append([value for value,_ in change])
            delta_mask.append([ok for _,ok in change])
        n=len(nodes)
        graph[side].x=torch.tensor(vectors,dtype=torch.float).reshape(n,len(FIELDS))
        graph[side].feature_valid=torch.tensor(valid_mask,dtype=torch.bool).reshape(n,len(FIELDS))
        graph[side].geometry_delta=torch.tensor(deltas,dtype=torch.float).reshape(n,len(FIELDS))
        graph[side].geometry_delta_valid=torch.tensor(delta_mask,dtype=torch.bool).reshape(n,len(FIELDS))
        graph[side].quantity_delta=graph[side].geometry_delta[:,3:].clone()
        graph[side].quantity_delta_valid=graph[side].geometry_delta_valid[:,3:].clone()
        graph[side].added=torch.tensor([row["original"] is None for row in side_rows],dtype=torch.bool)
        graph[side].removed=torch.tensor([row["revision"] is None for row in side_rows],dtype=torch.bool)
        graph[side].modified=torch.tensor([bool(row["changed_fields"]) for row in side_rows],dtype=torch.bool)
        graph[side].element_label_eligible=torch.zeros(n,dtype=torch.bool)
        graph[side].node_guid=list(nodes)
        graph[side].ifc_class=[row[side]["class"] for row in side_rows]
        contacts=features["declared_connections"][axis]
        graph[side,"declared_contact",side].edge_index=tensor_edges(contacts,nodes,nodes,True)
        graph[side,"contact_added",side].edge_index=tensor_edges(
            features["declared_connections"]["added"] if side=="revision" else [],nodes,nodes,True)
        graph[side,"contact_removed",side].edge_index=tensor_edges(
            features["declared_connections"]["removed"] if side=="original" else [],nodes,nodes,True)
        containers={c["guid"] for row in side_rows if (c:=row[side]["container"]) and c["guid"]}
        containers.update(s["guid"] for s in features["revisions"][side]["storeys"])
        container_index={guid:i for i,guid in enumerate(sorted(containers))}
        container_type=f"{side}_container"
        graph[container_type].num_nodes=len(container_index)
        graph[container_type].node_guid=list(container_index)
        links=[(row[side]["container"]["guid"],row["guid"]) for row in side_rows if row[side]["container"]]
        graph[container_type,"spatial_contains",side].edge_index=tensor_edges(links,container_index,nodes)
        tasks=features["declared_task_precedence"][axis]
        task_index={g:i for i,g in enumerate(sorted(set(chain.from_iterable(tasks))))}
        task_type=f"{side}_task"
        graph[task_type].num_nodes=len(task_index)
        graph[task_type].node_guid=list(task_index)
        graph[task_type].activity_label_eligible=torch.zeros(len(task_index),dtype=torch.bool)
        graph[task_type,"declared_precedence",task_type].edge_index=tensor_edges(tasks,task_index,task_index)
    same=sorted(indices["original"].keys() & indices["revision"].keys())
    graph["original","guid_correspondence","revision"].edge_index=tensor_edges(
        [(g,g) for g in same],indices["original"],indices["revision"])
    graph.target_eligible=torch.zeros((1,len(TARGETS)),dtype=torch.bool)
    graph.project_id=record["project_id"]
    graph.revision_family_id=record["revision_family_id"]
    return graph


def prepare_splits(records, family_to_partition):
    """Emit feature eligibility and freeze groups; any shared origin crossing a split fails."""
    held={}
    assignments=[]
    for path,record in records:
        family=record["revision_family_id"]
        partition=family_to_partition.get(family,"unassigned")
        if partition not in {"train","validation","test","unassigned"}:
            raise ValueError("Invalid split name")
        features=record["submission_features"]
        group={("family",family),("project",record["project_id"])}
        group.update(("sha256",x["sha256"]) for x in features["revisions"].values())
        if origin:=record.get("source_collection"):
            group.add(("shared_generation_origin",origin))
        for item in group:
            assigned=held.setdefault(item,partition)
            if assigned!=partition:
                raise ValueError(f"Split leakage: {item[0]} {item[1]}")
        assignments.append({"fixture":str(path),"family":family,"partition":partition,
                            "supervised_eligible":False,"group_keys":sorted(group)})
    return assignments


class RevisionImpactInterface(nn.Module):
    """Unfitted element head only. Task, phase, duration and resource heads await target design."""
    def __init__(self,width=16):
        super().__init__()
        self.element_head=nn.Sequential(nn.Linear(4*len(FIELDS),width),nn.ReLU(),nn.Linear(width,3))

    def forward(self,graph):
        revised=graph["revision"]
        features=torch.cat((revised.x,revised.feature_valid.to(revised.x.dtype),
                            revised.geometry_delta,revised.geometry_delta_valid.to(revised.x.dtype)),dim=-1)
        return {"element_impact_logits_untrained":self.element_head(features),
                "eligible":revised.element_label_eligible}
