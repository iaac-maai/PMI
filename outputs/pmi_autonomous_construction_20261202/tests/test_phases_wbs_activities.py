import copy
import hashlib
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine import knowledge_library as kl  # noqa: E402
from engine.activities import generate_activities  # noqa: E402
from engine.phases import generate_phases  # noqa: E402
from engine.wbs import attach_activities, build_wbs  # noqa: E402

TOL = 0.05
VERTICAL = ("IfcColumn", "IfcWall")
PLAUSIBLE = {("IfcFooting", "IfcColumn"), ("IfcFooting", "IfcWall"), ("IfcColumn", "IfcBeam"),
             ("IfcColumn", "IfcSlab"), ("IfcWall", "IfcBeam"), ("IfcWall", "IfcSlab"), ("IfcBeam", "IfcSlab")}


class Builder:
    """Hand-built understanding dict (mirrors the SPEC stage-1 shape)."""

    def __init__(self, name):
        self.name = name
        self.els = []
        self.unsupported = []
        self.storeys = []

    def add(self, cls, name, p0, dims, storey=None, **extra):
        gid = f"{name}-gid"
        x, y, z = p0
        dx, dy, dz = dims
        vol = dx * dy * dz
        e = {"global_id": gid, "ifc_class": cls, "name": name, "short_id": name,
             "orientation": "vertical" if cls in VERTICAL else "horizontal",
             "material": {"names": ["C30/37"], "category": "concrete", "supported": True},
             "storey_global_id": storey and f"st-{storey}", "storey_name": storey,
             "bbox": {"min": [x, y, z], "max": [x + dx, y + dy, z + dz]},
             "dims_m": {"x": dx, "y": dy, "z": dz}, "z_base_m": z, "z_top_m": z + dz,
             "quantities": {"net_volume_m3_authored": None, "authored_source": None,
                            "volume_m3_geometry": vol, "surface_area_m2_geometry": 2 * (dx * dy + dx * dz + dy * dz)},
             "geometry": {"status": "ok", "triangles": 12, "mesh": None, "error": None}}
        e.update(extra)
        self.els.append(e)
        return gid

    def build(self):
        els = sorted(self.els, key=lambda e: (e["z_base_m"], e["ifc_class"], e["name"], e["global_id"]))
        sha = hashlib.sha256(self.name.encode()).hexdigest()
        contacts, cands = [], []
        for i, a in enumerate(els):
            for b in els[i + 1:]:
                for ax in range(3):
                    o = [k for k in range(3) if k != ax]
                    area = 1.0
                    for k in o:
                        ov = min(a["bbox"]["max"][k], b["bbox"]["max"][k]) - max(a["bbox"]["min"][k], b["bbox"]["min"][k])
                        area *= max(ov, 0.0)
                    if area <= 1e-4:
                        continue
                    for lo, hi in ((a, b), (b, a)):
                        if abs(lo["bbox"]["max"][ax] - hi["bbox"]["min"][ax]) <= TOL:
                            cid = f"c-{lo['name']}-{hi['name']}-{'xyz'[ax]}"
                            contacts.append({"id": cid, "a": lo["global_id"], "b": hi["global_id"],
                                             "normal_axis": "xyz"[ax], "area_m2": area, "a_below_b": ax == 2 or None,
                                             "kind": "horizontal_contact" if ax == 2 else "vertical_contact",
                                             "evidence": "hand-built"})
                            if ax == 2 and (lo["ifc_class"], hi["ifc_class"]) in PLAUSIBLE:
                                cands.append({"id": "s-" + cid[2:], "supporting": lo["global_id"],
                                              "supported": hi["global_id"], "contact_id": cid,
                                              "basis": "vertical_contact", "verified": False,
                                              "note": "geometric contact; not verified structural support"})
        verts = [e for e in els if e["orientation"] == "vertical"]
        lifts = {}
        for e in verts:
            lifts.setdefault((round(e["z_base_m"], 2), round(e["z_top_m"], 2)), []).append(e["global_id"])
        decks = {}
        for e in els:
            if e["orientation"] == "horizontal" and e["ifc_class"] != "IfcFooting" or e["ifc_class"] == "IfcFooting":
                decks.setdefault(round(e["z_base_m"], 2), []).append(e["global_id"])
        storeys = {}
        for e in els:
            if e["storey_name"]:
                storeys[e["storey_global_id"]] = {"global_id": e["storey_global_id"], "name": e["storey_name"],
                                                  "elevation_m": e["z_base_m"] if e["orientation"] == "vertical" else None}
        # storey elevation = lowest vertical base declared in that storey
        for sid, s in storeys.items():
            zs = [e["z_base_m"] for e in els if e["storey_global_id"] == sid and e["orientation"] == "vertical"]
            s["elevation_m"] = min(zs) if zs else 0.0
        return {
            "schema_version": "pmi-ifc-understanding/1",
            "model": {"name": self.name, "sha256": sha, "schema": "IFC4", "bytes": 1,
                      "ifc_project_global_id": "p", "unit": "m"},
            "storeys": sorted(storeys.values(), key=lambda s: s["global_id"]),
            "elements": els, "unsupported": self.unsupported,
            "levels": {"tolerance_m": TOL,
                       "decks": [{"id": f"d{i}", "z_base_m": z, "z_top_m": max(e["z_top_m"] for e in els if e["global_id"] in g),
                                  "element_ids": sorted(g)} for i, (z, g) in enumerate(sorted(decks.items()))],
                       "lifts": [{"id": f"l{i}", "z_base_m": k[0], "z_top_m": k[1], "element_ids": sorted(g)}
                                 for i, (k, g) in enumerate(sorted(lifts.items()))]},
            "foundation_present": any(e["ifc_class"] == "IfcFooting" for e in els),
            "contacts": sorted(contacts, key=lambda c: c["id"]),
            "support_candidates": sorted(cands, key=lambda c: c["id"]),
            "continuity": [], "diagnostics": [],
        }


def s4_like(storey_names=("Level 1", "Level 1")):
    b = Builder("s4_like")
    cols = [b.add("IfcColumn", f"C{i}", (x, y, 0.0), (0.4, 0.4, 3.0), storey_names[0])
            for i, (x, y) in enumerate([(0, 0), (3.6, 0), (0, 3.6), (3.6, 3.6)], 1)]
    b.add("IfcBeam", "B1", (0, 0.05, 3.0), (4.0, 0.3, 0.5), storey_names[1])
    b.add("IfcBeam", "B2", (0, 3.65, 3.0), (4.0, 0.3, 0.5), storey_names[1])
    b.add("IfcBeam", "B3", (0.05, 0.35, 3.0), (0.3, 3.3, 0.5), storey_names[1])
    b.add("IfcBeam", "B4", (3.65, 0.35, 3.0), (0.3, 3.3, 0.5), storey_names[1])
    b.add("IfcSlab", "S1", (0, 0, 3.5), (4.0, 4.0, 0.2), storey_names[1])
    return b.build(), cols


def single_level_two_bays():
    b = Builder("two_bays")
    for bay, x0 in (("A", 0.0), ("B", 10.0)):
        b.add("IfcColumn", f"C{bay}1", (x0, 0, 0), (0.4, 0.4, 3.0), "Ground")
        b.add("IfcColumn", f"C{bay}2", (x0 + 3.6, 0, 0), (0.4, 0.4, 3.0), "Ground")
        b.add("IfcBeam", f"B{bay}", (x0, 0, 3.0), (4.0, 0.4, 0.5), "Ground")
        b.add("IfcSlab", f"S{bay}", (x0, 0, 3.5), (4.0, 3.0, 0.2), "Ground")
    return b.build()


def multistorey_core(storey_of=None):
    b = Builder("multistorey_core")
    st = storey_of or (lambda lvl: f"Level {lvl}")
    for i, (x, y) in enumerate([(0, 0), (11.6, 0), (0, 11.6), (11.6, 11.6)], 1):
        b.add("IfcFooting", f"F{i}", (x - 0.3, y - 0.3, -0.6), (1.0, 1.0, 0.6), st(1))
    for lvl in (1, 2, 3):
        z = (lvl - 1) * 3.3
        for i, (x, y) in enumerate([(0, 0), (11.6, 0), (0, 11.6), (11.6, 11.6)], 1):
            b.add("IfcColumn", f"C{lvl}{i}", (x, y, z), (0.4, 0.4, 3.0), st(lvl))
        for nm, p0, d in (("A", (5.5, 5.5), (3.0, 0.25)), ("C", (5.5, 8.25), (3.0, 0.25)),
                          ("B", (8.25, 5.75), (0.25, 2.5)), ("D", (5.5, 5.75), (0.25, 2.5))):
            b.add("IfcWall", f"W{lvl}{nm}", (p0[0], p0[1], z), (d[0], d[1], 3.0), st(lvl))
        b.add("IfcSlab", f"S{lvl}", (0, 0, z + 3.0), (12.0, 12.0, 0.3), st(lvl))
    return b.build()


def steel_beam_model():
    b = Builder("steel_beam")
    for i, (x, y) in enumerate([(0, 0), (6, 0), (0, 6), (6, 6)], 1):
        b.add("IfcColumn", f"C1{i}", (x, y, 0), (0.4, 0.4, 3.0), "L1")
    b.add("IfcSlab", "S1", (0, 0, 3.0), (6.4, 6.4, 0.3), "L1")
    for i, (x, y) in enumerate([(1, 1), (4, 1), (1, 4), (4, 4)], 1):
        b.add("IfcColumn", f"C2{i}", (x, y, 3.3), (0.4, 0.4, 3.0), "L2")
    b.add("IfcSlab", "S2", (1, 1, 6.3), (3.4, 3.4, 0.3), "L2")
    und = b.build()
    und["unsupported"] = [{"global_id": "sb-gid", "ifc_class": "IfcBeam", "name": "SB1",
                           "reason": "non-concrete structural material (steel)"}]
    return und


def run(und, binding=None):
    ph = generate_phases(und)
    wbs = build_wbs(und, ph)
    acts = generate_activities(und, ph, wbs, binding)
    return ph, wbs, acts


def names(ph):
    return [p["name"] for p in ph]


class TestLibrary(unittest.TestCase):
    def test_library_shape(self):
        self.assertEqual(kl.LIBRARY_VERSION, "pmi-rc-rules/0.1")
        for rid, r in kl.RULES.items():
            self.assertEqual(rid, r["id"])
            for k in ("title", "applies_to", "description", "source"):
                self.assertTrue(r[k])
        for t, tpl in kl.ACTIVITY_TEMPLATES.items():
            self.assertIn("ACT-" + t, kl.RULES)
            for c in tpl["inputs"]:
                self.assertIn(c, kl.REQUIRED_INPUTS)

    def test_required_input_catalogue_per_type(self):
        T = kl.ACTIVITY_TEMPLATES
        self.assertEqual(T["FORM"]["inputs"], ["productivity_formwork", "crew_composition", "formed_area"])
        self.assertEqual(T["REBAR"]["inputs"], ["reinforcement_quantity", "productivity_rebar"])
        self.assertEqual(T["POUR"]["inputs"], ["concrete_specification", "supply_and_placement_rate"])
        self.assertEqual(T["CURE"]["inputs"], ["curing_basis"])
        self.assertEqual(T["RELEASE"]["inputs"], ["strength_release_criterion"])
        self.assertEqual(T["STRIP"]["inputs"], ["removal_productivity", "striking_criterion"])
        self.assertEqual(T["INSPECT"]["inputs"], ["inspection_basis"])
        self.assertEqual(T["JOINT_PREP"]["inputs"], ["joint_method", "inspection_basis"])
        self.assertEqual(T["JOINT_INSPECT"]["inputs"], ["joint_method", "inspection_basis"])
        self.assertEqual(T["TEMP_SUPPORT"]["inputs"], ["temporary_works_design"])


class TestS4Like(unittest.TestCase):
    def setUp(self):
        self.und, self.cols = s4_like()
        self.ph, self.wbs, self.acts = run(self.und)

    def test_phases(self):
        self.assertEqual(names(self.ph), ["Vertical structure", "Horizontal structure"])
        self.assertEqual([p["category"] for p in self.ph], ["vertical_structure", "horizontal_structure"])
        self.assertEqual(len(self.ph[0]["element_ids"]), 4)
        self.assertEqual(len(self.ph[1]["element_ids"]), 5)
        self.assertFalse(any(p["category"] in ("foundation", "roof_top_deck", "structural_core") for p in self.ph))
        self.assertFalse(any("cycle" in p for p in self.ph))
        self.assertTrue(all(p["zone"] is None for p in self.ph))
        self.assertTrue(all(p["predecessors"] == [] and p["successors"] == [] for p in self.ph))
        self.assertIn("z_base 0.000 m to z_top 3.000 m", self.ph[0]["evidence"][1])

    def test_activity_counts_hand_calculated(self):
        from collections import Counter
        c = Counter(a["type"] for a in self.acts)
        # 9 elements x 7 base types; TEMP_SUPPORT(+REMOVE) for 4 beams + 1 slab above grade 0
        for t in ("FORM", "REBAR", "INSPECT", "POUR", "CURE", "RELEASE", "STRIP"):
            self.assertEqual(c[t], 9, t)
        self.assertEqual(c["TEMP_SUPPORT"], 5)
        self.assertEqual(c["TEMP_SUPPORT_REMOVE"], 5)
        self.assertEqual(c["EMBED"], 0)
        by = {e["global_id"]: e for e in self.und["elements"]}
        for a in self.acts:
            if a["type"] in ("TEMP_SUPPORT", "TEMP_SUPPORT_REMOVE"):
                self.assertIn(by[a["element_ids"][0]]["ifc_class"], ("IfcBeam", "IfcSlab"))

    def test_joints_only_across_phases(self):
        phase_of = {g: p["id"] for p in self.ph for g in p["element_ids"]}
        cross = [s for s in self.und["support_candidates"] if phase_of[s["supporting"]] != phase_of[s["supported"]]]
        same = [s for s in self.und["support_candidates"] if phase_of[s["supporting"]] == phase_of[s["supported"]]]
        self.assertTrue(cross and same)  # beam->slab pairs are within one phase
        for t in ("JOINT_PREP", "JOINT_INSPECT"):
            js = [a for a in self.acts if a["type"] == t]
            self.assertEqual(len(js), len(cross))
            for a in js:
                self.assertIn(a["interface"]["support_candidate_id"], {s["id"] for s in cross})
                self.assertFalse(a["interface"]["verified"])
                self.assertEqual(len(a["element_ids"]), 2)

    def test_quantities_and_untimed(self):
        by = {a["element_ids"][0]: a for a in self.acts if a["type"] == "POUR"}
        col = self.cols[0]
        self.assertAlmostEqual(by[col]["quantity"]["value"], 0.4 * 0.4 * 3.0, places=6)  # 0.48
        self.assertEqual(by[col]["quantity"]["unit"], "m3")
        self.assertEqual(by[col]["quantity"]["classification"], "geometry_derived_preview")
        slab = [a for a in self.acts if a["type"] == "POUR" and a["name"].endswith("S1")][0]
        self.assertAlmostEqual(slab["quantity"]["value"], 3.2, places=6)
        for a in self.acts:
            self.assertIsNone(a["duration"])
            self.assertFalse(a["schedulable"])
            self.assertEqual(a["qualification_status"], "untimed_preview")
            self.assertTrue(all(r["status"] == "unresolved" for r in a["required_resources"]))
            self.assertTrue(all(i["status"] == "missing" for i in a["required_inputs"]))
            for k in ("cost", "start", "finish", "date", "calendar"):
                self.assertNotIn(k, a)
            if a["type"] not in ("POUR", "CURE"):
                self.assertIsNone(a["quantity"])
            if a["type"] == "FORM":
                self.assertIn("NOT computed", a["rationale"])

    def test_traceability_and_rules(self):
        for p in self.ph:
            self.assertIn(p["source_rule"], kl.RULES)
            self.assertTrue(p["rationale"] and p["evidence"] and p["assumptions"])
            self.assertEqual(p["qualification_status"], "proposed_requires_engineering_review")
        for a in self.acts:
            self.assertIn(a["source_rule"], kl.RULES)
            self.assertTrue(a["rationale"] and a["evidence"] and a["assumptions"])
        for n in self.wbs["nodes"]:
            self.assertIn(n["source_rule"], kl.RULES)
            self.assertTrue(n["rationale"] and n["evidence"] and n["assumptions"])
        wp_ids = {n["id"] for n in self.wbs["nodes"] if n["level"] == "work_package"}
        self.assertTrue(all(a["work_package_id"] in wp_ids for a in self.acts))
        self.assertTrue(all(a["phase_id"] in {p["id"] for p in self.ph} for a in self.acts))

    def test_wbs_and_attach(self):
        lv = [n["level"] for n in self.wbs["nodes"]]
        self.assertEqual(lv.count("project"), 1)
        self.assertEqual(lv.count("phase"), 2)
        self.assertEqual(lv.count("zone"), 0)
        # WPs: column | beam | slab (beam+slab in one phase but distinct classes) -> 3
        self.assertEqual(lv.count("work_package"), 3)
        self.assertEqual(self.wbs["tree"]["level"], "project")
        w2 = attach_activities(self.wbs, self.acts)
        self.assertEqual(len([n for n in w2["nodes"] if n["level"] == "activity"]), len(self.acts))
        self.assertEqual(len([n for n in self.wbs["nodes"] if n["level"] == "activity"]), 0)

        def count(t):
            return 1 + sum(count(c) for c in t["children"])
        self.assertEqual(count(w2["tree"]), len(w2["nodes"]))
        ids = {n["id"] for n in w2["nodes"]}
        self.assertEqual(len(ids), len(w2["nodes"]))
        for n in w2["nodes"]:
            if n["level"] == "activity":
                par = next(m for m in w2["nodes"] if m["id"] == n["parent_id"])
                self.assertEqual(par["level"], "element_group")

    def test_deterministic(self):
        und2 = copy.deepcopy(self.und)
        ph2, wbs2, acts2 = run(und2)
        self.assertEqual(json.dumps([self.ph, self.wbs, self.acts], sort_keys=True),
                         json.dumps([ph2, wbs2, acts2], sort_keys=True))
        shuffled = copy.deepcopy(self.und)
        shuffled["elements"].reverse()
        ph3, _, acts3 = run(shuffled)
        self.assertEqual([p["id"] for p in ph3], [p["id"] for p in self.ph])
        self.assertEqual([a["id"] for a in acts3], [a["id"] for a in self.acts])

    def test_storey_labels_never_drive_phases(self):
        und, _ = s4_like(("Ground", "Roof"))  # different storey names, same geometry
        ph, _, _ = run(und)
        self.assertEqual(names(ph), ["Vertical structure", "Horizontal structure"])
        self.assertEqual(ph[0]["storeys"], ["Ground"])


class TestBinding(unittest.TestCase):
    def test_binding_only_supplied_items_bound(self):
        und, cols = s4_like()
        ph = generate_phases(und)
        wbs = build_wbs(und, ph)
        eq = {cols[0]: {"net_concrete": {"value": 0.5, "unit": "m3", "classification": "calculated",
                                          "approval_state": "PENDING"},
                        "formed_area": {"value": 4.8, "unit": "m2", "classification": "hypothetical",
                                        "approval_state": "PENDING"}}}
        binding = {"registered": "s4", "revision": "V1", "engineering_status": "pending",
                   "missing_input_codes": ["curing_basis", "productivity_formwork"],
                   "provided_inputs": {"element_quantities": eq, "workforce_declared_for_hypothetical_crew": True,
                                       "concrete_specification": "C30/37"}}
        acts = generate_activities(und, ph, wbs, binding)
        bound = [(a["element_ids"][0], a["type"]) for a in acts if a["quantity"] and
                 a["quantity"]["classification"] == "engineering_bound"]
        self.assertEqual(sorted(bound), sorted([(cols[0], "POUR"), (cols[0], "CURE"), (cols[0], "FORM"),
                                                (cols[0], "STRIP")]))
        pour = [a for a in acts if a["type"] == "POUR" and a["element_ids"] == [cols[0]]][0]
        self.assertEqual(pour["quantity"]["value"], 0.5)
        self.assertEqual(pour["quantity"]["approval_state"], "PENDING")
        other = [a for a in acts if a["type"] == "POUR" and a["element_ids"] != [cols[0]]][0]
        self.assertEqual(other["quantity"]["classification"], "geometry_derived_preview")
        st = {(a["type"], i["code"]): i["status"] for a in acts if a["element_ids"] == [cols[0]]
              for i in a["required_inputs"]}
        self.assertEqual(st[("CURE", "curing_basis")], "missing")
        self.assertEqual(st[("FORM", "productivity_formwork")], "missing")
        self.assertEqual(st[("FORM", "crew_composition")], "provided_hypothetical")
        self.assertEqual(st[("FORM", "formed_area")], "provided_hypothetical")
        self.assertEqual(st[("POUR", "concrete_specification")], "provided_hypothetical")
        self.assertEqual(st[("POUR", "supply_and_placement_rate")], "missing")
        self.assertEqual(st[("REBAR", "reinforcement_quantity")], "missing")
        for a in acts:
            self.assertIsNone(a["duration"])
            self.assertFalse(a["schedulable"])

    def test_no_binding_attaches_nothing(self):
        und, _ = s4_like()
        _, _, acts = run(und)
        self.assertFalse(any(a["quantity"] and a["quantity"]["classification"] == "engineering_bound" for a in acts))


class TestBuildingsDiffer(unittest.TestCase):
    def test_two_bays_zones(self):
        und = single_level_two_bays()
        ph, wbs, acts = run(und)
        self.assertEqual(sorted(names(ph)), ["Horizontal structure - zone Z1", "Horizontal structure - zone Z2",
                                             "Vertical structure - zone Z1", "Vertical structure - zone Z2"])
        self.assertEqual(sorted(p["zone"] for p in ph), ["Z1", "Z1", "Z2", "Z2"])
        for p in ph:
            self.assertEqual(p["source_rule"], "PH-ZONE")
            self.assertTrue(any("plan-disconnected" in e for e in p["evidence"]))
        z1 = [p for p in ph if p["zone"] == "Z1"]
        self.assertTrue(all(g.startswith(("CA", "BA", "SA")) for p in z1 for g in p["element_ids"]))
        self.assertEqual(len(ph), 4)
        self.assertFalse(any(p["category"] in ("foundation", "roof_top_deck") for p in ph))
        self.assertEqual(len([n for n in wbs["nodes"] if n["level"] == "zone"]), 4)

    def test_single_level_has_no_floor_phases_and_no_zones_when_connected(self):
        und, _ = s4_like()
        ph = generate_phases(und)
        self.assertFalse(any("lift 1" in p["name"] or "above lift" in p["name"] for p in ph))

    def test_multistorey(self):
        und = multistorey_core()
        ph, wbs, acts = run(und)
        self.assertEqual(names(ph), ["Foundation", "Structural core", "Vertical structure - lift 1",
                                     "Horizontal structure above lift 1", "Vertical structure - lift 2",
                                     "Horizontal structure above lift 2", "Vertical structure - lift 3",
                                     "Roof / top deck"])
        cat = {p["name"]: p for p in ph}
        self.assertEqual(len(cat["Foundation"]["element_ids"]), 4)
        self.assertEqual(len(cat["Structural core"]["element_ids"]), 12)
        self.assertEqual(len(cat["Vertical structure - lift 1"]["element_ids"]), 4)  # walls moved to the core
        self.assertEqual(cat["Roof / top deck"]["category"], "roof_top_deck")
        cycles = [p.get("cycle") for p in ph if p["category"] in ("vertical_structure", "horizontal_structure", "roof_top_deck")]
        self.assertTrue(all(c and c["of"] == 3 for c in cycles))
        self.assertEqual(sorted({c["repetition"] for c in cycles}), [1, 2, 3])
        self.assertEqual(len({c["cycle_id"] for c in cycles}), 1)
        self.assertNotIn("cycle", cat["Foundation"])
        # temp supports: 3 slabs above grade 0; footings and verticals excluded
        ts = [a for a in acts if a["type"] == "TEMP_SUPPORT"]
        self.assertEqual(len(ts), 3)
        # joints: columns/walls <-> slab and footing->column cross phases
        phase_of = {g: p["id"] for p in ph for g in p["element_ids"]}
        cross = [s for s in und["support_candidates"] if phase_of[s["supporting"]] != phase_of[s["supported"]]]
        self.assertEqual(len([a for a in acts if a["type"] == "JOINT_PREP"]), len(cross))
        self.assertTrue(any(s["supporting"].startswith("F") for s in cross))
        # footing grouped: 4 footings at z=-0.6 are not above grade
        self.assertFalse(any(a["element_ids"][0].startswith("F") for a in ts))
        w2 = attach_activities(wbs, acts)
        self.assertEqual(len([n for n in w2["nodes"] if n["level"] == "activity"]), len(acts))

    def test_repeat_needs_matching_footprint(self):
        und = steel_beam_model()
        ph, _, _ = run(und)
        self.assertFalse(any("cycle" in p for p in ph))

    def test_steel_beam_unsupported(self):
        und = steel_beam_model()
        ph, wbs, acts = run(und)
        self.assertEqual(names(ph), ["Vertical structure - lift 1", "Horizontal structure above lift 1",
                                     "Vertical structure - lift 2", "Roof / top deck"])
        self.assertFalse(any("sb-gid" in p["element_ids"] for p in ph))
        self.assertFalse(any("sb-gid" in a["element_ids"] for a in acts))
        proj = wbs["nodes"][0]
        self.assertTrue(any("1 unsupported" in e and "SB1" in e for e in proj["evidence"]))

    def test_structures_all_differ(self):
        sets = [tuple(names(generate_phases(u))) for u in
                (s4_like()[0], single_level_two_bays(), multistorey_core(), steel_beam_model())]
        self.assertEqual(len(set(sets)), 4)

    def test_all_rules_exist_everywhere(self):
        for u in (s4_like()[0], single_level_two_bays(), multistorey_core(), steel_beam_model()):
            ph, wbs, acts = run(u)
            for item in ph + wbs["nodes"] + acts:
                self.assertIn(item["source_rule"], kl.RULES)

    def test_storey_disagreement_recorded(self):
        und = multistorey_core(storey_of=lambda lvl: "Level 1")  # three lifts, one declared storey
        ph = generate_phases(und)
        lift2 = [p for p in ph if p["name"] == "Vertical structure - lift 2"][0]
        self.assertTrue(any("STOREY/GEOMETRY DISAGREEMENT" in e for e in lift2["evidence"]))
        # phase structure unchanged versus consistent storeys
        self.assertEqual(names(ph), names(generate_phases(multistorey_core())))

    def test_same_base_different_tops_is_one_level(self):
        b = Builder("same_base")
        b.add("IfcColumn", "C1", (0, 0, 0), (0.4, 0.4, 3.0), "L1")
        b.add("IfcWall", "W1", (1, 0, 0), (3.0, 0.2, 2.8), "L1")
        b.add("IfcSlab", "S1", (0, 0, 2.8), (4.0, 3.0, 0.2), "L1")
        und = b.build()
        self.assertEqual(len(und["levels"]["lifts"]), 2)  # stage-1 clusters by (base, top)
        ph = generate_phases(und)
        self.assertEqual(names(ph), ["Vertical structure", "Horizontal structure"])
        self.assertFalse(any(p["category"] == "roof_top_deck" for p in ph))

    def test_core_wall_stack_does_not_create_extra_lifts(self):
        und = multistorey_core()
        # a continuous core wall stack (taller than any column lift) must not add a lift or a ground phase
        ph = generate_phases(und)
        self.assertEqual(len([p for p in ph if p["category"] == "vertical_structure"]), 3)
        self.assertFalse(any(p["name"].startswith("Ground-level") for p in ph))

    def test_embedded_only_with_evidence(self):
        und, cols = s4_like()
        und2 = copy.deepcopy(und)
        for e in und2["elements"]:
            if e["global_id"] == cols[0]:
                e["embedded_items"] = [{"kind": "anchor plate"}]
        _, _, acts = run(und2)
        emb = [a for a in acts if a["type"] == "EMBED"]
        self.assertEqual([a["element_ids"] for a in emb], [[cols[0]]])

    def test_no_footing_no_foundation_even_if_flagged_absent(self):
        und = multistorey_core()
        und2 = copy.deepcopy(und)
        und2["elements"] = [e for e in und2["elements"] if e["ifc_class"] != "IfcFooting"]
        und2["levels"]["decks"] = [dict(d, element_ids=[g for g in d["element_ids"] if not g.startswith("F")])
                                   for d in und2["levels"]["decks"]]
        und2["levels"]["decks"] = [d for d in und2["levels"]["decks"] if d["element_ids"]]
        und2["foundation_present"] = False
        ph = generate_phases(und2)
        self.assertNotIn("Foundation", names(ph))


class TestFailedGeometry(unittest.TestCase):
    def test_failed_geometry_element_skipped(self):
        und, _ = s4_like()
        und = copy.deepcopy(und)
        und["elements"].append({"global_id": "bad-gid", "ifc_class": "IfcColumn", "name": "BAD", "short_id": "BAD",
                                "orientation": "other", "material": {"names": [], "category": "concrete", "supported": True},
                                "storey_global_id": None, "storey_name": None, "bbox": None,
                                "dims_m": None, "z_base_m": None, "z_top_m": None,
                                "quantities": {}, "geometry": {"status": "failed", "triangles": 0, "mesh": None,
                                                               "error": "boom"}})
        und["unsupported"] = [{"global_id": "bad-gid", "ifc_class": "IfcColumn", "name": "BAD", "reason": "geometry failed"}]
        ph, wbs, acts = run(und)
        _, _, base = run(s4_like()[0])
        self.assertEqual(names(ph), ["Vertical structure", "Horizontal structure"])
        self.assertFalse(any("bad-gid" in p["element_ids"] for p in ph))
        self.assertFalse(any("bad-gid" in a["element_ids"] for a in acts))
        self.assertEqual(len(acts), len(base))
        self.assertTrue(any("BAD" in e and "1 unsupported" in e for e in wbs["nodes"][0]["evidence"]))


class TestRealS4(unittest.TestCase):
    PATH = os.path.join(os.path.dirname(os.path.dirname(ROOT)), "research", "teammateA_handover",
                        "latest_speckle_transfer", "15_S4_Computational_IFC_R2", "ifc", "S4_V1_computational_IFC4.ifc")

    def test_real_s4(self):
        try:
            from engine.ifc_understanding import understand
        except Exception as exc:  # pragma: no cover
            self.skipTest(f"engine.ifc_understanding not importable: {exc}")
        if not os.path.exists(self.PATH):
            self.skipTest(f"S4 V1 file not found at {self.PATH}")
        und = understand(self.PATH)
        ph, wbs, acts = run(und)
        self.assertTrue(ph and acts)
        has_footing = any(e["ifc_class"] == "IfcFooting" for e in und["elements"])
        self.assertEqual("foundation" in {p["category"] for p in ph}, has_footing)
        for item in ph + wbs["nodes"] + acts:
            self.assertIn(item["source_rule"], kl.RULES)
        self.assertTrue(all(a["duration"] is None and not a["schedulable"] for a in acts))
        ph2, _, acts2 = run(understand(self.PATH))
        self.assertEqual([p["id"] for p in ph], [p["id"] for p in ph2])
        self.assertEqual([a["id"] for a in acts], [a["id"] for a in acts2])
        print("\nreal S4 phases:", names(ph), "activities:", len(acts))


if __name__ == "__main__":
    unittest.main()
