import json
from pathlib import Path
from copy import deepcopy
import tempfile
import unittest
from export_pairs import assert_independent_splits, bind_stage, compare_element, load_engine, read_ifc, sha, to_pyg

ROOT=Path(__file__).resolve().parent/"export_final"
def load(name):
    return json.loads((ROOT/(name+".json")).read_bytes())


class Export(unittest.TestCase):
    def test_identical_dimensions_added_removed_storeys_and_labels(self):
        original,v2,v3,reverse = [load(n) for n in ("V1_V1","V1_V2","V1_V3","V3_V1")]
        def features(row):
            return row["submission_features"]
        self.assertTrue(features(original)["identical_bytes"])
        self.assertEqual({e["classification"] for e in features(original)["elements"]},{"identical_source_bytes"})
        self.assertEqual(sum("geometry" in e["changed_fields"] for e in features(v2)["elements"]),30)
        self.assertEqual(sum(e["classification"]=="added_by_guid" for e in features(v3)["elements"]),30)
        self.assertEqual(sum(e["classification"]=="removed_by_guid" for e in features(reverse)["elements"]),30)
        self.assertEqual([len(x["storeys"]) for x in features(v3)["revisions"].values()],[4,5])
        self.assertEqual(v2["deterministic_outputs"]["status"],"archived_deterministic_only")
        self.assertTrue(v3["deterministic_outputs"]["graph_changes"]["dependencies"])
        for record in (original,v2,v3,reverse):
            self.assertEqual(record["independently_reviewed_outcomes"]["labels"],[])
            self.assertTrue(all(v["introduction_stage"] is None for v in features(record)["revisions"].values()))

    def test_metadata_only_and_representation_ambiguity(self):
        original=load("V1_V1")["submission_features"]["elements"][0]["original"]
        edited=deepcopy(original)
        edited["metadata"]["name"]="name-only fixture"
        result=compare_element(original,edited)
        self.assertEqual(result["changed_fields"],["metadata"])
        self.assertEqual(result["geometry_state"],"same_triangulated_surface")
        alternate=deepcopy(original)
        alternate["geometry"]["mesh_sha256"]="different triangulation synthetic control"
        result=compare_element(original,alternate)
        self.assertEqual(result["classification"],"unresolved")
        self.assertEqual(result["geometry_state"],"descriptor_equal_surface_equivalence_unresolved")


    def test_synthetic_ifc_representations_and_metadata(self):
        import ifcopenshell.api
        import ifcopenshell.guid
        run=ifcopenshell.api.run
        guid=ifcopenshell.guid.new()
        points=[(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1)]
        quads=[[3,2,1,0],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]]
        def source(directory, file_name, faces, label):
            model=run("project.create_file",version="IFC4")
            run("root.create_entity",model,ifc_class="IfcProject")
            run("unit.assign_unit",model)
            context=run("context.add_context",model,context_type="Model")
            body=run("context.add_context",model,context_type="Model",context_identifier="Body",
                     target_view="MODEL_VIEW",parent=context)
            obj=run("root.create_entity",model,ifc_class="IfcBuildingElementProxy",name=label)
            obj.GlobalId=guid
            rep=run("geometry.add_mesh_representation",model,context=body,vertices=[points],faces=[faces])
            run("geometry.assign_representation",model,product=obj,representation=rep)
            path=directory/file_name
            model.write(str(path))
            return read_ifc(path,sha(path.read_bytes()))["nodes"][guid]

        with tempfile.TemporaryDirectory() as work:
            directory=Path(work)
            first=source(directory,"quads.ifc",quads,"synthetic")
            metadata=source(directory,"meta.ifc",quads,"metadata-only")
            triangles=[[face[1],face[2],face[3]] for face in quads]+[[face[1],face[3],face[0]] for face in quads]
            second=source(directory,"triangles.ifc",triangles,"synthetic")

        self.assertEqual(compare_element(first,metadata)["changed_fields"],["metadata"])
        equivalent=compare_element(first,second)
        self.assertEqual(equivalent["changed_fields"],[])
        self.assertIn(equivalent["geometry_state"],{"same_triangulated_surface","descriptor_equal_surface_equivalence_unresolved"})
        self.assertAlmostEqual(first["geometry"]["volume_m3"],1.0)
        self.assertAlmostEqual(second["geometry"]["volume_m3"],1.0)

    def test_stage_and_archive_binding(self):
        self.assertIsNone(bind_stage({"ifc_sha256":"x"},"V1",{}))
        with self.assertRaises(ValueError):
            bind_stage({"ifc_sha256":"x"},"V1",{"V1":{"stage":2,"ifc_sha256":"y","evidence_ref":"note"}})
        self.assertEqual(bind_stage({"ifc_sha256":"x"},"V1",{"V1":{"stage":2,"ifc_sha256":"x","evidence_ref":"note"}})["stage"],2)
        r=load("V1_V2")["deterministic_outputs"]
        with self.assertRaises(ValueError):
            load_engine(Path(r["source"]),"a","b") if Path(r["source"]).exists() else self._fake_archive_binding()

    def _fake_archive_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"archive.json"
            p.write_text(json.dumps({"context":{"baseline_sha256":"y","revised_sha256":"z"},"data":{}}))
            load_engine(p,"a","b")

    def test_optional_registered_r0_control(self):
        r0=load("R0_R0")
        self.assertEqual(r0["project_id"],"controlled-r0")
        self.assertTrue(r0["submission_features"]["identical_bytes"])
        self.assertTrue(r0["submission_features"]["elements"])
        assert_independent_splits([("train",load("V1_V2")),("test",r0)])

    def test_project_family_and_digest_leakage(self):
        a,b=load("V1_V2"),load("V1_V3")
        assert_independent_splits([("train",a),("train",b)])
        with self.assertRaisesRegex(ValueError,"project"):
            assert_independent_splits([("train",a),("test",b)])
        b["project_id"]="alias"
        with self.assertRaisesRegex(ValueError,"family"):
            assert_independent_splits([("train",a),("test",b)])
        b["revision_family_id"]="alias"
        with self.assertRaisesRegex(ValueError,"source"):
            assert_independent_splits([("train",a),("test",b)])

    def test_pyg_excludes_outputs_and_targets(self):
        graph=to_pyg(load("V1_V3"))
        self.assertEqual(tuple(graph.x.shape),(132,10))
        self.assertEqual(tuple(graph.edge_index.shape),(2,600))
        self.assertEqual(tuple(graph.original_edge_index.shape),(2,450))
        self.assertFalse(graph.x_valid[:,0].all())
        self.assertNotIn("y",graph)
        self.assertNotIn("deterministic_outputs",graph)


if __name__=="__main__":
    unittest.main(verbosity=2)
