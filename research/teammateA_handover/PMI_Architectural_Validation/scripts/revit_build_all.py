"""revit_build_all: build PMI_Frame V1 + revisions V2_Columns, V3_Slab, V4_Beams
inside Revit 2027 and export each to IFC4 and IFC2X3 (base quantities on).

Run from a Dynamo Python Script node in Revit, with a project open that has the
concrete rectangular column and beam families loaded (M_Concrete-Rectangular-Column,
M_Concrete-Rectangular Beam). Node code:

    exec(open(r"<this file>", encoding="utf-8").read())

The script works on the active document: it builds V1, saves/exports it, then
swaps types for each revision and saves/exports under the revision name.

Log: scripts/logs/revit_build_all.log
"""
import clr
import os
import traceback
from datetime import datetime

clr.AddReference("RevitAPI")
clr.AddReference("RevitServices")
from Autodesk.Revit.DB import (
    BuiltInCategory, BuiltInParameter, CompoundStructure, CompoundStructureLayer,
    CurveLoop, ElementId, FamilySymbol, FilteredElementCollector, Floor, FloorType,
    Grid, IFCExportOptions, IFCVersion, Level, Line, Material,
    MaterialFunctionAssignment, SaveAsOptions, Transaction, XYZ,
)
from Autodesk.Revit.DB.Structure import StructuralType
from RevitServices.Persistence import DocumentManager
from RevitServices.Transactions import TransactionManager
from System.Collections.Generic import List

# ---------------------------------------------------------------- parameters
ROOT = r"C:\Users\ahmed\OneDrive\Desktop\researchstudio\PMI_Architectural_Validation"
LOG = os.path.join(ROOT, "scripts", "logs", "revit_build_all.log")

GRID_X = ["A", "B", "C", "D"]      # vertical grid lines at x = 0, 6, 12, 18 m
GRID_Y = ["1", "2", "3", "4"]      # horizontal grid lines at y = 0, 6, 12, 18 m
BAY = 6000.0                       # mm
LEVELS = [("Level 00", 0.0), ("Level 01", 3500.0),
          ("Level 02", 7000.0), ("Level 03", 10500.0)]

BASE = {"col": (400, 400), "beam": (300, 600), "slab": 200}
VERSIONS = [
    ("V1", os.path.join(ROOT, "01_Baseline_V1"), "PMI_Frame_V1", {}),
    ("V2_Columns", os.path.join(ROOT, "02_Revisions", "V2_Columns"),
     "PMI_Frame_V2_Columns", {"col": (500, 500)}),
    ("V3_Slab", os.path.join(ROOT, "02_Revisions", "V3_Slab"),
     "PMI_Frame_V3_Slab", {"slab": 250}),
    ("V4_Beams", os.path.join(ROOT, "02_Revisions", "V4_Beams"),
     "PMI_Frame_V4_Beams", {"beam": (300, 700)}),
]

MM = 1.0 / 304.8  # mm -> internal feet
_log = []


def log(msg):
    line = "%s %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    _log.append(line)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def collect(doc, cls=None, cat=None, types=False):
    c = FilteredElementCollector(doc)
    if cls is not None:
        c = c.OfClass(cls)
    if cat is not None:
        c = c.OfCategory(cat)
    c = c.WhereElementIsElementType() if types else c.WhereElementIsNotElementType()
    return list(c)


def ename(e):
    try:
        return e.Name
    except Exception:
        return ""


# ---------------------------------------------------------------- materials / types
def concrete_material(doc):
    mats = collect(doc, Material)
    for m in mats:
        if ename(m) == "PMI Concrete C30/37":
            return m.Id
    for m in mats:
        n = ename(m).lower()
        if "concrete" in n and ("cast" in n or "in situ" in n or "in-situ" in n):
            return m.Id
    for m in mats:
        if "concrete" in ename(m).lower():
            return m.Id
    mid = Material.Create(doc, "PMI Concrete C30/37")
    return mid


def find_family_symbol(doc, cat, keywords):
    syms = [s for s in collect(doc, FamilySymbol, cat, types=True)]
    for s in syms:
        fam = s.FamilyName.lower()
        if all(k in fam for k in keywords):
            return s
    raise Exception("No family with %s in %s. Loaded: %s" % (
        keywords, cat, sorted(set(s.FamilyName for s in syms))))


def set_dim(elem, names, mm):
    for n in names:
        p = elem.LookupParameter(n)
        if p is not None and not p.IsReadOnly:
            p.Set(mm * MM)
            return n
    raise Exception("No writable parameter %s on %s" % (names, ename(elem)))


def set_material(elem, mat_id):
    p = elem.get_Parameter(BuiltInParameter.STRUCTURAL_MATERIAL_PARAM)
    if p is not None and not p.IsReadOnly:
        p.Set(mat_id)


def framing_type(doc, base_sym, name, b, h, mat_id):
    for s in collect(doc, FamilySymbol, base_sym.Category.BuiltInCategory, types=True):
        if s.FamilyName == base_sym.FamilyName and ename(s) == name:
            return s
    s = base_sym.Duplicate(name)
    set_dim(s, ["b", "Width", "w"], b)
    set_dim(s, ["h", "Depth", "d"], h)
    set_material(s, mat_id)
    return s


def slab_type(doc, thickness, mat_id):
    name = "PMI Slab %d mm" % thickness
    fts = collect(doc, FloorType, types=True)
    for ft in fts:
        if ename(ft) == name:
            return ft
    base = next(ft for ft in fts if not ft.IsFoundationSlab and ft.GetCompoundStructure() is not None)
    ft = base.Duplicate(name)
    layer = CompoundStructureLayer(thickness * MM, MaterialFunctionAssignment.Structure, mat_id)
    cs = CompoundStructure.CreateSimpleCompoundStructure(List[CompoundStructureLayer]([layer]))
    cs.EndCap = 0
    ft.SetCompoundStructure(cs)
    p = ft.get_Parameter(BuiltInParameter.FLOOR_ATTR_DEFAULT_IS_STRUCTURAL) if hasattr(
        BuiltInParameter, "FLOOR_ATTR_DEFAULT_IS_STRUCTURAL") else None
    if p is not None and not p.IsReadOnly:
        p.Set(1)
    return ft


# ---------------------------------------------------------------- build V1
def build_levels(doc):
    levels = sorted(collect(doc, Level), key=lambda l: l.Elevation)
    for i, l in enumerate(levels):
        l.Name = "tmp_level_%d" % i
    out = []
    for i, (name, elev) in enumerate(LEVELS):
        if i < len(levels):
            lv = levels[i]
            lv.Elevation = elev * MM
        else:
            lv = Level.Create(doc, elev * MM)
        lv.Name = name
        out.append(lv)
    for extra in levels[len(LEVELS):]:
        doc.Delete(extra.Id)
    return out


def build_grids(doc):
    ext = 2000.0
    span = BAY * (len(GRID_X) - 1)
    for i, n in enumerate(GRID_X):
        x = i * BAY
        g = Grid.Create(doc, Line.CreateBound(XYZ(x * MM, -ext * MM, 0), XYZ(x * MM, (span + ext) * MM, 0)))
        g.Name = n
    for j, n in enumerate(GRID_Y):
        y = j * BAY
        g = Grid.Create(doc, Line.CreateBound(XYZ(-ext * MM, y * MM, 0), XYZ((span + ext) * MM, y * MM, 0)))
        g.Name = n


def build_v1(doc, col_sym, beam_sym, slab_ft):
    levels = build_levels(doc)
    build_grids(doc)
    pts = [(i * BAY, j * BAY) for i in range(len(GRID_X)) for j in range(len(GRID_Y))]
    cols, beams, slabs = [], [], []
    for k in range(len(levels) - 1):
        base, top = levels[k], levels[k + 1]
        for x, y in pts:
            c = doc.Create.NewFamilyInstance(XYZ(x * MM, y * MM, base.Elevation), col_sym,
                                             base, StructuralType.Column)
            c.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_PARAM).Set(top.Id)
            c.get_Parameter(BuiltInParameter.FAMILY_BASE_LEVEL_OFFSET_PARAM).Set(0.0)
            c.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_OFFSET_PARAM).Set(0.0)
            cols.append(c)
    span = BAY * (len(GRID_X) - 1)
    for lv in levels[1:]:
        z = lv.Elevation
        segs = []
        for i in range(len(GRID_X)):          # beams along y on grid A..D
            for j in range(len(GRID_Y) - 1):
                segs.append(((i * BAY, j * BAY), (i * BAY, (j + 1) * BAY)))
        for j in range(len(GRID_Y)):          # beams along x on grid 1..4
            for i in range(len(GRID_X) - 1):
                segs.append(((i * BAY, j * BAY), ((i + 1) * BAY, j * BAY)))
        for (x0, y0), (x1, y1) in segs:
            ln = Line.CreateBound(XYZ(x0 * MM, y0 * MM, z), XYZ(x1 * MM, y1 * MM, z))
            beams.append(doc.Create.NewFamilyInstance(ln, beam_sym, lv, StructuralType.Beam))
        loop = CurveLoop()
        corners = [(0, 0), (span, 0), (span, span), (0, span)]
        for a in range(4):
            p0, p1 = corners[a], corners[(a + 1) % 4]
            loop.Append(Line.CreateBound(XYZ(p0[0] * MM, p0[1] * MM, z), XYZ(p1[0] * MM, p1[1] * MM, z)))
        slabs.append(Floor.Create(doc, List[CurveLoop]([loop]), slab_ft.Id, lv.Id, True, None, 0.0))
    return cols, beams, slabs


# ---------------------------------------------------------------- export
def ifc_version(name):
    for cand in name:
        if hasattr(IFCVersion, cand):
            return getattr(IFCVersion, cand), cand
    raise Exception("IFCVersion not found: %s" % (name,))


def export_ifc(doc, folder, stem):
    for suffix, cands in (("IFC4", ["IFC4", "IFC4RV"]), ("IFC2X3", ["IFC2x3CV2", "IFC2x3"])):
        ver, vname = ifc_version(cands)
        opt = IFCExportOptions()
        opt.FileVersion = ver
        opt.ExportBaseQuantities = True
        opt.WallAndColumnSplitting = False
        opt.AddOption("ExportBaseQuantities", "true")
        opt.AddOption("ExportInternalRevitPropertySets", "false")
        opt.AddOption("ExportIFCCommonPropertySets", "true")
        opt.AddOption("ExportSchedulesAsPsets", "false")
        opt.AddOption("SitePlacement", "0")
        fname = "%s_%s.ifc" % (stem, suffix)
        t = Transaction(doc, "IFC export %s" % fname)
        t.Start()  # Revit's IFC exporter needs an open transaction it rolls back
        ok = doc.Export(folder, fname, opt)
        t.RollBack()
        log("  export %s (%s) -> %s" % (fname, vname, ok))
        if not ok:
            raise Exception("IFC export failed: " + fname)


# ---------------------------------------------------------------- main
def run():
    doc = DocumentManager.Instance.CurrentDBDocument
    TransactionManager.Instance.ForceCloseTransaction()
    log("start, document: %s" % doc.Title)

    col_fam = find_family_symbol(doc, BuiltInCategory.OST_StructuralColumns, ["concrete", "rectang"])
    beam_fam = find_family_symbol(doc, BuiltInCategory.OST_StructuralFraming, ["concrete", "rectang"])
    log("families: %s / %s" % (col_fam.FamilyName, beam_fam.FamilyName))

    t = Transaction(doc, "PMI types")
    t.Start()
    mat = concrete_material(doc)
    types = {
        "col": {d: framing_type(doc, col_fam, "PMI %d x %d mm" % d, d[0], d[1], mat)
                for d in [(400, 400), (500, 500)]},
        "beam": {d: framing_type(doc, beam_fam, "PMI %d x %d mm" % d, d[0], d[1], mat)
                 for d in [(300, 600), (300, 700)]},
        "slab": {th: slab_type(doc, th, mat) for th in [200, 250]},
    }
    for s in list(types["col"].values()) + list(types["beam"].values()):
        if not s.IsActive:
            s.Activate()
    t.Commit()
    log("material: %s" % ename(doc.GetElement(mat)))

    t = Transaction(doc, "PMI_Frame_V1 build")
    t.Start()
    cols, beams, slabs = build_v1(doc, types["col"][BASE["col"]],
                                  types["beam"][BASE["beam"]], types["slab"][BASE["slab"]])
    t.Commit()
    log("built: %d columns, %d beams, %d slabs" % (len(cols), len(beams), len(slabs)))

    for ver, folder, stem, change in VERSIONS:
        spec = dict(BASE)
        spec.update(change)
        t = Transaction(doc, "PMI %s types" % ver)
        t.Start()
        for c in cols:
            c.ChangeTypeId(types["col"][spec["col"]].Id)
        for b in beams:
            b.ChangeTypeId(types["beam"][spec["beam"]].Id)
        for s in slabs:
            s.ChangeTypeId(types["slab"][spec["slab"]].Id)
        t.Commit()
        if not os.path.isdir(folder):
            os.makedirs(folder)
        path = os.path.join(folder, stem + ".rvt")
        so = SaveAsOptions()
        so.OverwriteExistingFile = True
        doc.SaveAs(path, so)
        log("%s: saved %s (col %s, beam %s, slab %s)" % (ver, path, spec["col"], spec["beam"], spec["slab"]))
        export_ifc(doc, folder, stem)
    log("done")


try:
    run()
except Exception:
    log("ERROR\n" + traceback.format_exc())
OUT = "\n".join(_log)
