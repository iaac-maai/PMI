// PmiBuild: Revit 2027 external command that builds PMI_Frame V1 and the
// revisions V2_Columns, V3_Slab, V4_Beams in the active project, saves each
// version as .rvt and exports it to IFC4 and IFC2X3 with base quantities.
//
// Same model as scripts/revit_build_all.py (Dynamo version). Compiled by
// scripts/revit_addin/build_addin.ps1; appears under Add-Ins > External Tools.
// Log: scripts/logs/revit_build_all.log
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Structure;
using Autodesk.Revit.UI;

namespace PmiBuild
{
    class Spec
    {
        public string Ver, Folder, Stem;
        public int[] Col, Beam;
        public int Slab;
    }

    class SwallowWarnings : IFailuresPreprocessor
    {
        public FailureProcessingResult PreprocessFailures(FailuresAccessor fa)
        {
            foreach (var f in fa.GetFailureMessages())
                if (f.GetSeverity() == FailureSeverity.Warning) fa.DeleteWarning(f);
            return FailureProcessingResult.Continue;
        }
    }

    [Transaction(TransactionMode.Manual)]
    public class BuildAll : IExternalCommand
    {
        const string ROOT = @"C:\Users\ahmed\OneDrive\Desktop\researchstudio\PMI_Architectural_Validation";
        static readonly string LOG = Path.Combine(ROOT, "scripts", "logs", "revit_build_all.log");
        const double MM = 1.0 / 304.8;
        const double BAY = 6000.0;
        static readonly string[] GX = { "A", "B", "C", "D" };
        static readonly string[] GY = { "1", "2", "3", "4" };
        static readonly (string, double)[] LEVELS = {
            ("Level 00", 0.0), ("Level 01", 3500.0), ("Level 02", 7000.0), ("Level 03", 10500.0) };

        static void Log(string m)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(LOG));
            File.AppendAllText(LOG, DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + " " + m + Environment.NewLine);
        }

        static Transaction Start(Document doc, string name)
        {
            var t = new Transaction(doc, name);
            var o = t.GetFailureHandlingOptions();
            o.SetFailuresPreprocessor(new SwallowWarnings());
            t.SetFailureHandlingOptions(o);
            t.Start();
            return t;
        }

        static List<Spec> Versions()
        {
            int[] c0 = { 400, 400 }, b0 = { 300, 600 };
            return new List<Spec> {
                new Spec { Ver = "V1", Folder = Path.Combine(ROOT, "01_Baseline_V1"), Stem = "PMI_Frame_V1", Col = c0, Beam = b0, Slab = 200 },
                new Spec { Ver = "V2_Columns", Folder = Path.Combine(ROOT, "02_Revisions", "V2_Columns"), Stem = "PMI_Frame_V2_Columns", Col = new[] { 500, 500 }, Beam = b0, Slab = 200 },
                new Spec { Ver = "V3_Slab", Folder = Path.Combine(ROOT, "02_Revisions", "V3_Slab"), Stem = "PMI_Frame_V3_Slab", Col = c0, Beam = b0, Slab = 250 },
                new Spec { Ver = "V4_Beams", Folder = Path.Combine(ROOT, "02_Revisions", "V4_Beams"), Stem = "PMI_Frame_V4_Beams", Col = c0, Beam = new[] { 300, 700 }, Slab = 200 },
            };
        }

        // ------------------------------------------------------------ types
        const string MAT_NAME = "Concrete, Cast-in-Place - C30/37";

        // C30/37 concrete: reuse it if present, otherwise duplicate the template's
        // cast-in-place concrete (keeps its appearance) and give it a 30 MPa
        // structural asset.
        static ElementId ConcreteMaterial(Document doc)
        {
            var mats = new FilteredElementCollector(doc).OfClass(typeof(Material)).Cast<Material>().ToList();
            var m = mats.FirstOrDefault(x => x.Name == MAT_NAME || x.Name.Contains("C30/37"));
            if (m != null) return m.Id;
            var src = mats.FirstOrDefault(x => x.Name.ToLower().Contains("concrete") && x.Name.ToLower().Contains("cast"))
                   ?? mats.FirstOrDefault(x => x.Name.ToLower().Contains("concrete"));
            m = src != null ? src.Duplicate(MAT_NAME) : (Material)doc.GetElement(Material.Create(doc, MAT_NAME));
            try
            {
                var srcAsset = src != null ? doc.GetElement(src.StructuralAssetId) as PropertySetElement : null;
                StructuralAsset sa = srcAsset != null ? srcAsset.GetStructuralAsset().Copy()
                    : new StructuralAsset(MAT_NAME, StructuralAssetClass.Concrete);
                sa.Name = MAT_NAME;
                sa.ConcreteCompression = UnitUtils.ConvertToInternalUnits(30.0, UnitTypeId.Megapascals);
                var ps = PropertySetElement.Create(doc, sa);
                m.SetMaterialAspectByPropertySet(MaterialAspect.Structural, ps.Id);
                Log("material asset: fck = 30 MPa");
            }
            catch (Exception ex) { Log("material asset not updated: " + ex.Message); }
            return m.Id;
        }

        static FamilySymbol FindFamily(Document doc, BuiltInCategory cat)
        {
            var syms = new FilteredElementCollector(doc).OfClass(typeof(FamilySymbol)).OfCategory(cat)
                .Cast<FamilySymbol>().ToList();
            var s = syms.FirstOrDefault(x => x.FamilyName.ToLower().Contains("concrete") && x.FamilyName.ToLower().Contains("rectang"))
                 ?? syms.FirstOrDefault(x => x.FamilyName.ToLower().Contains("concrete"));
            if (s == null)
                throw new Exception("No concrete family in " + cat + ". Loaded: " +
                    string.Join(", ", syms.Select(x => x.FamilyName).Distinct()));
            return s;
        }

        static void SetDim(Element e, string[] names, double mm)
        {
            foreach (var n in names)
            {
                var p = e.LookupParameter(n);
                if (p != null && !p.IsReadOnly && p.StorageType == StorageType.Double) { p.Set(mm * MM); return; }
            }
            throw new Exception("No writable parameter " + string.Join("/", names) + " on " + e.Name);
        }

        static FamilySymbol SizedType(Document doc, FamilySymbol baseSym, int[] d, ElementId mat)
        {
            string name = "PMI " + d[0] + " x " + d[1] + " mm";
            var existing = new FilteredElementCollector(doc).OfClass(typeof(FamilySymbol))
                .Cast<FamilySymbol>().FirstOrDefault(x => x.FamilyName == baseSym.FamilyName && x.Name == name);
            var s = existing ?? (FamilySymbol)baseSym.Duplicate(name);
            if (existing == null)
            {
                SetDim(s, new[] { "b", "Width", "w" }, d[0]);
                SetDim(s, new[] { "h", "Depth", "d" }, d[1]);
            }
            var pm = s.get_Parameter(BuiltInParameter.STRUCTURAL_MATERIAL_PARAM);
            if (pm != null && !pm.IsReadOnly) pm.Set(mat);
            if (!s.IsActive) s.Activate();
            return s;
        }

        static FloorType SlabType(Document doc, int th, ElementId mat)
        {
            string name = "PMI Slab " + th + " mm";
            var fts = new FilteredElementCollector(doc).OfClass(typeof(FloorType)).Cast<FloorType>().ToList();
            var ex = fts.FirstOrDefault(x => x.Name == name);
            if (ex != null)
            {
                var ecs = ex.GetCompoundStructure();
                ecs.SetMaterialId(0, mat);
                ex.SetCompoundStructure(ecs);
                return ex;
            }
            var b = fts.First(x => !x.IsFoundationSlab && x.GetCompoundStructure() != null);
            var ft = (FloorType)b.Duplicate(name);
            var layer = new CompoundStructureLayer(th * MM, MaterialFunctionAssignment.Structure, mat);
            var cs = ft.GetCompoundStructure();  // keep the floor's own end-cap settings
            cs.SetLayers(new List<CompoundStructureLayer> { layer });
            cs.SetNumberOfShellLayers(ShellLayerType.Exterior, 0);
            cs.SetNumberOfShellLayers(ShellLayerType.Interior, 0);
            ft.SetCompoundStructure(cs);
            return ft;
        }

        // ------------------------------------------------------------ geometry
        static List<Level> BuildLevels(Document doc)
        {
            var lv = new FilteredElementCollector(doc).OfClass(typeof(Level)).Cast<Level>()
                .OrderBy(l => l.Elevation).ToList();
            for (int i = 0; i < lv.Count; i++) lv[i].Name = "tmp_level_" + i;
            var outp = new List<Level>();
            for (int i = 0; i < LEVELS.Length; i++)
            {
                Level l;
                if (i < lv.Count) { l = lv[i]; l.Elevation = LEVELS[i].Item2 * MM; }
                else l = Level.Create(doc, LEVELS[i].Item2 * MM);
                l.Name = LEVELS[i].Item1;
                outp.Add(l);
            }
            for (int i = LEVELS.Length; i < lv.Count; i++) doc.Delete(lv[i].Id);
            return outp;
        }

        static XYZ P(double xmm, double ymm, double zft) { return new XYZ(xmm * MM, ymm * MM, zft); }

        static void BuildGrids(Document doc)
        {
            double ext = 2000, span = BAY * (GX.Length - 1);
            for (int i = 0; i < GX.Length; i++)
                Grid.Create(doc, Line.CreateBound(P(i * BAY, -ext, 0), P(i * BAY, span + ext, 0))).Name = GX[i];
            for (int j = 0; j < GY.Length; j++)
                Grid.Create(doc, Line.CreateBound(P(-ext, j * BAY, 0), P(span + ext, j * BAY, 0))).Name = GY[j];
        }

        public Result Execute(ExternalCommandData data, ref string message, ElementSet elements)
        {
            var doc = data.Application.ActiveUIDocument.Document;
            try
            {
                Log("start (add-in), document: " + doc.Title);
                // Update mode: the frame already exists (a saved PMI_Frame model is open),
                // so only types/materials are refreshed and all versions re-saved.
                bool update = new FilteredElementCollector(doc).OfClass(typeof(Grid)).Any(g => g.Name == "A");
                if (update) Log("update mode: frame already present, reusing its elements");

                var colFam = FindFamily(doc, BuiltInCategory.OST_StructuralColumns);
                var beamFam = FindFamily(doc, BuiltInCategory.OST_StructuralFraming);
                Log("families: " + colFam.FamilyName + " / " + beamFam.FamilyName);

                var colT = new Dictionary<int, FamilySymbol>();
                var beamT = new Dictionary<int, FamilySymbol>();
                var slabT = new Dictionary<int, FloorType>();
                ElementId mat;
                using (var t = Start(doc, "PMI types"))
                {
                    mat = ConcreteMaterial(doc);
                    foreach (var d in new[] { new[] { 400, 400 }, new[] { 500, 500 } }) colT[d[0]] = SizedType(doc, colFam, d, mat);
                    foreach (var d in new[] { new[] { 300, 600 }, new[] { 300, 700 } }) beamT[d[1]] = SizedType(doc, beamFam, d, mat);
                    foreach (var th in new[] { 200, 250 }) slabT[th] = SlabType(doc, th, mat);
                    t.Commit();
                }
                Log("material: " + doc.GetElement(mat).Name);

                var cols = new List<FamilyInstance>();
                var beams = new List<FamilyInstance>();
                var slabs = new List<Floor>();
                if (update)
                {
                    cols = new FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_StructuralColumns)
                        .OfClass(typeof(FamilyInstance)).Cast<FamilyInstance>().ToList();
                    beams = new FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_StructuralFraming)
                        .OfClass(typeof(FamilyInstance)).Cast<FamilyInstance>().ToList();
                    slabs = new FilteredElementCollector(doc).OfClass(typeof(Floor)).Cast<Floor>().ToList();
                }
                else
                using (var t = Start(doc, "PMI_Frame_V1 build"))
                {
                    var levels = BuildLevels(doc);
                    BuildGrids(doc);
                    double span = BAY * (GX.Length - 1);
                    for (int k = 0; k < levels.Count - 1; k++)
                        for (int i = 0; i < GX.Length; i++)
                            for (int j = 0; j < GY.Length; j++)
                            {
                                var c = doc.Create.NewFamilyInstance(P(i * BAY, j * BAY, levels[k].Elevation),
                                    colT[400], levels[k], StructuralType.Column);
                                c.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_PARAM).Set(levels[k + 1].Id);
                                c.get_Parameter(BuiltInParameter.FAMILY_BASE_LEVEL_OFFSET_PARAM).Set(0.0);
                                c.get_Parameter(BuiltInParameter.FAMILY_TOP_LEVEL_OFFSET_PARAM).Set(0.0);
                                cols.Add(c);
                            }
                    foreach (var lv in levels.Skip(1))
                    {
                        double z = lv.Elevation;
                        var segs = new List<double[]>();
                        for (int i = 0; i < GX.Length; i++)
                            for (int j = 0; j < GY.Length - 1; j++)
                                segs.Add(new[] { i * BAY, j * BAY, i * BAY, (j + 1) * BAY });
                        for (int j = 0; j < GY.Length; j++)
                            for (int i = 0; i < GX.Length - 1; i++)
                                segs.Add(new[] { i * BAY, j * BAY, (i + 1) * BAY, j * BAY });
                        foreach (var s in segs)
                            beams.Add(doc.Create.NewFamilyInstance(Line.CreateBound(P(s[0], s[1], z), P(s[2], s[3], z)),
                                beamT[600], lv, StructuralType.Beam));
                        var loop = new CurveLoop();
                        double[][] cr = { new[] { 0.0, 0.0 }, new[] { span, 0.0 }, new[] { span, span }, new[] { 0.0, span } };
                        for (int a = 0; a < 4; a++)
                            loop.Append(Line.CreateBound(P(cr[a][0], cr[a][1], z), P(cr[(a + 1) % 4][0], cr[(a + 1) % 4][1], z)));
                        slabs.Add(Floor.Create(doc, new List<CurveLoop> { loop }, slabT[200].Id, lv.Id, true, null, 0.0));
                    }
                    t.Commit();
                }
                Log(string.Format("built: {0} columns, {1} beams, {2} slabs", cols.Count, beams.Count, slabs.Count));

                foreach (var v in Versions())
                {
                    using (var t = Start(doc, "PMI " + v.Ver + " types"))
                    {
                        foreach (var c in cols) c.ChangeTypeId(colT[v.Col[0]].Id);
                        foreach (var b in beams) b.ChangeTypeId(beamT[v.Beam[1]].Id);
                        foreach (var s in slabs) s.ChangeTypeId(slabT[v.Slab].Id);
                        // Structural Material is an instance parameter in some families.
                        foreach (var fi in cols.Concat(beams))
                        {
                            var pm = fi.get_Parameter(BuiltInParameter.STRUCTURAL_MATERIAL_PARAM);
                            if (pm != null && !pm.IsReadOnly) pm.Set(mat);
                        }
                        t.Commit();
                    }
                    Directory.CreateDirectory(v.Folder);
                    string path = Path.Combine(v.Folder, v.Stem + ".rvt");
                    doc.SaveAs(path, new SaveAsOptions { OverwriteExistingFile = true });
                    Log(string.Format("{0}: saved {1} (col {2}x{3}, beam {4}x{5}, slab {6})", v.Ver, path,
                        v.Col[0], v.Col[1], v.Beam[0], v.Beam[1], v.Slab));
                    ExportIfc(doc, v.Folder, v.Stem);
                }
                Log("done");
                TaskDialog.Show("PMI Build", "Done. See scripts/logs/revit_build_all.log");
                return Result.Succeeded;
            }
            catch (Exception ex)
            {
                Log("ERROR " + ex);
                message = ex.Message;
                TaskDialog.Show("PMI Build - error", ex.ToString());
                return Result.Failed;
            }
        }

        static void ExportIfc(Document doc, string folder, string stem)
        {
            var jobs = new[] {
                ("IFC4", new[] { "IFC4", "IFC4RV", "IFC4DTV" }),
                ("IFC2X3", new[] { "IFC2x3CV2", "IFC2x3" }) };
            foreach (var (suffix, cands) in jobs)
            {
                string fname = stem + "_" + suffix + ".ifc";
                Exception last = null;
                bool ok = false;
                foreach (var cand in cands)
                {
                    IFCVersion ver;
                    if (!Enum.TryParse(cand, out ver)) continue;
                    try
                    {
                        var opt = new IFCExportOptions();
                        opt.FileVersion = ver;
                        opt.ExportBaseQuantities = true;
                        opt.WallAndColumnSplitting = false;
                        opt.AddOption("ExportBaseQuantities", "true");
                        opt.AddOption("ExportIFCCommonPropertySets", "true");
                        opt.AddOption("ExportInternalRevitPropertySets", "false");
                        using (var t = new Transaction(doc, "IFC export " + fname))
                        {
                            t.Start();
                            ok = doc.Export(folder, fname, opt);
                            t.RollBack();
                        }
                        Log(string.Format("  export {0} ({1}) -> {2}", fname, cand, ok));
                        if (ok) break;
                    }
                    catch (Exception ex) { last = ex; Log("  export " + fname + " (" + cand + ") failed: " + ex.Message); }
                }
                if (!ok) throw new Exception("IFC export failed: " + fname, last);
            }
        }
    }
}
