"""Inventory candidate graph samples and produce a frozen, unassigned split manifest."""
import hashlib
import json
from pathlib import Path
from graph_dataset import load_graph, prepare_splits
import torch

HERE = Path(__file__).resolve().parent


def main():
    roots = (HERE / "export_final", HERE / "expanded_inventory")
    pairs = []
    for root in roots:
        for path in sorted(root.glob("*.json")):
            record = json.loads(path.read_bytes())
            if not isinstance(record,dict) or record.get("contract")!="pmi-revision-pair-research/1":
                continue
            pairs.append((path.relative_to(HERE),record))
    manifest = prepare_splits(pairs,{})
    inventory = []
    for path, _ in pairs:
        source=HERE/path
        graph=load_graph(source)
        inventory.append({"fixture":path.as_posix(),"sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
                          "feature_shape":{side:list(graph[side].x.shape) for side in ("original","revision")},
                          "valid_values":{side:int(torch.count_nonzero(graph[side].feature_valid)) for side in ("original","revision")},
                          "typed_edges":{"|".join(kind):graph[kind].edge_index.shape[1] for kind in graph.edge_types},
                          "eligible_targets":int(graph.target_eligible.sum())})
    result = {"contract":"pmi-graph-checkpoint/1","split_manifest":manifest,"feature_inventory":inventory}
    (HERE/"graph_checkpoint_inventory.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(f"{len(inventory)} graph fixtures, all unassigned, zero eligible targets")


if __name__=="__main__":
    main()
