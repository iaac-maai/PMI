"""Build an offline HTML and reproducible evidence snapshot from read-only PMI copies."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import statistics

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("research", type=Path, help="Local researchstudio directory")
parser.add_argument("bim", type=Path, help="PMI_Multistorey directory")
parser.add_argument("plotly", type=Path, help="Local Plotly.js distribution")
args = parser.parse_args()
roots = {"researchstudio": args.research, "PMI_Multistorey": args.bim}
hashes = {}

def read(root, rel):
    data = (roots[root] / rel).read_bytes()
    hashes[f"{root}/{rel}"] = hashlib.sha256(data).hexdigest()
    return data

def rows(root, rel):
    return list(csv.DictReader(read(root, rel).decode("utf-8-sig").splitlines()))

def load(root, rel):
    return json.loads(read(root, rel))

R, B = roots
AI = "PMI ai/"
P = AI + "data/processed/"
base = AI + "models/duration_v1/"
raw = AI + "data/raw/Data set_MENDLEY.csv"
meta = load(R, base + "metrics.json")
experiment = meta["experiment"]
quality = load(R, P + "mendeley_quality_report.json")
assert len(rows(R, raw)) == 50 and hashes[f"{R}/{raw}"] == quality["source_sha256"]
for field in ("train", "test"):
    rel = P + f"mendeley_{field}.csv"
    assert len(rows(R, rel)) == quality["rows_" + field]
    assert hashes[f"{R}/{rel}"] in experiment["input_sha256"].values()
assert len(rows(R, P + "mendeley_clean.csv")) == quality["rows_clean"]
for name in ("model.pt", "preprocessing.joblib", "baselines.joblib"):
    read(R, base + name)

def history(path):
    return [[int(r["epoch"]), float(r["train_mse_scaled"]), float(r["validation_mse_scaled"])]
            for r in rows(R, path + "loss_history.csv")]

def predictions(path):
    return [[int(r["Sl.no"]), float(r["ProjDura"]), *(float(r["predicted_" + model])
            for model in ("mlp", "ridge", "mean")), int(r.get("repeat", 0)), int(r.get("fold", 0))]
            for r in rows(R, path)]

def scores(data, col):
    mean = statistics.mean(row[1] for row in data)
    errs = [row[col] - row[1] for row in data]
    sse = sum(v*v for v in errs)
    return (statistics.mean(map(abs, errs)), (sse / len(errs))**.5,
            1 - sse / sum((r[1] - mean)**2 for r in data))

histories = {"Held-out experiment": history(base)}
pred = predictions(base + "test_predictions.csv")
assert len(pred) == 10 and {r[0] for r in pred} == set(experiment["test_row_ids"])
assert len(histories["Held-out experiment"]) == experiment["epochs_run"]
assert min(histories["Held-out experiment"], key=lambda r: r[2])[0] == experiment["best_epoch"]
for col, model in enumerate(("mlp", "ridge", "mean"), 2):
    assert all(abs(v - meta["test_metrics"][model][key]) < 0.00001
               for key, v in zip(("MAE", "RMSE", "R2"), scores(pred, col)))

evaluations = {"Held-out experiment": pred}
fold_stats = {}
for path, label in (("duration_validation", "5-fold validation"),
                    ("duration_validation_repeated", "Repeated 3 × 5-fold validation")):
    folder = P + path + "/"
    manifest = load(R, folder + "fold_manifest.json")
    data = predictions(folder + "out_of_fold_predictions.csv")
    evaluations[label] = data
    report = read(R, folder + "summary.csv").decode("utf-8-sig").splitlines()[3:]
    fold_stats[label] = {parts[0]: [float(v) for v in parts[1:]]
                         for parts in csv.reader(report)}
    for run in manifest:
        repeat, fold = run["repeat"], run["fold"]
        rel = folder + f"repeat_{repeat}_fold_{fold}/"
        for name in ("model.pt", "baselines.joblib", "preprocessing.joblib", "metrics.json", "test_predictions.csv"):
            read(R, rel + name)
        histories[f"{label} · R{repeat} F{fold}"] = history(rel)
        group = [r for r in data if r[-2:] == [repeat, fold]]
        assert len(group) == run["rows_test"]
    for col, model in enumerate(("mlp", "ridge", "mean"), 2):
        metrics = [scores([r for r in data if r[-2:] == [run["repeat"], run["fold"]]], col) for run in manifest]
        assert all(abs(statistics.mean(v) - fold_stats[label][model][i*2]) < .00001
                   for i, v in enumerate(zip(*metrics)))

summary = load(B, "Validation_Summary.json")
bim = {}
for model in summary["models"]:
    ver = model["version"]
    prefix = f"PMI_Multistorey_{ver}"
    inv = rows(B, prefix + "_inventory.csv")
    contacts = rows(B, prefix + "_contacts.csv")
    nodes = []
    for r in inv:
        lo, hi = (json.loads(r[k].replace("(", "[").replace(")", "]"))
                  for k in ("net_min_xyz_m", "net_max_xyz_m"))
        nodes.append([r["element_key"], r["ifc_global_id"], r["ifc_class"], r["storey"],
                      r["material"], float(r["net_m3"]), *[(a+b)/2 for a,b in zip(lo,hi)]])
    lookup = {r[0]: r[1] for r in nodes}
    for r in contacts:
        assert lookup[r["element_a"]] == r["global_id_a"] and lookup[r["element_b"]] == r["global_id_b"]
    edges = [[r["element_a"], r["element_b"], float(r["contact_m2"]), r["normal_axis"]] for r in contacts]
    assert len(nodes) == len(lookup) == model["elements"] and len(edges) == model["positive_area_contacts"]
    assert abs(sum(n[5] for n in nodes) - model["represented_net_m3"]) < 1e-6
    assert abs(sum(e[2] for e in edges) - model["contact_area_m2"]) < 1e-6
    bim[ver] = {"nodes": nodes, "edges": edges, "summary": model}
assert len(set(n[1] for n in bim["V3"]["nodes"]) - set(n[1] for n in bim["V1"]["nodes"])) == 30
revisions = {"V2": {}, "V3": {}}
for row in rows(B, "Revision_Register.csv"):
    target = row["comparison"][-2:]
    if row["status"] != "Unchanged":
        revisions[target][row["element_key"]] = {
            "status": row["status"], "oldRole": row["old_role"], "newRole": row["new_role"]
        }
from collections import Counter
assert Counter(r["status"] for r in revisions["V2"].values()) == {
    "Dimension revised":3, "Interface geometry revised":27}
assert Counter(r["status"] for r in revisions["V3"].values()) == {"Added":30,"Slab role revised":1}
assert revisions["V3"]["L03-S"] == {"status":"Slab role revised","oldRole":"ROOF","newRole":"FLOOR"}

folder = "PMI_R0_Rehearsal_812ab88/research/implementation/stage5_4b_integration/"
schedules = {}
for name in ("r0_5", "r0_15"):
    s = load(R, folder + name + "_schedule.json")
    assert s["real_project_eligible"] is False
    ids = {x["activity_id"] for x in s["activities"]}
    assert all(d[k] in ids for d in s["dependencies"] for k in ("predecessor_id", "successor_id"))
    schedules[name] = {k:s[k] for k in ("activities", "dependencies", "cpm", "proof", "project_id", "source_ifc_sha256")}
for name in ("GH3.md", "GH4.md", "design_optimizer.py", "gh_design_optimizer.py", "test_design_optimizer.py"):
    read(R, "PMI_Grasshopper_Design_Intelligence/" + name)
for name in ("training/train_model.py", "training/validate_model.py",
             "data/processed/stage2/verification_summary.json",
             "grasshopper/pmi_geometry.json"):
    read(R, AI + name)

clean = {k: quality[k] for k in ("rows_clean", "rows_train", "rows_test", "exact_duplicates_removed")}
dataset = {"nodes":["Raw Mendeley", "Clean projects", "Development split", "Held-out test", "Fit", "Validation"],
           "links":[[0,1,clean["rows_clean"]],[1,2,clean["rows_train"]],[1,3,clean["rows_test"]],
                    [2,4,experiment["rows_fit"]],[2,5,experiment["rows_validation"]]]}
data = dict(bim=bim, histories=histories, evaluations=evaluations, foldStats=fold_stats, dataset=dataset,
            schedules=schedules, versions=summary["cross_version_identity_and_geometry"],
            revisions=revisions, heldOutMetrics=meta["test_metrics"], architecture=experiment["architecture"])
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
plotly = args.plotly.read_text(encoding="utf-8")
html = (HERE / "dashboard.template.html").read_text(encoding="utf-8")
app = (HERE / "dashboard.js").read_text(encoding="utf-8")
assets = {"PLOTLY": plotly, "DATA": payload, "APP": app + "\nmountObservatory(document, JSON.parse(document.getElementById('data').textContent), Plotly);"}
html = re.sub(r"<!--(PLOTLY|DATA|APP)-->", lambda m: re.sub(r"</script", r"<\\/script", assets[m[1]], flags=re.I), html)
(HERE / "index.html").write_text(html, encoding="utf-8")
(HERE / "evidence-sha256.json").write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n", encoding="utf-8")
modules = HERE / "modules"
modules.mkdir(exist_ok=True)
template = (HERE / "dashboard.template.html").read_text(encoding="utf-8")
blocks = {m.group(1): m.group(0) for m in re.finditer(r'<section id="([^"]+)".*?</section>', template, re.S)
          if m.group(1) not in {"pareto", "import"}}
styles = re.search(r"<style>(.*?)</style>", template, re.S).group(1)
(modules / "observatory.mjs").write_text(
    app + "\nconst sections = " + json.dumps(blocks, ensure_ascii=False) +
    ";\nconst styles = " + json.dumps(styles, ensure_ascii=False) + ";\n" +
    (HERE / "integration.js").read_text(encoding="utf-8"), encoding="utf-8")
module_data = {k:v for k,v in data.items() if k != "versions"}
(modules / "evidence.json").write_text(json.dumps(module_data, ensure_ascii=False, separators=(",",":")), encoding="utf-8")
(modules / "plotly.min.js").write_text(plotly, encoding="utf-8")
print(f"{len(hashes)} source files fingerprinted, {len(histories)} loss histories verified, {len(schedules)} schedule exports loaded.")
