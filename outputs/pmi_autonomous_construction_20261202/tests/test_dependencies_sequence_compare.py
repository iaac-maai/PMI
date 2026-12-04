"""Stage 3 tests: dependencies, phase graph, sequence, compare (hand-built SPEC-shaped inputs)."""
from __future__ import annotations

import copy
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine import compare as cmp_mod  # noqa: E402
from engine import dependencies as dep  # noqa: E402
from engine import phase_graph, sequence  # noqa: E402

ELEMENT_TYPES = {
    "IfcColumn": ["FORM", "REBAR", "INSPECT", "POUR", "CURE", "RELEASE", "STRIP"],
    "IfcBeam": ["TEMP_SUPPORT", "FORM", "REBAR", "INSPECT", "POUR", "CURE", "RELEASE", "STRIP", "TEMP_SUPPORT_REMOVE"],
    "IfcSlab": ["TEMP_SUPPORT", "FORM", "REBAR", "INSPECT", "POUR", "CURE", "RELEASE", "STRIP", "TEMP_SUPPORT_REMOVE"],
}
CORNERS = ["C1", "C2", "C3", "C4"]
BEAMS = {"B1": ("C1", "C2"), "B2": ("C2", "C3"), "B3": ("C3", "C4"), "B4": ("C4", "C1")}


def build(levels=1, scale=1.0, drop=(), contacts_extra=True):
    """S4-like frame (4 columns, 4 beams, 1 slab per level) in SPEC shapes. Returns und, phases, activities."""
    elements, acts, cands, contacts, phases, cont = [], [], [], [], [], []
    nact = lambda: len(acts)  # noqa: E731
    for lv in range(levels):
        p = f"L{lv}"
        z0 = lv * 3.5
        ids = {n: f"{p}{n}" for n in CORNERS + list(BEAMS) + ["S"]}
        ids = {n: g for n, g in ids.items() if n not in {f"{p}{d}" for d in drop} and n not in drop}
        ids = {n: g for n, g in ids.items()}
        gids = {"vert": [], "beam": [], "slab": []}
        for n, g in ids.items():
            cls = "IfcColumn" if n in CORNERS else "IfcBeam" if n in BEAMS else "IfcSlab"
            h = 3.0 if cls == "IfcColumn" else 0.5 if cls == "IfcBeam" else 0.2
            zb = z0 if cls == "IfcColumn" else z0 + 3.0 if cls == "IfcBeam" else z0 + 3.5
            elements.append({"global_id": g, "ifc_class": cls, "name": g, "short_id": g, "z_base_m": zb, "z_top_m": zb + h})
            gids["vert" if cls == "IfcColumn" else "beam" if cls == "IfcBeam" else "slab"].append(g)
            vol = round(scale * (0.09 * h if cls == "IfcColumn" else 0.15 * h if cls == "IfcBeam" else 16.0 * h), 6)
            for t in ELEMENT_TYPES[cls]:
                q = None
                if t == "POUR":
                    q = {"value": vol, "unit": "m3", "basis": "geometry", "classification": "geometry_derived_preview"}
                elif t == "FORM":
                    q = {"value": round(scale * 2 * vol, 6), "unit": "m2", "basis": "geometry", "classification": "geometry_derived_preview"}
                acts.append({"id": f"A-{g}-{t}", "type": t, "name": f"{t} {g}", "phase_id": f"PH-{p}-{cls}",
                             "work_package_id": f"WP-{cls}", "element_ids": [g], "quantity": q,
                             "required_resources": [{"category": "crew", "status": "unresolved"}],
                             "required_inputs": [{"code": "IN1", "description": "x", "status": "missing"}],
                             "qualification_status": "untimed_preview", "duration": None, "schedulable": False})
        k = 0

        def cand(sup, sub):
            nonlocal k
            k += 1
            cid = f"{p}-ct{k}"
            contacts.append({"id": cid, "a": sup, "b": sub, "normal_axis": "z", "area_m2": 0.09, "a_below_b": True, "kind": "horizontal_contact", "evidence": "x"})
            cands.append({"id": f"{p}-sc{k}", "supporting": sup, "supported": sub, "contact_id": cid, "basis": "vertical_contact",
                          "verified": False, "note": "geometric contact; not verified structural support"})
            for t, nm in (("JOINT_PREP", "prep"), ("JOINT_INSPECT", "inspect")):
                acts.append({"id": f"A-{nm}-{sup}-{sub}", "type": t, "name": f"{t} {sup}/{sub}", "phase_id": f"PH-{p}-{'IfcBeam' if sub in [ids.get(b) for b in BEAMS] else 'IfcSlab'}",
                             "work_package_id": "WP-joint", "element_ids": [sup, sub], "quantity": None,
                             "required_resources": [], "required_inputs": [], "qualification_status": "untimed_preview",
                             "duration": None, "schedulable": False})
        for b, (c1, c2) in BEAMS.items():
            if b in ids:
                for c in (c1, c2):
                    if c in ids:
                        cand(ids[c], ids[b])
        if "S" in ids:
            for b in BEAMS:
                if b in ids:
                    cand(ids[b], ids["S"])
        if contacts_extra:
            for i, (b1, b2) in enumerate([("B1", "B2"), ("B2", "B3"), ("B3", "B4"), ("B4", "B1")]):
                if b1 in ids and b2 in ids:
                    contacts.append({"id": f"{p}-side{i}", "a": ids[b1], "b": ids[b2], "normal_axis": "x", "area_m2": 0.075,
                                     "a_below_b": None, "kind": "vertical_contact", "evidence": "beam end contact"})
        for cat, key, cls in (("vertical_structure", "vert", "IfcColumn"), ("horizontal_structure", "beam", "IfcBeam"),
                              ("horizontal_structure", "slab", "IfcSlab")):
            if gids[key]:
                phases.append({"id": f"PH-{p}-{cls}", "name": f"{cls[3:]}s level {lv + 1}", "category": cat, "element_ids": sorted(gids[key]),
                               "storeys": [f"Level {lv + 1}"], "zone": None, "purpose": "x", "predecessors": [], "successors": [],
                               "rationale": "r", "evidence": [], "assumptions": [], "qualification_status": "proposed_requires_engineering_review"})
        if lv > 0:
            cont += [{"id": f"cont-{n}-{lv}", "kind": "column_stack", "element_ids": [f"L{lv - 1}{n}", f"L{lv}{n}"]} for n in CORNERS]
    elements.sort(key=lambda e: (e["z_base_m"], e["ifc_class"], e["name"]))
    und = {"schema_version": "pmi-ifc-understanding/1", "model": {"name": "synthetic", "sha256": "0" * 64},
           "elements": elements, "contacts": contacts, "support_candidates": cands, "continuity": cont, "unsupported": []}
    return und, phases, acts


def make_gen(und, phases, acts, binding=None):
    deps = dep.infer(und, phases, acts, binding)
    ph = phase_graph.derive(phases, acts, deps["edges"])
    wbs = {"nodes": [{"id": f"wp-{p['id']}", "parent_id": None, "level": "work_package", "code": p["id"],
                      "name": p["name"].split(" level")[0], "element_ids": p["element_ids"]} for p in phases]}
    return {"phases": ph, "wbs": wbs, "activities": acts, "dependencies": deps,
            "sequence": sequence.generate(ph, acts, deps["edges"], und), "readiness": {"engineering_status": "pending"},
            "model": und["model"], "unsupported": []}


class TestDependencies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.und, cls.phases, cls.acts = build()
        cls.res = dep.infer(cls.und, cls.phases, cls.acts)

    def test_input_sanity(self):
        self.assertEqual(len(self.acts), 4 * 7 + 5 * 9 + 24)  # 28 column + 5 horizontal*9 + 12 pairs*2 joint acts
        self.assertEqual(len(self.und["support_candidates"]), 12)

    def test_hand_calculated_counts(self):
        # INTRA: 4 columns x 6 + 5 horizontals x 7 = 59 ; TMP: 5 ; SUP: 12 ; RET: 12 ; JNT: 12 x 3 = 36
        self.assertEqual(self.res["checks"]["counts_by_kind"],
                         {"intra_element": 59, "joint": 36, "retention": 12, "support": 12, "temporary_works": 5})
        self.assertEqual(len(self.res["edges"]), 124)
        self.assertEqual(self.res["checks"]["counts_by_status"], {"rule_derived_candidate": 124})

    def test_edge_fields_and_flags(self):
        for e in self.res["edges"]:
            self.assertEqual(e["relation"], "FS")
            self.assertTrue(e["rule_id"] and e["rationale"] and e["evidence"])
            self.assertIsNone(e["lag"])
        c = self.res["checks"]
        self.assertTrue(c["acyclic"] and c["no_duplicates"] and c["no_missing_endpoints"] and c["no_contradictions"])

    def test_specific_edges(self):
        by = {(e["predecessor"], e["successor"]): e for e in self.res["edges"]}
        self.assertEqual(by[("A-L0C1-RELEASE", "A-L0B1-FORM")]["kind"], "support")
        self.assertEqual(by[("A-L0B1-STRIP", "A-L0C1-STRIP")]["kind"], "retention")
        self.assertEqual(by[("A-L0B1-RELEASE", "A-L0B1-TEMP_SUPPORT_REMOVE")]["kind"], "temporary_works")
        self.assertEqual(by[("A-prep-L0C1-L0B1", "A-inspect-L0C1-L0B1")]["rule_id"], "JNT")
        self.assertIn(("A-inspect-L0B1-L0S", "A-L0S-POUR"), by)
        # no chain edge for a column's missing TEMP_SUPPORT, and no edge column FORM predecessor TEMP_SUPPORT
        self.assertNotIn("A-L0C1-TEMP_SUPPORT", {e["predecessor"] for e in self.res["edges"]})

    def test_side_contacts_are_unresolved_not_edges(self):
        kinds = [u for u in self.res["unresolved"] if u["kind"] == "contact_not_support_candidate"]
        self.assertEqual(len(kinds), 4)
        self.assertTrue(all(u["reason"] for u in kinds))
        pairs = {(e["predecessor"], e["successor"]) for e in self.res["edges"]}
        self.assertNotIn(("A-L0B1-RELEASE", "A-L0B2-FORM"), pairs)

    def test_resource_dependencies_are_not_edges(self):
        r = self.res["potential_resource_dependencies"]
        self.assertTrue(r and all(x["status"] == "unresolved" for x in r))
        self.assertTrue(any(x["kind"] == "shared_formwork" for x in r))
        edge_pairs = {(e["predecessor"], e["successor"]) for e in self.res["edges"]}
        self.assertNotIn(("A-L0C1-FORM", "A-L0C2-FORM"), edge_pairs)

    def test_engineering_confirmed_exact_pair_only(self):
        b = {"confirmed_dependencies": [{"predecessor": "L0C1:RELEASE", "successor": "L0B1:FORM"},
                                        {"predecessor": "L0C1:RELEASE", "successor": "L0B3:FORM"}]}  # 2nd: not a derived pair
        r = dep.infer(self.und, self.phases, self.acts, b)
        conf = [e for e in r["edges"] if e["status"] == "engineering_confirmed"]
        self.assertEqual([(e["predecessor"], e["successor"]) for e in conf], [("A-L0C1-RELEASE", "A-L0B1-FORM")])
        self.assertTrue(any(u["kind"] == "confirmed_dependency_not_derived" for u in r["unresolved"]))
        self.assertEqual(len(r["edges"]), 124)

    def test_determinism(self):
        a = json.dumps(dep.infer(*build()), sort_keys=True)
        b = json.dumps(dep.infer(*build()), sort_keys=True)
        self.assertEqual(a, b)
        und, ph, acts = build()
        shuffled = list(reversed(acts))
        self.assertEqual(dep.infer(und, ph, shuffled)["checks"]["deterministic_hash"], self.res["checks"]["deterministic_hash"])
        self.assertEqual(json.dumps(dep.infer(und, ph, shuffled)["edges"], sort_keys=True), json.dumps(self.res["edges"], sort_keys=True))

    def test_cycle_detected_and_named(self):
        edges = [{"id": str(i), "predecessor": p, "successor": s, "kind": "support", "status": "rule_derived_candidate",
                  "rule_id": "SUP", "relation": "FS"} for i, (p, s) in enumerate([("a", "b"), ("b", "c"), ("c", "a")])]
        with self.assertRaises(ValueError) as cm:
            dep.validate_edges(edges, ["a", "b", "c"], {"a": "G1:FORM", "b": "G2:FORM", "c": "G3:FORM"})
        self.assertIn("cycle", str(cm.exception))
        self.assertIn("G1:FORM", str(cm.exception))

    def test_cycle_from_infer_raises(self):
        und, ph, acts = build()
        # create a contradictory support candidate: slab supports a beam while beams support the slab
        und["support_candidates"].append({"id": "bad", "supporting": "L0S", "supported": "L0B1", "contact_id": "x",
                                          "basis": "vertical_contact", "verified": False, "note": "n"})
        with self.assertRaises(ValueError):
            dep.infer(und, ph, acts)

    def test_duplicates_and_missing_endpoint_flagged(self):
        e = {"id": "1", "predecessor": "a", "successor": "b", "kind": "support", "status": "rule_derived_candidate", "rule_id": "SUP", "relation": "FS"}
        c = dep.validate_edges([e, dict(e, id="2")], ["a", "b"])
        self.assertFalse(c["no_duplicates"])
        c = dep.validate_edges([e], ["a"])
        self.assertFalse(c["no_missing_endpoints"])
        # contradiction (reverse pair) is also a 2-cycle: cycle detection raises first
        with self.assertRaises(ValueError):
            dep.validate_edges([e, dict(e, id="3", predecessor="b", successor="a")], ["a", "b"])

    def test_infer_never_emits_duplicates(self):
        pairs = [(e["predecessor"], e["successor"]) for e in self.res["edges"]]
        self.assertEqual(len(pairs), len(set(pairs)))


class TestPhaseGraph(unittest.TestCase):
    def test_cross_phase_links_only(self):
        und, phases, acts = build()
        edges = dep.infer(und, phases, acts)["edges"]
        out = phase_graph.derive(phases, acts, edges)
        self.assertEqual([p["predecessors"] for p in phases], [[]] * len(phases))  # input untouched
        by = {p["id"]: p for p in out}
        self.assertEqual(by["PH-L0-IfcColumn"]["predecessors"], ["PH-L0-IfcBeam"])  # retention edges
        self.assertEqual(by["PH-L0-IfcColumn"]["successors"], ["PH-L0-IfcBeam"])
        self.assertEqual(by["PH-L0-IfcSlab"]["successors"], ["PH-L0-IfcBeam"])
        self.assertEqual(phase_graph.mutual_links(out), [("PH-L0-IfcBeam", "PH-L0-IfcColumn"), ("PH-L0-IfcBeam", "PH-L0-IfcSlab")])

    def test_no_edges_no_links(self):
        und, phases, acts = build()
        out = phase_graph.derive(phases, acts, [])
        self.assertTrue(all(not p["predecessors"] and not p["successors"] for p in out))


class TestSequence(unittest.TestCase):
    def test_hand_calculated_layers_single_element_chain(self):
        # 3 activities in a chain plus an isolated one: layers 0,1,2 and isolated in layer 0
        acts = [{"id": i, "type": t, "phase_id": "P", "element_ids": [g]} for i, t, g in
                [("f", "FORM", "E"), ("r", "REBAR", "E"), ("p", "POUR", "E"), ("x", "FORM", "F")]]
        edges = [{"id": "1", "predecessor": "f", "successor": "r", "kind": "intra_element", "status": "s", "rule_id": "INTRA", "relation": "FS"},
                 {"id": "2", "predecessor": "r", "successor": "p", "kind": "intra_element", "status": "s", "rule_id": "INTRA", "relation": "FS"}]
        und = {"elements": [{"global_id": "E"}, {"global_id": "F"}]}
        s = sequence.generate([{"id": "P"}], acts, edges, und)
        self.assertEqual([l["activity_ids"] for l in s["layers"]], [["f", "x"], ["r"], ["p"]])
        self.assertEqual(s["order"], ["f", "x", "r", "p"])
        self.assertEqual(s["element_timeline"]["E"], {"first_layer": 0, "cast_layer": 2, "released_layer": 2, "last_layer": 2})
        self.assertEqual(s["parallel_groups"], [{"layer": 0, "activity_ids": ["f", "x"]}])
        self.assertEqual(s["phase_spans"], [{"phase_id": "P", "first_layer": 0, "last_layer": 2}])

    def test_frame_sequence_properties(self):
        und, phases, acts = build()
        deps = dep.infer(und, phases, acts)
        s = sequence.generate(phases, acts, deps["edges"], und)
        pos = {a: i for i, a in enumerate(s["order"])}
        layer = {a: l["index"] for l in s["layers"] for a in l["activity_ids"]}
        for e in deps["edges"]:
            self.assertLess(pos[e["predecessor"]], pos[e["successor"]])
            self.assertLess(layer[e["predecessor"]], layer[e["successor"]])
        self.assertEqual(sorted(s["order"]), sorted(a["id"] for a in acts))
        self.assertTrue(s["untimed"])
        self.assertIn("not calendar time", s["interpretation"])
        for g in ("L0C1", "L0B1", "L0S"):
            t = s["element_timeline"][g]
            self.assertLess(t["first_layer"], t["cast_layer"])
            self.assertLess(t["cast_layer"], t["released_layer"])
        # slab is poured after beams are released? beams joint -> slab pour needs beam RELEASE
        self.assertGreater(s["element_timeline"]["L0S"]["cast_layer"], s["element_timeline"]["L0B1"]["released_layer"])
        # exact longest path for column C1 POUR: FORM,REBAR,INSPECT,POUR -> layer 3 (no predecessor from outside)
        self.assertEqual(s["element_timeline"]["L0C1"]["cast_layer"], 3)
        # beam B1 FORM needs C1/C2 RELEASE (layer 5) so FORM layer 6, REBAR 7, INSPECT 8, POUR 9 -> and JNT inspect also precedes
        self.assertEqual(s["element_timeline"]["L0B1"]["cast_layer"], 9)
        json.dumps(s)

    def test_cycle_raises(self):
        acts = [{"id": "a", "type": "FORM", "element_ids": ["E"]}, {"id": "b", "type": "REBAR", "element_ids": ["E"]}]
        edges = [{"id": "1", "predecessor": "a", "successor": "b", "kind": "k", "status": "s", "rule_id": "R", "relation": "FS"},
                 {"id": "2", "predecessor": "b", "successor": "a", "kind": "k", "status": "s", "rule_id": "R", "relation": "FS"}]
        with self.assertRaises(ValueError):
            sequence.generate([], acts, edges, {"elements": []})

    def test_multistorey_stack(self):
        und, phases, acts = build(levels=2)
        deps = dep.infer(und, phases, acts)
        self.assertEqual(len(und["support_candidates"]), 24)
        self.assertEqual(sum(1 for u in deps["unresolved"] if u["kind"] == "continuity_not_ordered"), 4)
        self.assertEqual(len(deps["edges"]), 248)
        s = sequence.generate(phases, acts, deps["edges"], und)
        self.assertEqual(len(s["phase_spans"]), 6)
        again = sequence.generate(phases, acts, deps["edges"], und)
        self.assertEqual(json.dumps(s, sort_keys=True), json.dumps(again, sort_keys=True))


class TestCompare(unittest.TestCase):
    def setUp(self):
        self.a = make_gen(*build())

    def test_identical(self):
        r = cmp_mod.compare(self.a, make_gen(*build()))
        self.assertFalse(r["summary"]["phase_structure_changed"])
        self.assertFalse(r["summary"]["geometry_changed"])
        self.assertEqual(len(r["phases"]["unchanged"]), 3)
        self.assertEqual(r["quantity_changes"], [])
        self.assertEqual(r["dependency_changes"]["added"] + r["dependency_changes"]["removed"], [])

    def test_revision_adds_storey(self):
        b = make_gen(*build(levels=2))
        # ids differ between lv0 of A and B? no: same ids; matching must still work by content
        r = cmp_mod.compare(self.a, b)
        self.assertTrue(r["summary"]["phase_structure_changed"])
        self.assertEqual(len(r["phases"]["added"]), 3)
        self.assertEqual(len(r["phases"]["removed"]), 0)
        self.assertEqual(len(r["phases"]["unchanged"]), 3)
        self.assertEqual(len(r["elements"]["added"]), 9)
        self.assertEqual(len(r["activities"]["added"]), 28 + 45 + 24)
        self.assertEqual(r["quantity_changes"], [])
        self.assertGreater(len(r["dependency_changes"]["added"]), 0)

    def test_matching_ignores_generated_ids(self):
        b = make_gen(*build())
        for p in b["phases"]:
            p["id"] = "NEW-" + p["id"]
        r = cmp_mod.compare(self.a, b)
        self.assertEqual(len(r["phases"]["unchanged"]), 3)
        self.assertFalse(r["summary"]["phase_structure_changed"])

    def test_resize_only_same_phases_changed_quantities(self):
        b = make_gen(*build(scale=1.25))
        r = cmp_mod.compare(self.a, b)
        self.assertFalse(r["summary"]["phase_structure_changed"])
        self.assertTrue(r["summary"]["geometry_changed"])
        self.assertIn("did not", r["summary"]["explanation"])
        self.assertEqual(len(r["phases"]["unchanged"]), 3)
        # 9 POUR + 9 FORM activities changed (4 col + 4 beam + 1 slab)
        self.assertEqual(len(r["quantity_changes"]), 18)
        q = {c["key"]: c for c in r["quantity_changes"]}
        self.assertAlmostEqual(q["L0C1:POUR"]["a"], 0.27)       # 0.09 * 3.0
        self.assertAlmostEqual(q["L0C1:POUR"]["b"], 0.3375)     # x1.25
        self.assertAlmostEqual(q["L0C1:POUR"]["delta"], 0.0675)
        self.assertEqual(r["dependency_changes"]["added"], [])
        self.assertEqual(r["dependency_changes"]["removed"], [])

    def test_removed_element(self):
        b = make_gen(*build(drop=("B4",)))
        r = cmp_mod.compare(self.a, b)
        self.assertEqual(r["elements"]["removed"], ["L0B4"])
        self.assertEqual(len(r["activities"]["removed"]), 9 + 6)  # 9 beam activities + 3 joint pairs (2 col->beam, 1 beam->slab) x 2
        self.assertTrue(r["summary"]["phase_structure_changed"])  # beam deck membership changed
        mod = [m for m in r["phases"]["modified"] if m["changes"].get("elements_removed")]
        self.assertEqual(mod[0]["changes"]["elements_removed"], ["L0B4"])
        self.assertTrue(r["dependency_changes"]["removed"])

    def test_changed_dependency_status(self):
        b = make_gen(*build(), binding={"confirmed_dependencies": [{"predecessor": "L0C1:RELEASE", "successor": "L0B1:FORM"}]})
        r = cmp_mod.compare(self.a, b)
        ch = r["dependency_changes"]["changed"]
        self.assertEqual(len(ch), 1)
        self.assertEqual(ch[0]["key"], ["L0C1:RELEASE", "L0B1:FORM", "support"])
        self.assertEqual(ch[0]["a"]["status"], "rule_derived_candidate")
        self.assertEqual(ch[0]["b"]["status"], "engineering_confirmed")
        self.assertFalse(r["summary"]["phase_structure_changed"])

    def test_resource_and_readiness_changes(self):
        b = make_gen(*build())
        b["activities"][0]["required_inputs"] = [{"code": "IN1", "description": "x", "status": "provided_hypothetical"}]
        b["readiness"] = {"engineering_status": "pending", "extra": 1}
        r = cmp_mod.compare(self.a, b)
        self.assertEqual(len(r["resource_requirement_changes"]), 1)
        self.assertEqual(r["readiness_changes"]["added"], ["extra"])

    def test_json_serialisable_and_input_not_mutated(self):
        before = json.dumps(self.a, sort_keys=True)
        r = cmp_mod.compare(self.a, make_gen(*build(levels=2)))
        json.dumps(r)
        self.assertEqual(before, json.dumps(self.a, sort_keys=True))


S4_V1 = os.path.abspath(os.path.join(ROOT, "..", "..", "research", "teammateA_handover", "latest_speckle_transfer",
                                     "15_S4_Computational_IFC_R2", "ifc", "S4_V1_computational_IFC4.ifc"))


class TestIntegrationS4(unittest.TestCase):
    def test_chain_on_real_s4_v1(self):
        try:
            from engine.activities import generate_activities
            from engine.ifc_understanding import understand
            from engine.phases import generate_phases
            from engine.wbs import build_wbs
        except Exception as exc:  # modules owned by Agents A/B may not exist yet
            self.skipTest(f"Stage 1/2 modules unavailable: {exc!r}")
        if not os.path.exists(S4_V1):
            self.skipTest(f"S4 V1 IFC not found: {S4_V1}")
        und = understand(S4_V1)
        phases = generate_phases(und)
        wbs = build_wbs(und, phases)
        acts = generate_activities(und, phases, wbs)
        r1 = dep.infer(und, phases, acts)
        r2 = dep.infer(und, phases, acts)
        self.assertEqual(r1["checks"]["deterministic_hash"], r2["checks"]["deterministic_hash"])
        self.assertTrue(r1["checks"]["acyclic"] and r1["checks"]["no_duplicates"] and r1["checks"]["no_missing_endpoints"])
        self.assertTrue(r1["edges"])
        self.assertFalse(any(e["status"] == "engineering_confirmed" for e in r1["edges"]))
        ph = phase_graph.derive(phases, acts, r1["edges"])
        seq = sequence.generate(ph, acts, r1["edges"], und)
        self.assertEqual(len(seq["order"]), len(acts))
        gen = {"phases": ph, "wbs": wbs, "activities": acts, "dependencies": r1}
        self.assertFalse(cmp_mod.compare(gen, copy.deepcopy(gen))["summary"]["phase_structure_changed"])


if __name__ == "__main__":
    unittest.main()
