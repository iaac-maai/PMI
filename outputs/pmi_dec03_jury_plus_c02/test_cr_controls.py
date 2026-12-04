"""Developer regression tests for CR-1, CR-2 and CR-3. Not independent acceptance."""
from hashlib import sha256
from pathlib import Path
import re
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import impact
import impact_server
import matching

ROOT = HERE.parents[1]
AHMED = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
S4 = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/ifc/S4_V1_computational_IFC4.ifc"
FRAME = ROOT / "research/teammateA_handover/PMI_Architectural_Validation/01_Baseline_V1/PMI_Frame_V1_IFC4.ifc"


def run(a, b, names=("original.ifc", "revised.ifc")):
    """Run the real assessment in-process on two byte strings."""
    with tempfile.TemporaryDirectory(prefix="pmi-cr-") as folder:
        paths = []
        for index, data in enumerate((a, b)):
            path = Path(folder) / f"input_{index}.ifc"
            path.write_bytes(data)
            paths.append(path)
        digests = [sha256(d).hexdigest() for d in (a, b)]
        return impact_server.compute(paths, list(names), digests, "f" * 32, "t")[1]["data"]


def header_only(data):
    return re.sub(r"(FILE_NAME\(')([^']*)'", r"\1dev-renamed.ifc'", data.decode("latin-1"), count=1).encode("latin-1")


class UnitDistinctions(unittest.TestCase):
    def test_limitation_requires_equal_values_and_equal_diagnostics(self):
        diag = {"original": {"material_structure": "x"}, "revised": {"material_structure": "x"}}
        row = {"diagnostics": diag, "changes": {}, "original_values": {"a": 1}, "revised_values": {"a": 1}, "category": "unresolved"}
        self.assertTrue(matching.is_comparison_limitation(row))
        self.assertFalse(matching.is_comparison_limitation({**row, "revised_values": {"a": 2}}))
        self.assertFalse(matching.is_comparison_limitation({**row, "changes": {"geometry": [{"field": "geometry.x"}]}}))
        self.assertFalse(matching.is_comparison_limitation({**row, "diagnostics": {"original": {"m": "x"}, "revised": {"m": "y"}}}))
        self.assertNotIn("unresolved", matching._row_categories(row))

    def test_added_property_set_is_expanded(self):
        entries = [{"field": "properties.Pset_BeamCommon", "original": None, "revised": {"FireRating": "REI 120"}}]
        self.assertEqual(matching.property_names(entries), {"firerating"})
        row = {"category": "modified", "changes": {"properties": entries}}
        self.assertIn("construction_property", matching._row_categories(row))
        self.assertNotIn("unresolved", matching._row_categories(row))

    def test_unrecognised_property_stays_unresolved_not_suppressed(self):
        entries = [{"field": "properties.Pset_X", "original": None, "revised": {"Zzz": 1}}]
        self.assertIn("unresolved", matching._row_categories({"category": "modified", "changes": {"properties": entries}}))

    def test_interface_only_is_not_an_element_change(self):
        row = {"category": "physical_interface", "classification": impact.DIRECT}
        row["impact_kind"] = impact.impact_kind(row)
        self.assertEqual(row["impact_kind"], "INTERFACE_CHANGE")
        self.assertEqual(impact.phase_state(row), impact.INTERFACE)
        self.assertEqual(impact.impact_kind({"category": "dimensional", "classification": impact.DIRECT}), "DIRECT_ELEMENT_GEOMETRY")
        self.assertEqual(impact.impact_kind({"category": "construction_property", "classification": impact.DIRECT}), "DIRECT_ELEMENT_SEMANTIC")
        self.assertEqual(impact.impact_kind({"category": "x", "classification": impact.UPSTREAM}), "UPSTREAM_REASSESSMENT")
        self.assertEqual(impact.impact_kind({"category": "added", "classification": impact.DIRECT}), "ADDED_SCOPE")

    def test_activity_accounting_counts_retained_activity_once(self):
        diff = {"activities": {"mappings": {"b1": "r1"}, "added": [{"id": "r9"}], "removed": []}}
        graphs = {"baseline": {"activities": [{"id": "b1"}]}, "revised": {"activities": [{"id": "r1"}, {"id": "r9"}]}}
        rows = [
            {"revision": "baseline", "activity_ids": ["b1"], "impact_kind": "UPSTREAM_REASSESSMENT", "element_ids": ["e"], "phase_ids": ["p"], "source_element_id": None},
            {"revision": "revised", "activity_ids": ["r1", "r9"], "impact_kind": "DIRECT_ELEMENT_GEOMETRY", "element_ids": ["e"], "phase_ids": ["q"], "source_element_id": "e"},
            {"revision": "revised", "activity_ids": ["r1"], "impact_kind": "INTERFACE_CHANGE", "element_ids": ["e"], "phase_ids": ["q"], "source_element_id": None},
        ]
        acc = impact.activity_accounting(rows, diff, graphs)
        self.assertEqual(acc["attribution_records"], 3)
        self.assertEqual(acc["unique_affected_activities"], 2)
        self.assertEqual(acc["unique_affected_activities_by_scope"], {"retained": 1, "revised_only": 1})
        self.assertEqual(acc["by_primary_kind"], {"DIRECT_ELEMENT_GEOMETRY": 2})
        self.assertEqual(acc["activities_with_multiple_kinds"], 1)


@unittest.skipUnless(AHMED.exists() and S4.exists() and FRAME.exists(), "demonstration models unavailable")
class RealModelControls(unittest.TestCase):
    def test_identical_and_renamed_byte_identical(self):
        data = (AHMED / "PMI_Multistorey_V1.ifc").read_bytes()
        out = run(data, data, ("a.ifc", "renamed_copy.ifc"))
        self.assertEqual(out["counts"]["total"], 0)
        self.assertTrue(out["identical_bytes"])

    def test_cr1_header_only_frame_is_not_a_revision(self):
        data = FRAME.read_bytes()
        out = run(data, header_only(data))
        self.assertEqual(out["counts"]["total"], 0)
        self.assertEqual(out["counts"]["affected_phases"], 0)
        self.assertGreater(len(out["readiness"]["comparison_limitations"]), 0)
        self.assertEqual(out["architectural_changes"], [])

    def test_cr2_lost_engineering_binding_is_not_a_revision(self):
        data = S4.read_bytes()
        modified = data.decode("latin-1").replace("S4_V1", "S4_Vx_renamed", 1).encode("latin-1")
        out = run(data, modified)
        self.assertEqual(out["counts"]["total"], 0)
        change = out["readiness"]["engineering_binding_change"]
        self.assertEqual(change["classification"], "ENGINEERING_BINDING_CHANGE_NOT_A_REVISION_IMPACT")
        self.assertTrue(change["baseline_bound"])
        self.assertFalse(change["revised_bound"])

    def test_genuine_revision_still_detected_with_cr3_distinctions(self):
        out = run((AHMED / "PMI_Multistorey_V1.ifc").read_bytes(), (AHMED / "PMI_Multistorey_V2.ifc").read_bytes())
        acc = out["activity_accounting"]
        self.assertGreater(acc["attribution_records"], acc["unique_affected_activities"])
        self.assertEqual(out["counts"]["unique_affected_activities"], acc["unique_affected_activities"])
        direct_phases = [p for p in out["phases"] if p["status"] == impact.DIRECT]
        for phase in direct_phases:
            self.assertTrue(phase["direct_element_ids"] or "GENERATED_GRAPH_CHANGE" in phase["impact_kinds"], phase["name"])
        for phase in out["phases"]:
            if phase["status"] == impact.INTERFACE:
                self.assertEqual(phase["direct_element_ids"], [])
                self.assertNotIn("DIRECT_ELEMENT_GEOMETRY", phase["impact_kinds"])

    def test_additional_storey_counts_added_scope(self):
        out = run((AHMED / "PMI_Multistorey_V1.ifc").read_bytes(), (AHMED / "PMI_Multistorey_V3.ifc").read_bytes())
        totals = out["activity_accounting"]["activity_totals"]
        self.assertEqual(totals["added"], totals["revised"] - totals["baseline"])
        self.assertEqual(out["counts"]["new_phases"], 2)
        self.assertEqual(out["activity_accounting"]["unique_affected_activities_by_scope"].get("revised_only"), totals["added"])


if __name__ == "__main__":
    unittest.main()
