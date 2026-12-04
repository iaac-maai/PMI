from pathlib import Path
import json
import unittest
from graph_dataset import load_graph, RevisionImpactInterface, prepare_splits
import torch

HERE=Path(__file__).parent
ORIGINAL=HERE/"export_final"
EXPANDED=HERE/"expanded_inventory"


class GraphDataset(unittest.TestCase):
    def test_feature_relationships_and_masks(self):
        graph=load_graph(ORIGINAL/"V1_V3.json")
        self.assertEqual(graph["revision"].x.shape,(132,5))
        self.assertEqual(graph["revision"].quantity_delta.shape,(132,2))
        self.assertEqual(graph["revision"].added.sum().item(),30)
        self.assertEqual(graph["original"].removed.sum().item(),0)
        self.assertEqual(graph["original","guid_correspondence","revision"].edge_index.shape,(2,102))
        self.assertEqual(graph["revision","declared_contact","revision"].edge_index.shape,(2,600))
        self.assertEqual(graph["revision","contact_added","revision"].edge_index.shape[1],150)
        self.assertFalse(graph["revision"].geometry_delta_valid[graph["revision"].added].any())
        self.assertFalse(graph.target_eligible.any())
        self.assertNotIn("deterministic_outputs",graph)
        reversed_graph=load_graph(ORIGINAL/"V3_V1.json")
        self.assertEqual(reversed_graph["original"].removed.sum().item(),30)

    def test_synthetic_families_use_declared_precedence(self):
        for stem in ("SYN-BLD-001","SYN-BRG-001"):
            data=load_graph(EXPANDED/f"{stem}_V0_V1.json")
            self.assertGreater(data["revision_task","declared_precedence","revision_task"].edge_index.shape[1],0)
            self.assertFalse(data.target_eligible.any())

    def test_group_leakage_and_untrained_head_shape(self):
        records=[]
        for stem in ("SYN-BLD-001","SYN-BRG-001"):
            p=EXPANDED/f"{stem}_V0_V1.json"
            records.append((p,json.loads(p.read_bytes())))
        with self.assertRaisesRegex(ValueError,"shared_generation_origin"):
            prepare_splits(records,{"stage3-synthetic-building":"train","stage3-synthetic-bridge":"test"})
        self.assertTrue(all(not row["supervised_eligible"] for row in prepare_splits(records,{})))
        data=load_graph(ORIGINAL/"V1_V2.json")
        with torch.no_grad():
            result=RevisionImpactInterface()(data)
        self.assertEqual(result["element_impact_logits_untrained"].shape,(102,3))
        self.assertFalse(result["eligible"].any())
