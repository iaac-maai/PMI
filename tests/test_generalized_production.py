"""Independent arithmetic and occupancy assertions on isolated synthetic geometry."""

from copy import deepcopy
import csv
from datetime import datetime, timedelta
from hashlib import sha256
from itertools import product
import json
import mimetypes
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

import ifcopenshell
import ifcopenshell.geom
from ifcopenshell import guid
from ifcopenshell.api import run
from playwright.sync_api import expect, sync_playwright

from fixtures_engineering import builders as b
from pmi_core.adapters import ifc4d
from pmi_core.adapters.s4_handoff import load_renderer_bundle, offline_identity
from pmi_core.construction.multistorey import qualify_multistorey, read_source
from pmi_core.construction.production_handoff import (
    REGISTERED_SYNTHETIC_FIXTURES, _compile_packages, publication_status, schedule_registered_synthetic)
from pmi_core.schemas.bim import stable_id
from pmi_core.scheduling.cpm import calculate
from research.implementation.stage5_4b.fixtures import approvals
from tests.test_s4_application_integration import joint_record
from tests import test_s4_output_conformance as renderer_tests


def fixture(path, beam_sets):
    model = ifcopenshell.file(schema="IFC4")
    project = run("root.create_entity", model, ifc_class="IfcProject", name="Synthetic production fixture")
    run("unit.assign_unit", model)
    context = run("context.add_context", model, context_type="Model")
    body = run("context.add_context", model, context_type="Model", parent=context,
               context_identifier="Body", target_view="MODEL_VIEW")
    material = run("material.add_material", model, name="C30/37")
    for level, classes in enumerate((("Column", "Beam", "Slab"), ("Column", "Beam", "Beam", "Slab"))):
        storey = run("root.create_entity", model, ifc_class="IfcBuildingStorey", name=f"Level {level}")
        storey.Elevation = 4.0 * level
        run("aggregate.assign_object", model, products=[storey], relating_object=project)
        for offset, name in enumerate(classes):
            element = run("root.create_entity", model, ifc_class=f"Ifc{name}", name=f"{name}/{level}/{offset}")
            run("spatial.assign_container", model, products=[element], relating_structure=storey)
            run("material.assign_material", model, products=[element], material=material)
            length, width, height = {"Column": (0.4, 0.4, 3.0), "Beam": (2.0, 0.4, 0.5),
                                     "Slab": (2.0, 2.0, 0.2)}[name]
            geometry = run("geometry.add_wall_representation", model, context=body,
                           length=length, thickness=width, height=height)
            run("geometry.assign_representation", model, product=element, representation=geometry)
            point = model.create_entity("IfcCartesianPoint", Coordinates=(offset * 4000.0, 0.0, level * 4000.0))
            placement = model.create_entity("IfcAxis2Placement3D", Location=point)
            element.ObjectPlacement = model.create_entity("IfcLocalPlacement", RelativePlacement=placement)
    for entity in model.by_type("IfcRoot"):
        entity.GlobalId = guid.compress(uuid5(NAMESPACE_URL, f"pmi-production-test/1/{entity.id()}").hex)
    # Canonical relationship member order: the IfcOpenShell API fills these from sets, which made the
    # bytes (and so the registered digest) vary between runs. Geometry and identities are unchanged.
    for relation in [*model.by_type("IfcRelationship"), *model.by_type("IfcUnitAssignment")]:
        for attribute in ("RelatedObjects", "RelatedElements", "Units"):
            members = getattr(relation, attribute, None)
            if members:
                setattr(relation, attribute, sorted(members, key=lambda entity: entity.id()))
    model.header.file_name.time_stamp = "2026-11-30T00:00:00"
    model.header.file_name.name = "synthetic-production.ifc"
    model.write(str(path))
    digest = sha256(path.read_bytes()).hexdigest()
    storeys, source_elements = read_source(path, digest)
    doc = b.ready_document()
    data = doc["versions"]["V1"]
    doc["versions"] = {"V1": data}
    prior = data["elements"]
    data.update(source_sha256=digest, storeys=list(storeys.values()), elements={}, holds=[], support_relationships=[])
    reps = {"COL": b.C1, "BEAM": b.B1, "SLAB": b.S1}
    grouped = {family: [] for family in reps}
    directions = {}
    for gid, row in source_elements.items():
        family = row["family"]
        grouped[family].append(gid)
        item = deepcopy(prior[reps[family]])
        item["storey_global_id"] = row["storey_global_id"]
        data["elements"][gid] = item
        inspection, cure = b._holds(gid)
        inspection.update(hours_basis=b.provided("inspector_working_time"), duration_hours=b.provided(0.5),
                          criterion=b.provided("Synthetic supervised surface check"))
        cure["duration_hours"] = b.provided(18, "PLACEHOLDER")
        data["holds"].extend((inspection, cure))
        if family == "BEAM":
            directions[gid] = {"value": 20, "unit": "m2/crew_h", "area_basis": "standard_and_bundled",
                               "crew_pool_id": "CREWS", "provenance": b.prov()}
        else:
            data["holds"].append({"hold_id": f"{gid}-strip", "hold_type": "strip", "element_global_id": gid,
                                  "after_event": "RELEASE", "before_event": "STRIP", "duration_hours": b.provided(0.5)})
    columns, beams, slabs = (grouped[k] for k in ("COL", "BEAM", "SLAB"))
    for index, (left, right) in enumerate([*product(columns, beams), *product(beams, slabs)]):
        data["support_relationships"].append({
            "relationship_id": f"SYNTHETIC-SUPPORT-{index}", "supporting_global_id": left, "supported_global_id": right,
            "support_basis": "Explicit synthetic structural sequencing only", "provenance": b.prov(),
            "dependency": {"predecessor_event": "RELEASE", "successor_event": "FORM",
                           "relation": "FS", "lag_minutes": 15, "lag_basis": "elapsed"}})
    for pool in data["resources"]:
        if pool["pool_id"] in ("FORM-SETS", "PROPS", "CREWS"):
            pool["capacity"] = b.capacity(8)
    data["resources"].append({"pool_id": "BEAM-SETS", "category": "formwork_sets", "capacity": b.capacity(beam_sets)})
    data["elements"][columns[0]]["formwork"]["F-B"]["temporary_stop_end_m2"] = b.provided(1)
    data["stop_end_bundles"] = [{"element_global_id": columns[0], "owner_pool_id": "FORM-SETS", "provenance": b.prov()}]
    joint = joint_record()
    joint.update(element_global_ids=[columns[0], beams[0]], owner_element_global_id=beams[0])
    joint["dependencies"] = {"after": {"element_global_id": columns[0], "event": "STRIP"},
                             "before": {"element_global_id": beams[0], "event": "POUR"}}
    result = qualify_multistorey(path, doc, "V1", joint_preparation=[joint], required_interface_ids=["V1:J01"])
    return result, directions, doc["concrete_specification"]["catalogue_selection"]["value"], beams, slabs


def make_inputs(qualification, directions, choices, beams, slabs):
    approval = approvals()[0]["approval_id"]
    refs, activities, by_event, reservations = {}, {}, {}, []

    def activity(key, work=None, unit=None, code="SYNTHETIC-RATE", duration=None):
        base = {"resources": {"CREWS": 1}, "evidence_ref": "synthetic production test"}
        if duration is not None:
            base["duration_hours"] = duration
        if work:
            ref = {"work_item": work, "code": code, "unit": unit, "currency": "EUR", "bc3_sha256": "a" * 64,
                   "approval_id": approval, "unresolved_equipment": "", "labor_per_unit": {"crew": 0.001},
                   "labor_rate_eur_per_hour": {"crew": 100}, "equipment_per_unit": {}, "materials": [],
                   "component_eur_per_unit": {"labor": 0.1, "material": 1.9, "equipment": 0},
                   "published_eur_per_unit": 2}
            refs[work, code] = ref
            base.update(catalogue_code=code, catalogue_resource_pools={"crew": "CREWS"}, catalogue_trade_ids={"crew": "SYN-WORKER"},
                        execution_mode="simultaneous_fixed_crew")
        activities[key] = base

    for package in qualification["packages"]:
        pid, gid, family = (package[k] for k in ("id", "element_global_id", "family"))
        by_event[gid] = members = {item["operation"]: item["id"] for item in package["activities"]}
        for item in package["activities"]:
            op, key = item["operation"], item["id"]
            if op == "cure":
                activities[key] = {"resources": {}, "evidence_ref": "synthetic release assumption"}
            else:
                activity(key, item["work_item"], item["unit"], choices[family] if op == "place" else "SYNTHETIC-RATE")
                if op == "place":
                    activities[key]["delivery"] = {"state": "UNCONSTRAINED"}
        release, inspection = (stable_id(pid, "production", event) for event in ("RELEASE", "INSPECTION"))
        activities[release] = {"resources": {}, "evidence_ref": "synthetic release assumption"}
        activity(inspection)
    joint, = qualification["joint_preparation"]["activities"]
    activity(joint["id"], "JOINT-PREPARATION", "m2")
    activity(joint["inspection_activity_id"], duration=0.25)

    def ending(gid):
        return {"kind": "activity_finish", "activity_id": by_event[gid]["strip"]}

    for package in qualification["packages"]:
        gid, family = (package[k] for k in ("element_global_id", "family"))
        pools = ["BEAM-SETS" if family == "BEAM" else "FORM-SETS"]
        if package["requires_props"]:
            pools.append("PROPS")
        for pool in pools:
            start, finish = (by_event[gid][k] for k in ("form", "strip"))
            retain = [ending(slab) for slab in slabs] if gid in beams else []
            reservations.append({"reservation_id": f"{pool}/{gid}", "resource_id": pool, "quantity": 1, "element_ids": [gid],
                                 "start_event": {"kind": "activity_start", "activity_id": start},
                                 "release_condition": {"all_of": [ending(gid), *retain], "return_lead_minutes": 0,
                                                       "reshoring": "not_permitted", "input_state": "hypothetical_fixture"},
                                 "occupancy_basis": "continuous_elapsed", "covers_activities": [start, finish],
                                 "input_state": "hypothetical_fixture", "approval_required": True,
                                 "evidence_ref": "synthetic physical retention"})
    resources = {}
    for row in qualification["resources"]:
        rid = row["pool_id"]
        if row["capacity"]["state"] != "FINITE" or not row["capacity"]["count"]:
            continue
        kind = {"crew": "labour_trade", "equipment": "equipment"}.get(row["category"], "reusable_asset")
        resources[rid] = {"resource_id": rid, "display_name": rid, "capacity": row["capacity"]["count"],
                          "calendar": "continuous" if kind == "reusable_asset" else "project", "kind": kind,
                          "unit": {"reusable_asset": "set", "equipment": "unit"}.get(kind, "crew" if rid == "CREWS" else "person"),
                          "input_state": "hypothetical_fixture", "evidence_ref": "synthetic finite capacity"}
    additions = {package["element_global_id"]: {"value": 0, "unit": "m2",
                                                "evidence_ref": "synthetic fixture: no staged panel faces declared"}
                 for package in qualification["packages"]}
    workforce = {"contract_version": "pmi-workforce/1",
                 "workers": {"SYN-WORKER": {"count": resources["CREWS"]["capacity"], "provenance": b.prov()}},
                 "crews": {"CREWS": {"composition": {"SYN-WORKER": 1}, "available_crews": resources["CREWS"]["capacity"],
                                     "working_method": "trade_parallel", "provenance": b.prov()}}}
    exposure = {row["interface_id"]: {"element_global_id": row["dependencies"]["after"]["element_global_id"],
                                      "event": "STRIP", "face_category": "ADD-COL-PANEL",
                                      "evidence_ref": "synthetic: earlier column face formed until its STRIP"}
                for row in qualification["joint_preparation"]["activities"]}
    return {"resources": resources, "activities": activities, "strip_productivity": directions,
            "staged_formwork_additions": additions, "workforce": workforce, "joint_surface_exposure": exposure,
            "formwork_scenario": "F-B", "concrete_catalogue": choices, "reservations": reservations,
            "calendar": {"timezone": "UTC", "tick_minutes": 5, "input_state": "hypothetical_fixture",
                         "date_exceptions": [], "working_windows": [{"weekday": day, "start": "08:00", "end": "16:00"}
                                                                    for day in range(1, 6)]},
            "project_start": "2027-01-04T08:00:00+00:00", "horizon_end": "2027-01-11T16:00:00+00:00"}, (refs, "f" * 64)


def check_local_browser(payload, crosswalk, elements, adapter):
    web = (renderer_tests.S4 / "app/web").resolve()
    with crosswalk.open(encoding="utf-8", newline="") as stream:
        identities = list(csv.DictReader(stream))
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    meshes = []
    for row in identities:
        element = elements[row["ifc_global_id_computational"]]
        shape = ifcopenshell.geom.create_shape(settings, element)
        meshes.append({"pmi_element_id": row["pmi_element_id"], "application_id": row["speckle_application_id"],
                       "structural_class": element.is_a()[3:].upper(), "revision_status": "REFERENCE",
                       "storey": element.ContainedInStructure[0].RelatingStructure.Name, "provenance": {},
                       "geometry": {"vertices": list(shape.geometry.verts), "triangles": list(shape.geometry.faces)}})
    version = {"version_id": "synthetic", "referenced_object": "synthetic", "representation": "fixture",
               "inventory_sha256": "0" * 64, "viewer_url": "#", "elements": meshes,
               "gross_total_m3": 0, "net_total_m3": 0}
    dataset = {"source": {"project_id": "synthetic", "model_id": "synthetic",
                          "retrieved_at_utc": "fixture", "method": "isolated automated test"},
               "versions": {"V1": version, "V2": {**version, "elements": []}}}
    empty = adapter.empty("V2")
    responses = {"/api/identity": identities, "/api/dataset?source=cache": dataset,
                 "/api/schedule?version=V1": payload, "/api/schedule?version=V2": empty,
                 "/api/schedule/compare": {"rows": adapter.compare(payload, empty), "fixture": True,
                                            "V1_status": payload["status"], "V2_status": empty["status"]},
                 "/api/engineering": {"status": "NOT_AVAILABLE", "message": "Synthetic test"}}

    def route_fixture(route):
        url = urlsplit(route.request.url)
        if url.hostname != "pmi-s4-fixture.test" or route.request.method != "GET":
            return route.abort()
        address = url.path + ("?" + url.query if url.query else "")
        if address in responses:
            return route.fulfill(json=responses[address])
        file = (web / (url.path.lstrip("/") or "index.html")).resolve()
        if file.is_relative_to(web) and file.is_file():
            mime = "text/javascript" if file.suffix == ".js" else mimetypes.guess_type(file)[0]
            return route.fulfill(body=file.read_bytes(), content_type=mime)
        return route.fulfill(status=404, body="Synthetic fixture path unavailable")

    with sync_playwright() as tools:
        browser = tools.chromium.launch(channel="msedge", args=[
            "--disable-background-networking", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        try:
            page = browser.new_page()
            page.route("**/*", route_fixture)
            page.goto("http://pmi-s4-fixture.test/?v=V1")
            page.wait_for_function("window.PMI?.ready === true")
            expect(page.locator("#gantt .row[data-aid]")).to_have_count(51)
            activity = payload["activities"][0]
            aid, (element_id,) = activity["id"], activity["element_ids"]
            row = page.locator(f'#gantt .row[data-aid="{aid}"]')
            row.click()
            assert page.evaluate("PMI.state().selected") == [element_id]
            expect(page.locator(f'#props tr[data-aid="{aid}"]')).to_be_visible()
            page.locator("#reset").click()
            page.locator(f'#tbl tr[data-id="{element_id}"]').click()
            expect(page.locator("#gantt .row.sel")).to_have_count(len(payload["element_activities"][element_id]))
            expect(page.locator('#resources tr[data-rid="BEAM-SETS"] td').nth(1)).to_have_text("3")
            comparison = page.locator('tr[data-metric="cost_total_direct_reference"] td').nth(1)
            expected_cost = page.evaluate("x => x.toLocaleString('en-GB')",
                                          payload["summary"]["cost_total_direct_reference"])
            expect(comparison).to_have_text(expected_cost)
            page.locator("#play").click()
            page.wait_for_function("PMI.state().playT > PMI.state().timeline[0]")
            page.evaluate("PMI.stop(); PMI.setTime(PMI.state().timeline[1])")
            assert set(page.evaluate("Object.values(PMI.state().playStates)")) == {"completed"}
        finally:
            browser.close()


class GeneralizedProductionTests(unittest.TestCase):
    def case(self, beam_sets=3):
        directory = self.enterContext(TemporaryDirectory())
        source = Path(directory) / "synthetic.ifc"
        qualification, directions, choices, beams, slabs = fixture(source, beam_sets)
        self.assertTrue(qualification["qualification_passed"], qualification)
        self.assertFalse(qualification["joint_preparation"]["issues"])
        inputs, refs = make_inputs(qualification, directions, choices, beams, slabs)
        trust = frozenset({sha256(source.read_bytes()).hexdigest()})
        return source, qualification, inputs, refs, trust

    def run_case(self, case, *, issue_publication_receipt=False):
        source, qualification, inputs, refs, trust = case
        return schedule_registered_synthetic(source, qualification, inputs, refs,
                                              trusted_fixture_digests=trust, pending_approvals=approvals(),
                                              planning_python=".venv-planning/Scripts/python.exe",
                                              issue_publication_receipt=issue_publication_receipt)

    def test_repeated_packages_existing_estimation_cpm_and_cp_sat(self):
        case = self.case()
        result = self.run_case(case)
        solved = result["cp_sat"]
        self.assertEqual(solved["status"], "OPTIMAL", solved.get("diagnostic"))
        schedule = result["schedule"]
        self.assertEqual(len(schedule["work_packages"]), 7)
        self.assertEqual(len(schedule["activities"]), 51)
        self.assertEqual(len({p["storey_id"] for p in schedule["work_packages"]}), 2)
        self.assertEqual(len(schedule["pending_approvals"]), 88)
        self.assertFalse(schedule["real_project_eligible"])
        tasks = {row["activity_id"]: row for row in schedule["activities"]}
        instant = datetime.fromisoformat
        for edge in schedule["dependencies"]:
            start = instant(tasks[edge["successor_id"]]["optimized"]["start"])
            finish = instant(tasks[edge["predecessor_id"]]["optimized"]["finish"])
            self.assertGreaterEqual(start, finish + timedelta(minutes=edge["lag_minutes"]))
        expected_volume = 2 * 0.48 + 3 * 0.4 + 2 * 0.8
        concrete = [row for row in tasks.values() if row["reference_id"].endswith("-CONC")]
        self.assertAlmostEqual(sum(row["engineering_quantity"]["value"] for row in concrete), expected_volume)
        expected_cost = (7 * 100 + 2 * (7 * 10 + 1) + expected_volume + 0.4) * 2
        self.assertAlmostEqual(schedule["cost"]["total_direct_reference_eur"], expected_cost)
        self.assertAlmostEqual(sum(row["direct_reference_cost_eur"] or 0 for row in tasks.values()), expected_cost)
        reserves = {row["reservation_id"]: row for row in solved["reservations"]}
        for row in case[2]["reservations"]:
            finish = max(instant(tasks[e["activity_id"]]["optimized"]["finish"])
                         for e in row["release_condition"]["all_of"])
            self.assertEqual(instant(reserves[row["reservation_id"]]["finish"]), finish)
        expected_occupancy = []
        for key, row in tasks.items():
            declaration = case[2]["activities"][key]
            for pool, demand in declaration["resources"].items():
                expected_occupancy.extend((pool, key, demand, instant(a), instant(z))
                                          for a, z in row["optimized"]["segments"])
        for row in case[2]["reservations"]:
            start = instant(tasks[row["start_event"]["activity_id"]]["optimized"]["start"])
            finish = instant(reserves[row["reservation_id"]]["finish"])
            expected_occupancy.append((row["resource_id"], row["reservation_id"], row["quantity"], start, finish))
        observed_occupancy = [(row["resource_id"], row["holder_id"], row["demand"],
                               instant(row["start"]), instant(row["finish"])) for row in solved["resource_occupancy"]]
        self.assertCountEqual(observed_occupancy, expected_occupancy)
        for pool, definition in case[2]["resources"].items():
            ledger = [row for row in solved["resource_occupancy"] if row["resource_id"] == pool]
            for instant_at in {instant(row[side]) for row in ledger for side in ("start", "finish")}:
                load = sum(row["demand"] for row in ledger
                           if instant(row["start"]) <= instant_at < instant(row["finish"]))
                self.assertLessEqual(load, definition["capacity"])
        for row in tasks.values():
            if row["kind"] == "elapsed_hold":
                self.assertEqual(row["optimized"]["working_minutes"], 0)
                self.assertEqual(row["optimized"]["elapsed_minutes"], 18 * 60)
            if row["kind"] in {"productive", "inspection"}:
                self.assertTrue(all(instant(a).weekday() < 5 and instant(a).hour >= 8 and instant(z).hour <= 16
                                    for a, z in row["optimized"]["segments"]))

    def test_shared_ifc4d_round_trip_and_ahmed_handoff(self):
        case = self.case()
        source, qualification, inputs, _, _ = case
        admitted = self.run_case(case, issue_publication_receipt=True)
        schedule = admitted["schedule"]
        self.assertIsNotNone(schedule)
        folder = source.parent / "renderer"
        schedule_path = source.with_suffix(".json")
        schedule_path.write_text(json.dumps(schedule), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Only the registered IFC-backed R0"):
            ifc4d.export_controlled_ifc4d(source, schedule_path, source.parent / "r0-export")

        evidence = ifc4d.export_generalized_ifc4d(source, schedule_path, folder,
                                                   registration=admitted["publication_receipt"],
                                                   qualification=qualification, approvals=approvals())
        (folder / "SYNTHETIC_TEST_FIXTURE").touch()
        target = folder / "scheduled.ifc"
        model = ifcopenshell.open(str(source))
        elements = {row.GlobalId: row for row in model.by_type("IfcElement")}
        activities = {row["activity_id"]: row for row in schedule["activities"]}
        self.assertEqual(evidence["status"], "PASS")
        self.assertEqual(evidence["ifc_validation_issues"], 0)
        self.assertEqual(evidence["original_step_instances_verified"], len(list(ifcopenshell.open(str(source)))))
        self.assertEqual(len(ifcopenshell.open(str(target)).by_type("IfcBuildingStorey")), 2)
        self.assertEqual(len({row["task_global_id"] for row in evidence["activities"].values()}), 51)
        self.assertEqual(len(evidence["dependencies"]), len(schedule["dependencies"]))
        viewer = json.loads((folder / "viewer.json").read_bytes())
        self.assertEqual(set(viewer["activity_ids_by_element_global_id"]), set(elements))
        for aid, row in viewer["activities_by_id"].items():
            self.assertEqual(row["cp_sat"], activities[aid]["optimized"])
            self.assertTrue(row["cp_sat"]["segments"])
            self.assertIn(aid, viewer["activity_ids_by_element_global_id"][row["element_global_ids"][0]])
        (folder / "manifest.json").write_text(json.dumps({"scheduling": {"calendar": inputs["calendar"]}}),
                                              encoding="utf-8")
        crosswalk = folder / "crosswalk.csv"
        source_hash = schedule["source_ifc_sha256"]
        with crosswalk.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(("version_label", "computational_ifc_sha256", "ifc_global_id_computational",
                             "pmi_element_id", "speckle_application_id"))
            for i, gid in enumerate(sorted(elements)):
                writer.writerow(("V1", source_hash, gid, f"SYN-{i}", f"offline-syn-{i}"))
        binding = {"V1": {"source_sha256": source_hash, "element_global_ids": list(elements)}}
        identity = offline_identity(crosswalk.read_bytes(), binding,
                                    expected_sha256=sha256(crosswalk.read_bytes()).hexdigest())
        adapter_type = renderer_tests.S4ConformanceTests
        adapter_type.setUpClass()
        output = load_renderer_bundle("V1", folder, crosswalk, identity,
                                      {row["approval_id"] for row in approvals()}, adapter_type.adapter)
        self.assertEqual(output["status"], "CONFORMANT", output["issues"])
        self.assertEqual(output["official_speckle_viewer"], "not_run")
        payload = output["viewer_payload"]
        self.assertEqual(len(payload["element_activities"]), 7)
        self.assertEqual(len(payload["activities"]), 51)
        self.assertTrue(all(row["start"] and row["finish"] and len(row["element_ids"]) == 1
                            for row in payload["activities"]))
        self.assertEqual(payload["summary"]["cost_total_direct_reference"],
                         schedule["cost"]["total_direct_reference_eur"])
        self.assertEqual(payload["summary"]["capacity_checks"], schedule["capacity_checks"])
        check_local_browser(payload, crosswalk, elements, adapter_type.adapter)

    def test_generalized_ifc4d_requires_live_source_bound_receipt(self):
        import json
        import ifcopenshell

        from pmi_core.adapters.ifc4d import export_generalized_ifc4d

        source, qualified, inputs, refs, trust = self.case()
        gid = qualified["packages"][0]["element_global_id"]
        inputs["dependencies"] = [{"predecessor": f"{gid}:FORM", "successor": f"{gid}:STRIP",
                                   "rule_id": "TEST-ELAPSED", "relation": "FS",
                                   "lag_basis": "elapsed", "lag_minutes": 5}]
        approval_rows = approvals()
        result = schedule_registered_synthetic(
            source, qualified, inputs, refs, trusted_fixture_digests=trust, pending_approvals=approval_rows,
            planning_python=".venv-planning/Scripts/python.exe", issue_publication_receipt=True)
        self.assertEqual(result["renderer_publication"], "ELIGIBLE", result["cp_sat"])
        companion = source.with_suffix(".json")
        payload = json.dumps(result["schedule"], indent=2)
        companion.write_text(payload, encoding="utf-8")
        options = dict(registration=result["publication_receipt"], qualification=qualified, approvals=approval_rows)
        output = source.parent / "export"
        evidence = export_generalized_ifc4d(source, companion, output, **options)
        self.assertEqual(evidence["status"], "PASS")
        self.assertEqual(len(evidence["activities"]), 51)
        self.assertEqual((output / "schedule.json").read_bytes(), companion.read_bytes())
        exported = ifcopenshell.open(str(output / "scheduled.ifc"))
        self.assertTrue(any(task.IsMilestone for task in exported.by_type("IfcTask")))
        self.assertTrue(exported.by_type("IfcCrewResource"))
        self.assertTrue(exported.by_type("IfcCostValue"))
        native_lags = {(edge.RelatingProcess.Identification, edge.RelatedProcess.Identification):
                       edge.TimeLag.LagValue.wrappedValue for edge in exported.by_type("IfcRelSequence")
                       if edge.TimeLag}
        expected_lags = {(edge["predecessor_id"], edge["successor_id"]): f"PT{edge['lag_minutes']}M"
                         for edge in result["schedule"]["dependencies"] if edge["lag_minutes"]}
        self.assertEqual(native_lags, expected_lags)
        repeated = source.parent / "repeated"
        export_generalized_ifc4d(source, companion, repeated, **options)
        self.assertEqual((output / "scheduled.ifc").read_bytes(), (repeated / "scheduled.ifc").read_bytes())

        refused = source.parent / "refused"
        with self.assertRaisesRegex(ValueError, "live receipt"):
            export_generalized_ifc4d(source, companion, refused, **dict(options, registration={}))
        tampered = json.loads(payload)
        tampered["proof"]["solver_status"] = "FEASIBLE"
        companion.write_text(json.dumps(tampered), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "live receipt"):
            export_generalized_ifc4d(source, companion, refused, **options)
        companion.write_text(payload, encoding="utf-8")
        altered_qualification = deepcopy(qualified)
        altered_qualification["packages"][0]["geometry_volume_m3"] *= 2
        with self.assertRaisesRegex(ValueError, "registered source-bound evidence"):
            export_generalized_ifc4d(source, companion, refused,
                                     **dict(options, qualification=altered_qualification))
        altered_approvals = deepcopy(approval_rows)
        altered_approvals[0]["status"] = "APPROVED"
        with self.assertRaisesRegex(ValueError, "registered PENDING approval"):
            export_generalized_ifc4d(source, companion, refused, **dict(options, approvals=altered_approvals))
        self.assertFalse(refused.exists())

    def test_two_beam_sets_cannot_cover_three_retained_beams(self):
        result = self.run_case(self.case(beam_sets=2))
        self.assertEqual(result["cp_sat"]["status"], "INFEASIBLE", result["cp_sat"].get("diagnostic"))
        self.assertIsNone(result["schedule"])

    def test_existing_cpm_applies_positive_working_lag_across_weekend(self):
        _, _, inputs, _, _ = self.case()
        tasks = [{"id": key, "kind": "productive", "duration_minutes": 30} for key in ("a", "b")]
        edges = [{"predecessor_id": "a", "successor_id": "b", "relation": "FS",
                  "lag_minutes": 30, "lag_basis": "working"}]
        worked = calculate(tasks, edges, inputs["calendar"], start="2027-01-08T15:30+00:00",
                           horizon=inputs["horizon_end"], tick=5)
        self.assertEqual(worked["activities"][1]["earliest_start"], "2027-01-11T08:30+00:00")

    def test_unregistered_source_fails_before_estimation(self):
        source, qualification, inputs, refs, _ = self.case()
        with patch("pmi_core.construction.production_handoff.estimate_operation") as estimator:
            with self.assertRaisesRegex(ValueError, "D13"):
                self.run_case((source, qualification, inputs, refs, frozenset()))
            estimator.assert_not_called()

    def test_incomplete_dependencies_and_reservations_fail_closed(self):
        source, qualification, inputs, refs, trust = self.case()
        edge = deepcopy(qualification["dependency_events"][0])
        for problem, message in (("unknown", "endpoint"), ("duplicate", "Duplicate or conflicting"),
                                 ("working", "Qualification differs"), ("release", "release before STRIP"),
                                 ("bundle", "owning formwork set")):
            with self.subTest(problem=problem):
                src, inp = deepcopy(qualification), deepcopy(inputs)
                if problem == "unknown":
                    src["dependency_events"][0]["successor"] = "unknown"
                elif problem == "duplicate":
                    src["dependency_events"].append(edge)
                elif problem == "working":
                    src["dependency_events"][0]["lag_basis"] = "working"
                elif problem == "release":
                    inp["reservations"][0]["release_condition"]["all_of"] = []
                else:
                    owner = src["stop_end_bundles"][0]["element_global_id"]
                    reservation = next(row for row in inp["reservations"] if row["element_ids"] == [owner])
                    inp["reservations"].append({**reservation, "resource_id": "BEAM-SETS",
                                                "reservation_id": "synthetic duplicate owner"})
                with self.assertRaisesRegex(ValueError, message):
                    if problem in {"unknown", "duplicate"}:
                        _compile_packages(src, inp, refs)
                    else:
                        self.run_case((source, src, inp, refs, trust))

    def test_crew_and_formed_area_declarations_fail_closed(self):
        """STRIP-F1 and STRIP-F2 refusals happen before any solver handoff."""
        source, qualification, inputs, refs, trust = self.case()
        beam = next(iter(inputs["strip_productivity"]))
        column = qualification["stop_end_bundles"][0]["element_global_id"]
        cases = {
            "no workforce": (lambda i: i.pop("workforce"), "declared crew composition"),
            "headcount as crews": (lambda i: i["workforce"]["crews"]["CREWS"].update(
                composition={"SYN-WORKER": 3}), "declared crew composition"),
            "capacity is headcount": (lambda i: i["workforce"]["crews"]["CREWS"].update(
                available_crews=2), "complete crews, not a headcount"),
            "missing staged addition": (lambda i: i["staged_formwork_additions"].pop(column),
                                        "staged formwork addition"),
            "legacy basis with staged area": (lambda i: i["staged_formwork_additions"][beam].update(value=0.18),
                                              "area basis"),
        }
        for name, (mutate, message) in cases.items():
            with self.subTest(case=name):
                inp = deepcopy(inputs)
                mutate(inp)
                with self.assertRaisesRegex(ValueError, message):
                    _compile_packages(qualification, inp, refs)

    def test_staged_addition_enters_form_and_strip_once(self):
        source, qualification, inputs, refs, trust = self.case()
        column = qualification["stop_end_bundles"][0]["element_global_id"]
        base = _compile_packages(qualification, inputs, refs)["estimates"]
        inp = deepcopy(inputs)
        inp["staged_formwork_additions"][column]["value"] = 0.18
        changed = _compile_packages(qualification, inp, refs)["estimates"]
        package = next(p for p in qualification["packages"] if p["element_global_id"] == column)
        ids = {a["operation"]: a["id"] for a in package["activities"]}
        for op in ("form", "strip"):
            self.assertAlmostEqual(changed[ids[op]]["quantity"] - base[ids[op]]["quantity"], 0.18, places=9)
        for key in set(base) - {ids["form"], ids["strip"]}:
            self.assertEqual(changed[key].get("quantity"), base[key].get("quantity"))


class CorrectiveNegativeControls(unittest.TestCase):
    """Codex findings A-E and JA-F1: every invalid case must refuse before or instead of publication."""

    @classmethod
    def setUpClass(cls):
        cls.directory = TemporaryDirectory()
        source = Path(cls.directory.name) / "synthetic.ifc"
        cls.qualification, directions, choices, beams, slabs = fixture(source, 3)
        cls.inputs, cls.refs = make_inputs(cls.qualification, directions, choices, beams, slabs)
        cls.source = source
        cls.trust = frozenset({sha256(source.read_bytes()).hexdigest()})

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def compile(self, qualification=None, inputs=None):
        return _compile_packages(qualification or self.qualification, inputs or self.inputs, self.refs)

    def schedule(self, *, source=None, qualification=None, approvals_rows=None, trust=None):
        return schedule_registered_synthetic(source or self.source, qualification or self.qualification, self.inputs,
                                             self.refs, trusted_fixture_digests=trust or self.trust,
                                             pending_approvals=approvals() if approvals_rows is None else approvals_rows,
                                             planning_python=".venv-planning/Scripts/python.exe")

    def form_key(self):
        return next(k for k, v in self.inputs["activities"].items() if v.get("catalogue_resource_pools"))

    def test_baseline_fixture_compiles(self):
        self.assertTrue(self.compile()["activities"])
        self.assertIn(sha256(self.source.read_bytes()).hexdigest(), REGISTERED_SYNTHETIC_FIXTURES)

    def test_a_labour_machine_pool_swap_refused(self):
        inputs = deepcopy(self.inputs)
        row = inputs["activities"][self.form_key()]
        row.update(resources={"EQUIPMENT": 1}, catalogue_resource_pools={"crew": "EQUIPMENT"})
        with self.assertRaisesRegex(ValueError, "labour_trade line 'crew' is mapped to a equipment pool"):
            self.compile(inputs=inputs)
        refs = deepcopy(self.refs)
        key = next(k for k in refs[0] if refs[0][k]["code"] == inputs["activities"][self.form_key()]["catalogue_code"])
        refs[0][key]["equipment_per_unit"] = {"vibrator": 0.001}
        inputs = deepcopy(self.inputs)
        for row in inputs["activities"].values():
            if row.get("catalogue_code") == key[1] and row.get("catalogue_resource_pools"):
                row["catalogue_resource_pools"] = {"crew": "CREWS", "vibrator": "CREWS2"}
                row["resources"] = {"CREWS": 1, "CREWS2": 1}
        inputs["resources"]["CREWS2"] = {**inputs["resources"]["CREWS"], "resource_id": "CREWS2"}
        with self.assertRaises(ValueError):
            _compile_packages(self.qualification, inputs, refs)
        inputs = deepcopy(self.inputs)
        inputs["resources"]["EQUIPMENT"]["unit"] = "person"
        with self.assertRaisesRegex(ValueError, "not a equipment capacity basis"):
            self.compile(inputs=inputs)

    def test_b_bundled_stop_end_two_sets_refused(self):
        owner = self.qualification["stop_end_bundles"][0]
        inputs = deepcopy(self.inputs)
        row = next(r for r in inputs["reservations"] if r["element_ids"] == [owner["element_global_id"]]
                   and r["resource_id"] == owner["owner_pool_id"])
        row["quantity"] = 2
        with self.assertRaisesRegex(ValueError, "must reserve exactly one set"):
            schedule_registered_synthetic(self.source, self.qualification, inputs, self.refs,
                                          trusted_fixture_digests=self.trust, pending_approvals=approvals(),
                                          planning_python=".venv-planning/Scripts/python.exe")

    def test_c_unrepresented_holds_refused(self):
        gid = self.qualification["packages"][0]["element_global_id"]
        for hold in ({"hold_type": "strength_based_release", "after_event": "POUR", "before_event": "RELEASE"},
                     {"hold_type": "resource_release", "after_event": "STRIP", "before_event": "FORM",
                      "resource_pool_id": "FORM-SETS"},
                     {"hold_type": "inspection", "after_event": "POUR", "before_event": "STRIP"}):
            qualification = deepcopy(self.qualification)
            qualification["holds"].append({"hold_id": f"{gid}-extra", "element_global_id": gid, **hold})
            with self.subTest(hold=hold["hold_type"]), self.assertRaisesRegex(ValueError, "not represented"):
                self.compile(qualification=qualification)

    def test_d_trust_and_approval_binding(self):
        altered = Path(self.directory.name) / "altered.ifc"
        altered.write_bytes(self.source.read_bytes() + b"\n")
        digest = sha256(altered.read_bytes()).hexdigest()
        qualification = {**self.qualification, "source_sha256": digest}
        with self.assertRaisesRegex(ValueError, "registered synthetic execution scope"):
            self.schedule(source=altered, qualification=qualification, trust=frozenset({digest}))
        rows = approvals()
        cases = {"approved": [{**rows[0], "status": "APPROVED"}, *rows[1:]],
                 "missing": rows[1:],
                 "duplicate": [rows[0], {**rows[0], "status": "PENDING"}, *rows[1:]],
                 "no provenance": [{"approval_id": rows[0]["approval_id"]}, *rows[1:]]}
        for name, supplied in cases.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                self.schedule(approvals_rows=supplied)

    def test_e_publication_requires_optimal(self):
        base = {"validated": True, "schedule_scope": "complete_project", "objective_minutes": 100,
                "project_makespan_minutes": 100, "lower_bound_minutes": 100,
                "makespan_by_scope_minutes": {"complete_project": 100}, "optimality_gap": 0,
                "optimality_gap_minutes": 0, "solver_status": "OPTIMAL"}
        self.assertEqual(publication_status({**base, "status": "OPTIMAL"})["renderer_publication"], "ELIGIBLE")
        for inconsistent in ({"solver_status": "FEASIBLE"}, {"lower_bound_minutes": 90},
                             {"optimality_gap_minutes": 1}, {"objective_minutes": None}):
            self.assertEqual(publication_status({**base, "status": "OPTIMAL", **inconsistent})[
                "renderer_publication"], "REFUSED_NOT_OPTIMAL")
        for status in ("FEASIBLE", "INFEASIBLE", "UNKNOWN"):
            result = publication_status({**base, "status": status})
            self.assertEqual(result, {"renderer_publication": "REFUSED_NOT_OPTIMAL", "proof_status": status})
        self.assertEqual(publication_status({"status": "OPTIMAL", "validated": False})["renderer_publication"],
                         "REFUSED_NOT_OPTIMAL")

    def test_registered_source_rejects_altered_quantities_before_estimation(self):
        qualification = deepcopy(self.qualification)
        qualification["packages"][0]["geometry_volume_m3"] = 999
        with patch("pmi_core.construction.production_handoff.estimate_operation") as estimator:
            with self.assertRaisesRegex(ValueError, "Qualification differs"):
                self.schedule(qualification=qualification)
            estimator.assert_not_called()

    def test_orphan_hold_and_altered_register_decision_refused(self):
        qualification = deepcopy(self.qualification)
        hold = {**qualification["holds"][0], "hold_id": "orphan", "element_global_id": "no-package"}
        qualification["holds"].append(hold)
        with self.assertRaisesRegex(ValueError, "orphan is not represented"):
            self.compile(qualification=qualification)
        approvals_rows = approvals()
        next(row for row in approvals_rows if row["approval_id"] == "AP-TOL")["decision"] = "APPROVED"
        with self.assertRaisesRegex(ValueError, "Supplied approvals differ"):
            self.schedule(approvals_rows=approvals_rows)

    def test_ja_executable_dependency_and_exposure_must_agree(self):
        qualification = deepcopy(self.qualification)
        graph = qualification["joint_preparation"]["dependencies"]
        graph[0]["predecessor"] = graph[0]["predecessor"].removesuffix("STRIP") + "RELEASE"
        with self.assertRaisesRegex(ValueError, "Executable joint dependencies"):
            self.compile(qualification=qualification)
        inputs = deepcopy(self.inputs)
        exposure = next(iter(inputs["joint_surface_exposure"].values()))
        exposure["event"] = "RELEASE"
        with self.assertRaisesRegex(ValueError, "contradicts the registered face category"):
            self.compile(inputs=inputs)

    def test_ja_covered_joint_surface_refused(self):
        qualification = deepcopy(self.qualification)
        qualification["joint_preparation"]["activities"][0]["dependencies"]["after"]["event"] = "RELEASE"
        with self.assertRaisesRegex(ValueError, "stays covered until STRIP"):
            self.compile(qualification=qualification)
        inputs = deepcopy(self.inputs)
        inputs.pop("joint_surface_exposure")
        with self.assertRaisesRegex(ValueError, "Physical access information missing"):
            self.compile(inputs=inputs)
