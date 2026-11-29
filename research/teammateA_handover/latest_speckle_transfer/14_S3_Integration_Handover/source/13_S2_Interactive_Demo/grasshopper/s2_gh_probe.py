#! python 3
"""S2 Task 3 step 1 - enumerate the installed Speckle Grasshopper components (read-only).

Run in a separate, headless Rhino 8:  Rhino.exe /nosplash /runscript="_-RunPythonScript <this file> _-Exit _No"
Writes grasshopper/gh_speckle_components.json (names, GUIDs, categories, input/output parameters).
"""
import json
import os
from pathlib import Path

import Rhino

OUT = Path(os.environ.get("PMI_S2_GH_OUT", r"C:\Users\ahmed\OneDrive\Desktop\researchstudio\PMI_Architectural_Validation\13_S2_Interactive_Demo\grasshopper"))
log = {"rhino": str(Rhino.RhinoApp.Version), "steps": []}
try:
    gh_iface = Rhino.RhinoApp.GetPlugInObject("Grasshopper")
    gh_iface.LoadEditor()            # loads Grasshopper without showing the canvas
    log["steps"].append("Grasshopper loaded via GetPlugInObject('Grasshopper').LoadEditor()")
    import Grasshopper as gh
    comps = []
    for proxy in gh.Instances.ComponentServer.ObjectProxies:
        d = proxy.Desc
        loc = str(proxy.Location or "")
        if "speckle" not in (str(d.Category) + loc).lower():
            continue
        entry = {"name": d.Name, "nickname": d.NickName, "category": d.Category, "subcategory": d.SubCategory,
                 "guid": str(proxy.Guid), "kind": str(proxy.Kind), "obsolete": bool(proxy.Obsolete),
                 "description": d.Description, "assembly": os.path.basename(loc)}
        try:
            inst = proxy.CreateInstance()
            if hasattr(inst, "Params"):
                entry["inputs"] = [{"name": p.Name, "nick": p.NickName, "type": p.TypeName, "access": str(p.Access),
                                    "optional": bool(p.Optional)} for p in inst.Params.Input]
                entry["outputs"] = [{"name": p.Name, "nick": p.NickName, "type": p.TypeName} for p in inst.Params.Output]
            entry["class"] = inst.GetType().FullName
        except Exception as e:  # noqa: BLE001
            entry["instance_error"] = f"{type(e).__name__}: {e}"
        comps.append(entry)
    log["components"] = sorted(comps, key=lambda c: (c["subcategory"], c["name"]))
    log["count"] = len(comps)
except Exception as e:  # noqa: BLE001
    import traceback
    log["error"] = traceback.format_exc()
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "gh_speckle_components.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
Rhino.RhinoApp.WriteLine(f"S2 GH probe: {log.get('count')} Speckle components")
