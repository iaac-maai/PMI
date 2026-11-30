"""Acceptance tests (written first) for ``pmi_core/bim/geometry_qualified.py`` (T09 Phase 1).

Written before the module existed (test-first); the module now exists. The API contract is documented in ``tests/geometry_fixtures.py``. Computational
tolerance eps_L = 1e-6 m is NOT AP-TOL; nothing here is an engineering approval.

Run from the repository root with the .venv interpreter:
    .venv/Scripts/python.exe -B -m unittest discover -s tests -p "test_geometry_qualified.py"
"""
from copy import deepcopy
import dataclasses
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geometry_fixtures as gf  # noqa: E402

ROOT = gf.ROOT
BASIS = "qualified_closed_polyhedron_volume"
CODES = ("OPEN_OR_NONMANIFOLD_EDGE", "NONMANIFOLD_VERTEX", "NOT_ONE_SHELL", "NEAR_DUPLICATE_VERTEX",
         "DEGENERATE_TRIANGLE", "INWARD_ORIENTATION", "SELF_INTERSECTION", "CURVED_GEOMETRY_NOT_QUALIFIED",
         "CELL_BUDGET_EXCEEDED")


def gq():
    return importlib.import_module("pmi_core.bim.geometry_qualified")


def qualify(mesh, **kw):
    return gq().qualify_closed_polyhedron(mesh[0], mesh[1], **kw)


def close(a, b, rel=1e-12, abs_=1e-14):
    return abs(a - b) <= max(rel * abs(b), abs_)


class QualifiedVolumeTests(unittest.TestCase):
    def assertQualified(self, mesh, volume, **kw):
        r = qualify(mesh, **kw)
        self.assertTrue(r.qualified, (r.refusal_code, r.checks, r.diagnostics))
        self.assertIsNone(r.refusal_code)
        self.assertTrue(close(r.qualified_volume_m3, volume), (r.qualified_volume_m3, volume))
        self.assertTrue(all(r.checks[k] is True for k in gf.CHECK_KEYS), r.checks)
        return r

    def assertRefused(self, mesh, code, failed_check=None, **kw):
        r = qualify(mesh, **kw)
        self.assertFalse(r.qualified)
        self.assertEqual(r.refusal_code, code, (r.checks, r.diagnostics))
        self.assertIn(code, gq().REFUSAL_CODES)
        self.assertIsNone(r.qualified_volume_m3)
        if failed_check:
            self.assertIs(r.checks[failed_check], False)
        return r

    # -- contract
    def test_module_exposes_the_nine_refusal_codes_and_a_version(self):
        m = gq()
        self.assertEqual(tuple(m.REFUSAL_CODES), CODES)
        self.assertIsInstance(m.MODULE_VERSION, str)
        self.assertTrue(m.MODULE_VERSION)

    def test_result_is_a_dataclass_with_the_specified_fields(self):
        r = qualify(gf.cube([0, 0, 0]))
        self.assertTrue(dataclasses.is_dataclass(r))
        names = {f.name for f in dataclasses.fields(r)}
        self.assertTrue({"qualified", "refusal_code", "qualified_volume_m3", "checks", "diagnostics"} <= names)
        self.assertEqual(set(r.checks), set(gf.CHECK_KEYS))
        self.assertIsInstance(r.diagnostics, dict)

    def test_deterministic_and_inputs_not_mutated(self):
        v, f = gf.l_prism()
        v0, f0 = v.copy(), f.copy()
        self.assertEqual(qualify((v, f)), qualify((v, f)))
        np.testing.assert_array_equal(v, v0)
        np.testing.assert_array_equal(f, f0)

    # -- valid solids
    def test_unit_cube_qualifies_with_volume_one(self):
        self.assertQualified(gf.cube([0, 0, 0]), 1.0)

    def test_convex_box_with_offset_matches_analytic_volume(self):
        self.assertQualified(gf.box((10.0, -2.0, 3.0), (11.0, 0.0, 6.0)), 6.0)

    def test_rotated_cube_is_translation_and_rotation_invariant(self):
        v, f = gf.cube([-0.5, -0.5, -0.5])
        self.assertQualified((v @ gf.rotation_z(37.0).T + [4.0, 5.0, 6.0], f), 1.0)

    def test_nonconvex_l_prism_has_exact_analytic_volume(self):
        self.assertQualified(gf.l_prism(0.7), 3.0 * 0.7)

    def test_nonconvex_s4_like_column_is_0_8345(self):
        self.assertQualified(gf.s4_like_column(), 0.5 * 0.5 * 3.5 - 0.45 * 0.45 * 0.2)
        self.assertTrue(close(0.5 * 0.5 * 3.5 - 0.45 * 0.45 * 0.2, 0.8345))

    def test_m8_valid_nonconvex_dent_qualifies(self):
        v, f, _ = gf.dented_cube()
        from pmi_core.bim import geometry as old
        probe = SimpleNamespace(verts=v.ravel().tolist(), faces=f.ravel().tolist())
        with self.assertRaises(old.UnsupportedGeometry):    # independent proof that the fixture is non-convex
            old._volume(probe)
        r = self.assertQualified((v, f), gf.EXACT_DENT_VOLUME)
        self.assertTrue(close(r.qualified_volume_m3, gf.signed_volume((v, f))))

    def test_exactly_duplicated_vertices_are_welded_not_refused(self):
        v, f = gf.cube([0, 0, 0])
        # unwelded: every triangle carries its own three vertices (a typical tessellation)
        self.assertQualified((v[f].reshape(-1, 3), np.arange(len(f) * 3).reshape(-1, 3)), 1.0)

    # -- M1..M7 and the other refusal codes (one fixture per code)
    def test_m1_open_mesh_is_refused(self):
        mesh, code = gf.bad_meshes()["M1_open"]
        self.assertRefused(mesh, code, "closed_oriented_edge_manifold")

    def test_m2_one_flipped_triangle_is_refused(self):
        mesh, code = gf.bad_meshes()["M2_flipped_triangle"]
        self.assertRefused(mesh, code, "closed_oriented_edge_manifold")

    def test_nonmanifold_edge_from_a_duplicated_triangle_is_refused(self):
        v, f = gf.cube([0, 0, 0])
        self.assertRefused((v, np.vstack([f, f[:1]])), "OPEN_OR_NONMANIFOLD_EDGE", "closed_oriented_edge_manifold")

    def test_nonmanifold_vertex_two_cubes_sharing_one_corner_is_refused(self):
        a, b = gf.cube([0, 0, 0]), gf.cube([1, 1, 1])
        mesh = (np.vstack([a[0], b[0]]), np.vstack([a[1], b[1] + len(a[0])]))   # corner (1,1,1) welds to one vertex
        self.assertRefused(mesh, "NONMANIFOLD_VERTEX", "vertex_manifold")

    def test_m3_whole_mesh_inward_is_refused(self):
        mesh, code = gf.bad_meshes()["M3_inward"]
        r = self.assertRefused(mesh, code, "outward_orientation")
        self.assertTrue(r.checks["closed_oriented_edge_manifold"])

    def test_m4_two_shells_in_one_item_are_refused(self):
        mesh, code = gf.bad_meshes()["M4_two_shells"]
        self.assertRefused(mesh, code, "one_shell_genus_0")

    def test_genus_1_frame_is_refused_as_not_one_shell(self):
        mesh = gf.frame_prism()
        self.assertTrue(close(gf.signed_volume(mesh), 8.0))   # a valid closed oriented torus-like solid ...
        self.assertRefused(mesh, "NOT_ONE_SHELL", "one_shell_genus_0")   # ... outside the genus-0 domain

    def test_m5_corner_collapsed_to_1e_9_is_refused_with_documented_precedence(self):
        # Near duplicates are tested first (section 4 order), so the collapsed corner reports them even
        # though the adjacent triangles are also degenerate.
        self.assertRefused(gf.corner_collapsed_cube(1e-9), "NEAR_DUPLICATE_VERTEX", "no_near_duplicate_vertices")

    def test_near_duplicate_vertices_are_reported_before_the_shell_count(self):
        self.assertRefused(gf.two_cubes_with_near_duplicate_vertices(), "NEAR_DUPLICATE_VERTEX",
                           "no_near_duplicate_vertices")

    def test_degenerate_triangle_without_near_duplicates_is_refused(self):
        mesh = gf.sliver_cube()
        self.assertGreater(float(np.linalg.norm(mesh[0][:, None] - mesh[0][None], axis=2)[np.triu_indices(8, 1)].min()), 0.5)
        r = self.assertRefused(mesh, "DEGENERATE_TRIANGLE", "no_degenerate_triangle")
        self.assertTrue(r.checks["no_near_duplicate_vertices"])

    def test_m6_vertex_pulled_through_the_solid_is_refused(self):
        mesh, _ = gf.bad_meshes()["M6_vertex_pulled_through"]
        self.assertLess(gf.signed_volume(mesh), 0)               # inward as well (prototype: "also inward")
        r = qualify(mesh)
        self.assertFalse(r.qualified)
        self.assertIn(r.refusal_code, ("INWARD_ORIENTATION", "SELF_INTERSECTION"))   # first failing check wins

    def test_m7_outward_self_intersecting_poke_is_refused_as_self_intersection(self):
        mesh, code = gf.bad_meshes()["M7_poke"]
        self.assertGreater(gf.signed_volume(mesh), 0)             # outward, Euler 2: only the crossing test finds it
        r = self.assertRefused(mesh, code, "no_self_intersection")
        for key in gf.CHECK_KEYS[:-1]:
            self.assertTrue(r.checks[key], key)

    def test_checks_after_a_structural_failure_are_none_not_false(self):
        mesh, _ = gf.bad_meshes()["M1_open"]
        r = qualify(mesh)
        self.assertIsNone(r.checks["no_self_intersection"])

    def test_nonfinite_coordinates_never_qualify(self):
        v, f = gf.cube([0, 0, 0])
        v = v.copy()
        v[3, 1] = np.nan
        r = qualify((v, f))
        self.assertFalse(r.qualified)
        self.assertIn(r.refusal_code, gq().REFUSAL_CODES)

    def test_eps_len_is_a_parameter_of_the_near_duplicate_test(self):
        mesh = gf.two_cubes_with_near_duplicate_vertices()      # vertices 5e-7 apart
        self.assertEqual(qualify(mesh, eps_len=1e-6).refusal_code, "NEAR_DUPLICATE_VERTEX")
        self.assertNotEqual(qualify(mesh, eps_len=1e-7).refusal_code, "NEAR_DUPLICATE_VERTEX")


class ExtractQualifiedTests(unittest.TestCase):
    def setUp(self):
        self.dir = gf.tempdir(self)

    def entity(self, profile, depth=0.7):
        import ifcopenshell
        from pmi_core.schemas.bim import stable_id
        from pmi_core.validation.bim import Evidence
        path = self.dir / f"{profile}.ifc"
        guid = gf.write_extrusion_ifc(path, profile, depth)
        model = self.model = ifcopenshell.open(str(path))      # keep alive: entities dangle once the file is freed
        entity = model.by_type("IfcColumn")[0]
        self.assertEqual(entity.GlobalId, guid)
        record = SimpleNamespace(id=stable_id("record", guid), global_id=guid)
        evidence = Evidence("v-fixture", path.as_uri(), hashlib.sha256(path.read_bytes()).hexdigest())
        return entity, record, model.by_type("IfcProject")[0], evidence

    def test_rectangular_extrusion_qualifies_with_distinct_basis(self):
        entity, record, project, evidence = self.entity("rect")
        assessment, quantity = gq().extract_geometry_qualified(entity, record, project, evidence)
        self.assertEqual((assessment.element_id, assessment.status), (record.id, "valid"))
        self.assertEqual(quantity.basis, BASIS)
        self.assertNotEqual(quantity.basis, "represented_body_volume")
        self.assertEqual((quantity.kind, quantity.unit, quantity.status, quantity.element_id),
                         ("volume", "m3", "accepted", record.id))
        self.assertTrue(close(quantity.value, 0.4 * 0.6 * 0.7))

    def test_derivation_text_names_tolerance_checks_and_module_version(self):
        entity, record, project, evidence = self.entity("rect")
        _, quantity = gq().extract_geometry_qualified(entity, record, project, evidence)
        formulas = [evidence.records[i].formula or "" for i in quantity.evidence_ids if i in evidence.records]
        text = " ".join(formulas)
        self.assertTrue(text, "the quantity must cite a derivation record")
        self.assertIn("1e-06", text)
        self.assertIn(gq().MODULE_VERSION, text)
        for check in gf.CHECK_KEYS:
            self.assertIn(check, text)

    def test_tolerance_argument_is_recorded_in_the_derivation(self):
        entity, record, project, evidence = self.entity("rect")
        _, quantity = gq().extract_geometry_qualified(entity, record, project, evidence, tolerance=1e-5)
        text = " ".join(evidence.records[i].formula or "" for i in quantity.evidence_ids if i in evidence.records)
        self.assertIn("1e-05", text)

    def test_nonconvex_l_shaped_extrusion_qualifies_where_the_convex_importer_refuses(self):
        entity, record, project, evidence = self.entity("l_shape", 0.7)
        from pmi_core.bim.geometry import extract_geometry
        old_assessment, old_quantity = extract_geometry(entity, record, project, evidence)
        self.assertEqual(old_assessment.status, "unsupported")
        self.assertIsNone(old_quantity)
        assessment, quantity = gq().extract_geometry_qualified(entity, record, project, evidence)
        self.assertEqual(assessment.status, "valid")
        self.assertTrue(close(quantity.value, 3.0 * 0.7))

    def test_curved_circle_profile_is_refused_even_though_the_old_importer_measures_its_polygon(self):
        entity, record, project, evidence = self.entity("circle", 0.7)
        from pmi_core.bim.geometry import extract_geometry
        self.assertEqual(extract_geometry(entity, record, project, evidence)[0].status, "valid")   # mesher-dependent
        assessment, quantity = gq().extract_geometry_qualified(entity, record, project, evidence)
        self.assertEqual(assessment.status, "refused")
        self.assertTrue((assessment.reason or "").startswith("CURVED_GEOMETRY_NOT_QUALIFIED"), assessment.reason)
        self.assertIsNone(quantity)
        self.assertEqual(assessment.element_id, record.id)

    def test_entity_without_a_body_is_not_qualified(self):
        entity, record, project, evidence = self.entity("rect")
        entity.Representation = None
        assessment, quantity = gq().extract_geometry_qualified(entity, record, project, evidence)
        self.assertNotEqual(assessment.status, "valid")
        self.assertIsNone(quantity)


class QualifyIfcModelTests(unittest.TestCase):
    def rows(self, key):
        path = gf.require_registered(key)
        return path, gq().qualify_ifc_model(path)

    def test_report_carries_scope_tolerance_and_source_hash(self):
        path, report = self.rows("R0")
        self.assertEqual(report["source_sha256"], gf.REGISTERED["R0"][1])
        self.assertEqual(report["source_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(report["scope"], "hypothetical_fixture_only")
        self.assertIs(report["real_project_eligible"], False)
        self.assertEqual(report["tolerance"]["eps_len_m"], 1e-6)
        self.assertEqual(report["tolerance"]["rule"], "C")
        self.assertIn("not AP-TOL", report["tolerance"]["label"])

    def test_rows_are_keyed_by_ifc_globalid_and_no_other_identity_is_used(self):
        import ifcopenshell
        path, report = self.rows("R0")
        model = ifcopenshell.open(str(path))
        expected = {e.GlobalId: e.is_a() for e in model.by_type("IfcElement")}
        self.assertEqual({k: v["ifc_class"] for k, v in report["elements"].items()}, expected)
        text = json.dumps(report).lower()
        for forbidden in ("application_id", "applicationid", "speckle", "viewer_object_id", "viewerobject"):
            self.assertNotIn(forbidden, text)
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        gq().qualify_ifc_model(path)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)    # read-only

    def test_r0_rows_are_qualified_with_si_volumes(self):
        _, report = self.rows("R0")
        by_name = {r["name"]: r for r in report["elements"].values()}
        self.assertEqual(set(by_name), {"Beam", "Column", "Slab"})
        for name, volume in (("Beam", 0.8), ("Column", 0.48), ("Slab", 2.4)):    # millimetre file -> m3
            self.assertTrue(by_name[name]["qualified"])
            self.assertEqual(by_name[name]["basis"], BASIS)
            self.assertTrue(close(by_name[name]["qualified_volume_m3"], volume, rel=1e-9), (name, by_name[name]))

    def test_report_is_deterministic_and_json_serialisable(self):
        path, report = self.rows("S4_V1")
        self.assertEqual(report, gq().qualify_ifc_model(path))
        json.dumps(report)

    def test_s4_v1_every_element_qualifies_total_12_320(self):
        _, report = self.rows("S4_V1")
        rows = list(report["elements"].values())
        self.assertEqual(len(rows), 9)
        self.assertTrue(all(r["qualified"] for r in rows))
        expected = {"B": 0.504, "C": 0.528, "S": 8.192}
        for r in rows:
            self.assertTrue(close(r["qualified_volume_m3"], expected[r["name"][0]], rel=1e-12), r["name"])
        self.assertTrue(close(sum(r["qualified_volume_m3"] for r in rows), 12.320, rel=1e-12))

    def test_s4_v2_nonconvex_columns_qualify_at_0_8345_total_13_510(self):
        _, report = self.rows("S4_V2")
        rows = {r["name"]: r for r in report["elements"].values()}
        self.assertEqual(len(rows), 9)
        self.assertTrue(all(r["qualified"] for r in rows.values()))
        for name in ("C01", "C02", "C03", "C04"):
            self.assertTrue(close(rows[name]["qualified_volume_m3"], 0.8345, rel=1e-12), name)
        for name in ("B01", "B02", "B03", "B04"):
            self.assertTrue(close(rows[name]["qualified_volume_m3"], 0.495, rel=1e-12), name)
        self.assertTrue(close(rows["S01"]["qualified_volume_m3"], 8.192, rel=1e-12))
        self.assertTrue(close(sum(r["qualified_volume_m3"] for r in rows.values()), 13.510, rel=1e-12))

    def test_s1_originals_are_individually_valid_boxes(self):
        for key, total in (("S1_V1", 14.032), ("S1_V2", 15.292)):
            with self.subTest(key=key):
                _, report = self.rows(key)
                rows = list(report["elements"].values())
                self.assertTrue(all(r["qualified"] for r in rows))
                self.assertTrue(close(sum(r["qualified_volume_m3"] for r in rows), total, rel=1e-12))

    def test_curved_extrusion_row_is_refused_with_the_curved_code(self):
        directory = gf.tempdir(self)
        guid = gf.write_extrusion_ifc(directory / "circle.ifc", "circle", 0.7)
        report = gq().qualify_ifc_model(directory / "circle.ifc")
        row = report["elements"][guid]
        self.assertFalse(row["qualified"])
        self.assertEqual(row["refusal_code"], "CURVED_GEOMETRY_NOT_QUALIFIED")
        self.assertIsNone(row["qualified_volume_m3"])

    def test_nonconvex_extrusion_row_qualifies(self):
        directory = gf.tempdir(self)
        guid = gf.write_extrusion_ifc(directory / "l.ifc", "l_shape", 0.7)
        row = gq().qualify_ifc_model(directory / "l.ifc")["elements"][guid]
        self.assertTrue(row["qualified"])
        self.assertTrue(close(row["qualified_volume_m3"], 2.1))


class ParityWithRepresentedBodyVolumeTests(unittest.TestCase):
    """For every element the convex importer accepts, the qualified volume equals represented_body_volume
    to a relative 1e-12 (same formula, same weld)."""

    def parity(self, key, only_convex=True):
        import ifcopenshell
        from pmi_core.bim.geometry import extract_geometry
        from pmi_core.schemas.bim import stable_id
        from pmi_core.validation.bim import Evidence
        path = gf.require_registered(key)
        model = ifcopenshell.open(str(path))
        project = model.by_type("IfcProject")[0]
        compared = 0
        for entity in model.by_type("IfcElement"):
            record = SimpleNamespace(id=stable_id("rec", entity.GlobalId), global_id=entity.GlobalId)
            evidence = Evidence("v", path.as_uri(), "0" * 64)
            old_assessment, old_quantity = extract_geometry(entity, record, project, evidence)
            new_assessment, new_quantity = gq().extract_geometry_qualified(entity, record, project, evidence)
            with self.subTest(file=key, element=entity.Name):
                if old_assessment.status == "valid":
                    self.assertEqual(old_quantity.basis, "represented_body_volume")
                    self.assertEqual(new_assessment.status, "valid")
                    self.assertEqual(new_quantity.basis, BASIS)
                    self.assertLessEqual(abs(new_quantity.value - old_quantity.value), 1e-12 * old_quantity.value)
                    self.assertEqual(new_quantity.unit, old_quantity.unit)
                    compared += 1
                else:
                    self.assertEqual(old_assessment.status, "unsupported")      # the non-convex C0x
                    self.assertEqual(new_assessment.status, "valid")
        return compared

    def test_parity_on_r0_controlled_frame(self):
        self.assertEqual(self.parity("R0"), 3)

    def test_parity_on_speckle_frame(self):
        self.assertEqual(self.parity("SPECKLE_FRAME"), 3)

    def test_parity_on_s4_v1_convex_elements(self):
        self.assertEqual(self.parity("S4_V1"), 9)

    def test_parity_on_s4_v2_convex_elements_and_extension_to_nonconvex_columns(self):
        self.assertEqual(self.parity("S4_V2"), 5)      # B01-B04, S01 are accepted by both; C01-C04 only by the new path


class IsolationTests(unittest.TestCase):
    """The new basis must be unreachable from every existing consumer (proposal 5.1, section 7 item 7)."""

    ALLOWED = {"pmi_core/bim/geometry_qualified.py", "tests/test_geometry_qualified.py",
               "tests/test_solid_intersection.py", "tests/geometry_fixtures.py"}
    SKIP_DIRS = {".git", "__pycache__", "node_modules", "outputs"}

    # sha256 recorded 2026-11-30 at the start of T09 Phase 1; engineering.py is stored CRLF in this checkout
    # (second digest = LF-normalised), the others are LF.
    PROTECTED = {
        "pmi_core/bim/geometry.py": ("109ac59e3a35f4157301015c6f7eaee7cf7f72dbbb43cd1db0767ac30c05bb6f",),
        "pmi_core/adapters/ifc.py": ("933308bbbf6403070fdc227678df9493b13a7f0fc9fd1a97cea916f6593f016b",),
        "pmi_core/construction/classification.py": ("76f41b74827d2d033409014c99f864ea8784850899055f2a2e6ef84b834dafa4",),
        "pmi_core/construction/engine.py": ("3ddb2dd8f02afa281757c8c018e9d6527abb9d8a8599067cad53195f57e98b4a",),
        "pmi_core/bim/quantities.py": ("544d78b70de8ca87a69c04ee12996f206e851fbe4b70683879edae4ce0a9fed7",),
        "research/implementation/speckle_milestone/engineering.py": (
            "b047d653e63581404b0e702654d30ccafada673598f9419957523192a1bcdd68",
            "95292c78dca662e47b58aa6e231085b9af1276ee5f7453b7961ca804f63289ff"),
    }

    def python_files(self):
        for folder, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in self.SKIP_DIRS and not d.startswith(".venv")]
            for name in files:
                if name.endswith(".py"):
                    yield Path(folder, name)

    def test_no_existing_module_reads_the_qualified_basis(self):
        offenders = []
        for path in self.python_files():
            rel = path.relative_to(ROOT).as_posix()
            if rel in self.ALLOWED:
                continue
            if BASIS in path.read_text(encoding="utf-8", errors="ignore"):
                offenders.append(rel)
        self.assertEqual(offenders, [])

    def test_protected_core_files_are_byte_identical_and_do_not_import_the_new_modules(self):
        for rel, digests in self.PROTECTED.items():
            data = (ROOT / rel).read_bytes()
            actual = {hashlib.sha256(data).hexdigest(), hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()}
            with self.subTest(file=rel):
                self.assertTrue(actual & set(digests), (rel, actual))
                text = data.decode("utf-8", errors="ignore")
                for name in ("geometry_qualified", "solid_intersection", BASIS):
                    self.assertNotIn(name, text)

    def test_existing_geometry_module_still_selects_only_its_own_basis(self):
        from pmi_core.bim import geometry as old
        self.assertNotIn(BASIS, Path(old.__file__).read_text(encoding="utf-8"))
        v, f = gf.cube([0, 0, 0])
        probe = SimpleNamespace(verts=v.ravel().tolist(), faces=f.ravel().tolist())
        self.assertAlmostEqual(old._volume(probe), 1.0, places=12)

    def test_importing_the_new_module_does_not_change_the_old_one(self):
        from pmi_core.bim import geometry as old
        before = {k: id(v) for k, v in vars(old).items() if callable(v)}
        gq()
        self.assertEqual(before, {k: id(v) for k, v in vars(old).items() if callable(v)})


class PreconditionAndIdentityTests(unittest.TestCase):
    """Verifier V2 (appended): one fixture per PRECONDITION_* code and for DUPLICATE_OR_MISSING_GLOBALID."""

    def report(self, columns=({"profile": "rect"},), **kw):
        path = gf.tempdir(self) / "fixture.ifc"
        guids = gf.write_columns_ifc(path, list(columns), **kw)
        return guids, gq().qualify_ifc_model(path)

    def assertRowRefused(self, report, guid, code):
        row = report["elements"][guid]
        self.assertFalse(row["qualified"], row)
        self.assertEqual(row["refusal_code"], code, row)
        self.assertIsNone(row["qualified_volume_m3"])
        self.assertIsNone(row["basis"])

    def test_positive_control_one_metre_unit_fine_precision_qualifies(self):
        (guid,), report = self.report()
        self.assertTrue(report["elements"][guid]["qualified"])
        self.assertTrue(close(report["elements"][guid]["qualified_volume_m3"], 0.4 * 0.6 * 0.7))

    def test_precondition_length_unit_missing_or_ambiguous(self):
        self.assertIn("PRECONDITION_LENGTH_UNIT", gq().PRECONDITION_CODES)
        for units in ((), ("METRE", "MILLIMETRE")):
            with self.subTest(units=units):
                (guid,), report = self.report(length_units=units)
                self.assertRowRefused(report, guid, "PRECONDITION_LENGTH_UNIT")

    def test_precondition_declared_precision_missing_or_coarser_than_1e_4_m(self):
        self.assertIn("PRECONDITION_DECLARED_PRECISION", gq().PRECONDITION_CODES)
        for precision in (None, 1e-3):
            with self.subTest(precision=precision):
                (guid,), report = self.report(precision=precision)
                self.assertRowRefused(report, guid, "PRECONDITION_DECLARED_PRECISION")
        (guid,), report = self.report(precision=1e-4)                      # exactly at the limit: accepted
        self.assertTrue(report["elements"][guid]["qualified"])

    def test_precondition_coordinate_extent_beyond_1e4_m(self):
        self.assertIn("PRECONDITION_COORDINATE_EXTENT", gq().PRECONDITION_CODES)
        (guid,), report = self.report(columns=({"profile": "rect", "location": (2e4, 0.0, 0.0)},))
        self.assertRowRefused(report, guid, "PRECONDITION_COORDINATE_EXTENT")

    def test_precondition_rigid_placement(self):
        # IfcAxis2Placement3D cannot express a non-rigid transform (ifcopenshell orthonormalises it), so the
        # placement matrix is replaced by a scaled one with a mock: this tests the gate, not an IFC encoding.
        from unittest import mock
        import ifcopenshell.util.shape
        self.assertIn("PRECONDITION_RIGID_PLACEMENT", gq().PRECONDITION_CODES)
        real = ifcopenshell.util.shape.get_shape_matrix

        def scaled(shape):
            matrix = np.array(real(shape), float)
            matrix[:3, :3] *= 1.01
            return matrix
        with mock.patch.object(ifcopenshell.util.shape, "get_shape_matrix", scaled):
            (guid,), report = self.report()
        self.assertRowRefused(report, guid, "PRECONDITION_RIGID_PLACEMENT")

    def test_duplicate_global_id_is_refused_for_every_carrier(self):
        import ifcopenshell.guid
        guid = ifcopenshell.guid.new()
        _, report = self.report(columns=({"profile": "rect", "guid": guid},
                                         {"profile": "rect", "guid": guid, "location": (5.0, 0.0, 0.0)}))
        self.assertEqual(list(report["elements"]), [guid])
        self.assertRowRefused(report, guid, "DUPLICATE_OR_MISSING_GLOBALID")
        self.assertEqual(report["summary"]["duplicate_global_ids"], [guid])


class IncludePairsReportTests(unittest.TestCase):
    """Verifier V1 (appended): the pair section of qualify_ifc_model gates on refused elements too."""

    def test_s4_v1_and_v2_pairs_qualify_with_16_face_contacts(self):
        for key in ("S4_V1", "S4_V2"):
            with self.subTest(key=key):
                path = gf.require_registered(key)
                pairs = gq().qualify_ifc_model(path, include_pairs=True)["pairs"]
                json.dumps(pairs)
                self.assertIs(pairs["qualified"], True)
                self.assertEqual(pairs["counts"], {"CONTACT_FACE": 16, "DISJOINT": 20})
                self.assertEqual(len(pairs["pairs"]), 36)
                self.assertEqual(pairs["scope"], "hypothetical_fixture_only")

    def test_a_refused_element_makes_the_pair_report_unqualified(self):
        path = gf.tempdir(self) / "mixed.ifc"
        rect, circle = gf.write_columns_ifc(path, [{"profile": "rect"},
                                                   {"profile": "circle", "location": (5.0, 0.0, 0.0)}])
        report = gq().qualify_ifc_model(path, include_pairs=True)
        self.assertEqual(report["elements"][circle]["refusal_code"], "CURVED_GEOMETRY_NOT_QUALIFIED")
        pairs = report["pairs"]
        self.assertIs(pairs["qualified"], False)
        self.assertEqual(pairs["counts"], {"UNQUALIFIED_OPERAND": 1})
        (row,) = pairs["pairs"]
        self.assertEqual(row["classification"], "UNQUALIFIED_OPERAND")
        self.assertTrue(row["refused"])
        self.assertEqual(pairs["operands"][circle]["refusal_code"], "CURVED_GEOMETRY_NOT_QUALIFIED")
        self.assertTrue(pairs["operands"][rect]["qualified"])

    def test_positive_control_two_rect_columns_qualify(self):
        path = gf.tempdir(self) / "two.ifc"
        gf.write_columns_ifc(path, [{"profile": "rect"}, {"profile": "rect", "location": (5.0, 0.0, 0.0)}])
        pairs = gq().qualify_ifc_model(path, include_pairs=True)["pairs"]
        self.assertIs(pairs["qualified"], True)
        self.assertEqual(pairs["counts"], {"DISJOINT": 1})

    def test_a_single_refused_element_model_is_not_qualified(self):
        path = gf.tempdir(self) / "one.ifc"
        gf.write_columns_ifc(path, [{"profile": "circle"}])
        pairs = gq().qualify_ifc_model(path, include_pairs=True)["pairs"]
        self.assertIs(pairs["qualified"], False)
        self.assertEqual(pairs["pairs"], [])


if __name__ == "__main__":
    unittest.main()
