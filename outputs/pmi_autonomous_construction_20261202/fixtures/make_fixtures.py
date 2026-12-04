"""Deterministic generator of SYNTHETIC reinforced-concrete IFC4 fixtures.

Scope: hypothetical_fixture_only, real_project_eligible: false.  These models
are independent of S4 (different plans, dimensions, GlobalIds) and of each
other.  Run from the repo root:

    .\\.venv\\Scripts\\python.exe -B outputs/pmi_autonomous_construction_20261202/fixtures/make_fixtures.py

Reusable builders (also used by the tests to write revised variants to a temp
dir): build_small_frame, small_frame_revised, build_multistorey_core,
multistorey_core_extra_storey, build_edge_cases.

All GlobalIds are uuid5-derived from (fixture file, class, name) so unchanged
elements keep the same GlobalId in revised variants.  The header timestamp is
fixed, so reruns are byte-stable (sha256 recorded in manifest.json).
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.guid

HERE = os.path.dirname(os.path.abspath(__file__))
NS = uuid.uuid5(uuid.NAMESPACE_URL, "pmi-fixtures/synthetic/autonomous-construction/20261202")
FIXED_TS = "2026-12-02T00:00:00"
SCOPE = "hypothetical_fixture_only"
CONCRETE = "Concrete C30/37"
STEEL = "Structural Steel S355"


# --------------------------------------------------------------------- core
class Model:
    def __init__(self, fname: str, project_name: str):
        self.fname = fname
        self.f = ifcopenshell.api.run("project.create_file", version="IFC4")
        f = self.f
        self.project = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name=project_name)
        units = [ifcopenshell.api.run("unit.add_si_unit", f, unit_type="LENGTHUNIT"),
                 ifcopenshell.api.run("unit.add_si_unit", f, unit_type="AREAUNIT"),
                 ifcopenshell.api.run("unit.add_si_unit", f, unit_type="VOLUMEUNIT")]
        ifcopenshell.api.run("unit.assign_unit", f, units=units)   # SI metre, no prefix
        ctx = ifcopenshell.api.run("context.add_context", f, context_type="Model")
        self.body = ifcopenshell.api.run(
            "context.add_context", f, context_type="Model", context_identifier="Body",
            target_view="MODEL_VIEW", parent=ctx)
        self.site = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcSite", name="Synthetic Site")
        self.building = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuilding", name="Synthetic Building")
        ifcopenshell.api.run("aggregate.assign_object", f, products=[self.site], relating_object=self.project)
        ifcopenshell.api.run("aggregate.assign_object", f, products=[self.building], relating_object=self.site)
        self.storeys = {}
        self.materials = {}

    def storey(self, name: str, elevation: float):
        s = ifcopenshell.api.run("root.create_entity", self.f, ifc_class="IfcBuildingStorey", name=name)
        s.Elevation = float(elevation)
        ifcopenshell.api.run("aggregate.assign_object", self.f, products=[s], relating_object=self.building)
        self.storeys[name] = s
        return s

    def material(self, name: str, category: str):
        if name not in self.materials:
            m = ifcopenshell.api.run("material.add_material", self.f, name=name, category=category)
            self.materials[name] = m
        return self.materials[name]

    # geometry -----------------------------------------------------------
    def _solid(self, profile, depth, loc, axis, ref):
        f = self.f
        pos = f.create_entity(
            "IfcAxis2Placement3D",
            Location=f.create_entity("IfcCartesianPoint", Coordinates=[float(c) for c in loc]),
            Axis=f.create_entity("IfcDirection", DirectionRatios=[float(c) for c in axis]),
            RefDirection=f.create_entity("IfcDirection", DirectionRatios=[float(c) for c in ref]))
        return f.create_entity(
            "IfcExtrudedAreaSolid", SweptArea=profile, Position=pos,
            ExtrudedDirection=f.create_entity("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            Depth=float(depth))

    def _rect(self, dx, dy):
        return self.f.create_entity("IfcRectangleProfileDef", ProfileType="AREA",
                                    XDim=float(dx), YDim=float(dy))

    def _poly(self, pts, voids=()):
        f = self.f

        def curve(p):
            pl = [f.create_entity("IfcCartesianPoint", Coordinates=[float(a), float(b)]) for a, b in p]
            pl.append(pl[0])
            return f.create_entity("IfcPolyline", Points=pl)
        if voids:
            return f.create_entity("IfcArbitraryProfileDefWithVoids", ProfileType="AREA",
                                   OuterCurve=curve(pts), InnerCurves=[curve(v) for v in voids])
        return f.create_entity("IfcArbitraryClosedProfileDef", ProfileType="AREA", OuterCurve=curve(pts))

    def _attach(self, ifc_class, name, solid, storey, material, tag=None):
        f = self.f
        el = ifcopenshell.api.run("root.create_entity", f, ifc_class=ifc_class, name=name)
        if tag:
            el.Tag = tag
        ifcopenshell.api.run("geometry.edit_object_placement", f, product=el)
        if solid is not None:
            rep = f.create_entity("IfcShapeRepresentation", ContextOfItems=self.body,
                                  RepresentationIdentifier="Body", RepresentationType="SweptSolid",
                                  Items=[solid])
            el.Representation = f.create_entity("IfcProductDefinitionShape", Representations=[rep])
        if storey is not None:
            ifcopenshell.api.run("spatial.assign_container", f, products=[el], relating_structure=storey)
        if material is not None:
            ifcopenshell.api.run("material.assign_material", f, products=[el], material=material)
        return el

    def qto(self, el, qto_name, volume):
        q = ifcopenshell.api.run("pset.add_qto", self.f, product=el, name=qto_name)
        ifcopenshell.api.run("pset.edit_qto", self.f, qto=q, properties={"NetVolume": round(float(volume), 6)})

    # element helpers (all in metres, z up) ------------------------------
    def vbox(self, cls, name, cx, cy, z0, dx, dy, h, storey, mat, qto=None):
        """Vertical prism, plan rectangle dx*dy centred (cx,cy), base z0, height h."""
        s = self._solid(self._rect(dx, dy), h, (cx, cy, z0), (0, 0, 1), (1, 0, 0))
        el = self._attach(cls, name, s, storey, mat)
        if qto:
            self.qto(el, qto, dx * dy * h)
        return el

    def beam(self, name, x0, y0, x1, y1, ztop, width, depth, storey, mat, qto=None):
        """Axis-aligned horizontal beam, top face at ztop, between (x0,y0) and (x1,y1)."""
        if abs(y1 - y0) < 1e-9:
            length = abs(x1 - x0)
            # extrusion axis +x, local x -> world y, local y -> world z
            loc = (min(x0, x1), y0, ztop - depth / 2.0)
            axis, ref = (1, 0, 0), (0, 1, 0)
        else:
            length = abs(y1 - y0)
            # extrusion axis +y, local x -> world x, local y -> world -z
            loc = (x0, min(y0, y1), ztop - depth / 2.0)
            axis, ref = (0, 1, 0), (1, 0, 0)
        s = self._solid(self._rect(width, depth), length, loc, axis, ref)
        el = self._attach("IfcBeam", name, s, storey, mat)
        if qto:
            self.qto(el, qto, width * depth * length)
        return el

    def slab(self, name, pts, voids, z0, thick, storey, mat, qto=None, cls="IfcSlab"):
        s = self._solid(self._poly(pts, voids), thick, (0, 0, z0), (0, 0, 1), (1, 0, 0))
        el = self._attach(cls, name, s, storey, mat)
        if qto:
            area = _area(pts) - sum(_area(v) for v in voids)
            self.qto(el, qto, area * thick)
        return el

    def finish(self, path: str):
        f = self.f
        # deterministic GlobalIds: by (class, Name) when named, else by class + step id
        seen = set()
        for e in sorted(f.by_type("IfcRoot"), key=lambda x: x.id()):
            nm = getattr(e, "Name", None)
            key = f"{self.fname}/{e.is_a()}/{nm}" if nm else f"{self.fname}/{e.is_a()}/#{e.id()}"
            if key in seen:
                key += f"#{e.id()}"
            seen.add(key)
            e.GlobalId = ifcopenshell.guid.compress(uuid.uuid5(NS, key).hex)
        # api set-ordering is hash-dependent: sort multi-valued attributes by step id
        for cls, attr in (("IfcRelContainedInSpatialStructure", "RelatedElements"),
                          ("IfcRelAssociatesMaterial", "RelatedObjects"),
                          ("IfcRelAggregates", "RelatedObjects"),
                          ("IfcRelDefinesByProperties", "RelatedObjects"),
                          ("IfcUnitAssignment", "Units")):
            for r in f.by_type(cls):
                setattr(r, attr, sorted(getattr(r, attr), key=lambda x: x.id()))
        h = f.header
        h.file_name.time_stamp = FIXED_TS
        h.file_name.name = self.fname
        h.file_name.author = ("synthetic",)
        h.file_name.organization = ("PMI fixtures",)
        h.file_name.originating_system = "pmi make_fixtures.py"
        h.file_description.description = (f"ViewDefinition [ReferenceView]", f"{SCOPE}; synthetic; independent of S4")
        f.write(path)
        return path


def _area(pts):
    a = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return abs(a) / 2.0


# ------------------------------------------------------------ A small frame
def build_small_frame(path: str, revised: bool = False) -> str:
    """Single level L-layout frame: 3 columns, 2 beams, 1 L-shaped slab, no footings."""
    m = Model("small_frame.ifc", "Small L Frame (synthetic)")
    st = m.storey("Level 1", 0.0)
    c = m.material(CONCRETE, "concrete")
    top, slab_t = 2.9, 0.18
    zs = top - slab_t              # slab bottom = column top
    cols = [("C1", 0.0, 0.0, 0.30, 0.50), ("C2", 5.0, 0.0, 0.30, 0.50), ("C3", 0.0, 4.5, 0.30, 0.50)]
    if revised:
        cols = [("C1", 0.0, 0.0, 0.30, 0.50), ("C2", 5.0, 0.0, 0.50, 0.70)]   # C2 resized, C3 removed
    bw, bd = 0.25, 0.40
    zb = zs - bd                    # beam base = column top (face-to-face contact)
    for n, x, y, dx, dy in cols:
        m.vbox("IfcColumn", n, x, y, 0.0, dx, dy, zb, st, c,
               qto="Qto_ColumnBaseQuantities" if n == "C1" else None)
    m.beam("B1", bw / 2, 0.0, 5.0, 0.0, zs, bw, bd, st, c, qto="Qto_BeamBaseQuantities")
    m.beam("B2", 0.0, 0.0, 0.0, 4.5, zs, bw, bd, st, c)
    if revised:
        m.beam("B3", 5.0, 0.125, 5.0, 2.0, zs, bw, bd, st, c)       # added
    pts = [(-0.25, -0.40), (5.40, -0.40), (5.40, 1.90), (1.90, 1.90), (1.90, 4.75), (-0.25, 4.75)]
    m.slab("S1", pts, (), zs, slab_t, st, c, qto="Qto_SlabBaseQuantities")
    return m.finish(path)


def small_frame_revised(path: str) -> str:
    """Revised variant: C2 resized, C3 removed, beam B3 added."""
    return build_small_frame(path, revised=True)


# ----------------------------------------------------- B multistorey core
def build_multistorey_core(path: str, elevations=(0.0, 3.2, 6.0), top: float = 8.8,
                           misleading: bool = True) -> str:
    """3 storeys (non-uniform), pad+strip footings, C-shaped wall core, perimeter columns."""
    m = Model("multistorey_core.ifc", "Multistorey Core (synthetic)")
    c = m.material(CONCRETE, "concrete")
    names = [f"Level {i + 1}" for i in range(len(elevations))]
    if misleading and len(names) > 1:
        names[1] = "Level 99"       # misleading: geometry, not names, must drive phases
    sts = [m.storey(n, e) for n, e in zip(names, elevations)]
    tops = list(elevations[1:]) + [top]
    gx, gy = [0.0, 4.0, 8.0], [0.0, 6.0]
    cw, bw, bd, slab_t = 0.45, 0.30, 0.45, 0.20
    fz = 0.6
    # footings (top at z = 0): pads under columns, strip under the core
    for ix, x in enumerate(gx):
        for iy, y in enumerate(gy):
            m.vbox("IfcFooting", f"F-pad-{ix}{iy}", x, y, -fz, 1.6, 1.6, fz, sts[0], c,
                   qto="Qto_FootingBaseQuantities" if (ix, iy) == (0, 0) else None)
    m.vbox("IfcFooting", "F-strip-core", 4.0, 3.0, -fz, 2.8, 2.0, fz, sts[0], c)
    # C-shaped core, continuous over all storeys (z 0..top), open to +x side
    hcore = top
    m.vbox("IfcWall", "Core-W-south", 4.0, 2.4, 0.0, 2.4, 0.25, hcore, sts[0], c, qto="Qto_WallBaseQuantities")
    m.vbox("IfcWall", "Core-W-north", 4.0, 3.6, 0.0, 2.4, 0.25, hcore, sts[0], c)
    m.vbox("IfcWall", "Core-W-west", 2.925, 3.0, 0.0, 0.25, 0.95, hcore, sts[0], c)
    # core outer footprint for the slab opening: x 2.8..5.2, y 2.275..3.725
    void = [(2.8, 2.275), (5.2, 2.275), (5.2, 3.725), (2.8, 3.725)]
    half = cw / 2
    for i, (st, z0, z1) in enumerate(zip(sts, elevations, tops)):
        zs = z1 - slab_t
        zb = zs - bd                # beam base = column top
        for ix, x in enumerate(gx):
            for iy, y in enumerate(gy):
                m.vbox("IfcColumn", f"C-L{i + 1}-{ix}{iy}", x, y, z0, cw, cw, zb - z0, st, c,
                       qto="Qto_ColumnBaseQuantities" if (i, ix, iy) == (0, 0, 0) else None)
        for iy, y in enumerate(gy):
            m.beam(f"B-L{i + 1}-x{iy}", gx[0], y, gx[-1], y, zs, bw, bd, st, c)
        m.beam(f"B-L{i + 1}-y0", 0.0, 0.15, 0.0, 5.85, zs, bw, bd, st, c)
        m.beam(f"B-L{i + 1}-y2", 8.0, 0.15, 8.0, 5.85, zs, bw, bd, st, c)
        m.beam(f"B-L{i + 1}-y1a", 4.0, 0.15, 4.0, 2.275, zs, bw, bd, st, c)
        m.beam(f"B-L{i + 1}-y1b", 4.0, 3.725, 4.0, 5.85, zs, bw, bd, st, c)
        outer = [(-half, -half), (8 + half, -half), (8 + half, 6 + half), (-half, 6 + half)]
        roof = i == len(sts) - 1
        m.slab("Roof-Slab" if roof else f"Slab-L{i + 1}", outer, [void], zs, slab_t, st, c,
               qto="Qto_SlabBaseQuantities" if roof else None)
    return m.finish(path)


def multistorey_core_extra_storey(path: str) -> str:
    """Revised variant: an additional 4th storey (8.8) and the roof moved to 11.4."""
    return build_multistorey_core(path, elevations=(0.0, 3.2, 6.0, 8.8), top=11.4)


# --------------------------------------------------------------- C edge cases
def build_edge_cases(path: str) -> str:
    m = Model("edge_cases.ifc", "Edge Cases (synthetic)")
    st = m.storey("Level 1", 0.0)
    c = m.material(CONCRETE, "concrete")
    steel = m.material(STEEL, "steel")
    m.vbox("IfcWall", "E-Wall", 1.5, 0.1, 0.0, 3.0, 0.2, 2.8, st, c, qto="Qto_WallBaseQuantities")
    m.slab("E-Slab", [(-0.5, -0.5), (3.5, -0.5), (3.5, 2.5), (-0.5, 2.5)], (), 2.8, 0.2, st, c,
           qto="Qto_SlabBaseQuantities")
    # steel I-beam (unsupported material)
    f = m.f
    prof = f.create_entity("IfcIShapeProfileDef", ProfileType="AREA", OverallWidth=0.15, OverallDepth=0.30,
                           WebThickness=0.007, FlangeThickness=0.011)
    s = m._solid(prof, 3.0, (6.0, 0.0, 2.65), (1, 0, 0), (0, 1, 0))
    m._attach("IfcBeam", "E-Steel-Beam", s, st, steel)
    # unsupported classes
    m._attach("IfcStair", "E-Stair", m._solid(m._rect(1.2, 3.0), 1.5, (8.0, 0.0, 0.0), (0, 0, 1), (1, 0, 0)), st, None)
    m._attach("IfcWindow", "E-Window", m._solid(m._rect(1.0, 0.1), 1.2, (1.5, 0.1, 0.9), (0, 0, 1), (1, 0, 0)), st, None)
    # geometry failure: concrete column with NO representation
    m._attach("IfcColumn", "E-Column-NoRep", None, st, c)
    # column without storey containment
    m.vbox("IfcColumn", "E-Column-NoStorey", 12.0, 0.0, 0.0, 0.4, 0.4, 3.0, None, c)
    return m.finish(path)


# ------------------------------------------------------------------ manifest
def _counts(ifc_path):
    f = ifcopenshell.open(ifc_path)
    out = {}
    for cls in ("IfcColumn", "IfcBeam", "IfcSlab", "IfcFooting", "IfcWall", "IfcStair", "IfcWindow"):
        n = len(f.by_type(cls))
        if n:
            out[cls] = n
    return f, out


def _sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


NOTES = {
    "small_frame.ifc": {
        "description": "Single-level L-layout frame: 3 columns 0.30x0.50, 2 beams 0.25x0.40, 1 L-shaped slab 0.18 m, no footings; 2.9 m top.",
        "expected_phase_properties": [
            "no foundation phase (no IfcFooting, nothing below the lowest vertical base)",
            "single level: must not produce floor-by-floor phases",
            "1 lift of vertical elements (3 columns), 1 deck (2 beams + slab)",
            "plan footprint is not square; columns are 0.30x0.50 (non-square)"],
        "revised_variant": "small_frame_revised(): C2 resized to 0.50x0.70, C3 removed, beam B3 added (GlobalIds of unchanged elements are identical)",
    },
    "multistorey_core.ifc": {
        "description": "3 storeys (elevations 0, 3.2, 6.0; top 8.8): 6 pad footings + 1 strip footing, C-shaped 3-wall core continuous 0..8.8 m, 6 perimeter columns/storey, 6 beams/storey (2 full x-beams, 2 edge y-beams, 2 y-beam stubs touching the core); SI metre units, slab per storey with core opening, roof slab on top.",
        "expected_phase_properties": [
            "foundation phase present (IfcFooting, top at z=0)",
            "repeated lifts: 3 lifts of 6 columns with the same footprint (repeated structural cycle)",
            "3 decks (slab tops at 3.2, 6.0, 8.8); non-uniform storey heights (3.2, 2.8, 2.8)",
            "structural core: 3 walls continuous across all storeys (wall_stack), not split per storey",
            "storey 2 is deliberately named 'Level 99': phases must be driven by geometry not names",
            "roof/top deck: the top slab above the last lift",
            "no column lies in the core; walls are wall stack, not column stack"],
        "revised_variant": "multistorey_core_extra_storey(): adds a 4th storey at 8.8 m with roof at 11.4 m",
    },
    "edge_cases.ifc": {
        "description": "Edge cases: IfcWall + IfcSlab pair (concrete), steel IfcBeam, IfcStair, IfcWindow, IfcColumn with no representation, IfcColumn with no storey containment.",
        "expected_phase_properties": [
            "unsupported list must contain: E-Steel-Beam (non-concrete material), E-Stair and E-Window (unsupported classes), E-Column-NoRep (geometry failure)",
            "supported elements: E-Wall, E-Slab, E-Column-NoStorey (storey_global_id null)",
            "no foundation phase; the wall supports the slab (contact at z=2.8)",
            "nothing may be silently dropped or invented for the unsupported elements"],
    },
}


def main(out_dir: str = HERE) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    builders = {
        "small_frame.ifc": build_small_frame,
        "multistorey_core.ifc": build_multistorey_core,
        "edge_cases.ifc": build_edge_cases,
    }
    fixtures = []
    for name, fn in builders.items():
        p = os.path.join(out_dir, name)
        fn(p)
        f, counts = _counts(p)
        storeys = sorted(((s.Name, float(s.Elevation)) for s in f.by_type("IfcBuildingStorey")), key=lambda t: t[1])
        entry = {
            "file": name, "sha256": _sha(p), "bytes": os.path.getsize(p), "schema": f.schema,
            "counts_per_class": counts,
            "storeys": [{"name": n, "elevation_m": e} for n, e in storeys],
            "synthetic": True, "independent_of_s4": True, "scope": SCOPE,
        }
        entry.update(NOTES[name])
        fixtures.append(entry)
    manifest = {
        "manifest_version": "pmi-fixtures/1",
        "scope": SCOPE, "real_project_eligible": False,
        "statement": ("These fixtures are SYNTHETIC, authored by make_fixtures.py, INDEPENDENT of S4 "
                      "(no shared geometry, GlobalIds or dimensions) and hypothetical_fixture_only. "
                      "No engineering approval, validation, duration, cost or schedule is implied."),
        "generator": "make_fixtures.py (ifcopenshell " + ifcopenshell.version + ")",
        "globalid_derivation": "uuid5(NAMESPACE_URL 'pmi-fixtures/synthetic/autonomous-construction/20261202', '<file>/<class>/<name>')",
        "byte_stable": True,
        "fixtures": fixtures,
    }
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return manifest


if __name__ == "__main__":
    mf = main(sys.argv[1] if len(sys.argv) > 1 else HERE)
    for fx in mf["fixtures"]:
        print(fx["file"], fx["sha256"])
