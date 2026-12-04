# Operator guide

## Launch (PowerShell)

```powershell
cd C:\Users\Chloe\PMI\PMI\outputs\pmi_decision_intelligence_c01
$env:PMI_DI_MEMORY_DIR = "C:\Users\Chloe\PMI_review\di_c01_store"
..\..\.venv\Scripts\python.exe -B launch_impact.py --port 8850
```

URL: `http://127.0.0.1:8850/` (the launcher prints the port actually used; it tries the next one if 8850 is occupied). Press Enter on the landing page, then open **Decision Intelligence**.

## Storage

- **Project Memory:** `PMI_DI_MEMORY_DIR`, or `project_memory\` inside this folder when unset. `PMI_MEMORY_DIR` is deliberately ignored, so a C02 terminal cannot point this candidate at a C02 store.
- **Connector state:** `connector_state\` inside this folder.
- **To review with a copy of existing records:** copy the C02 store to a new folder first (`Copy-Item -Recurse <c02 store> C:\Users\Chloe\PMI_review\di_c01_copy`) and point `PMI_DI_MEMORY_DIR` at the copy. Never point it at the original. This candidate adds three tables to the database it opens.

## Set up a project (fresh store)

Project Memory → create a project → register `PMI_Multistorey_V1.ifc`, then `V2` (and `V3`) from `Desktop\PMI_Multistorey_Deliverables`.

## Walkthrough

**A. Real revisions (nothing can be calculated).** Demo role *Project manager* → Decision Intelligence → "This project's revisions". Pick the pair; both models load in 3D. Press **Compare these two revisions now** once for consequences, quantities, activities and RIBA stages. Alternatives show *Unavailable* with reason, required input, responsible person and qualification status. No chart, ranking or recommendation appears.

**B. Hypothetical demonstration.** Choose "Hypothetical demonstration". Try the five policies, move the sliders, lock "Construction method", set a completion date (no recommendation results). Press **Record this evaluation**, choose an alternative, give a reason, tick the acknowledgement, **Select as preferred proposal**, then assign verification.

**C. Loop.** *Professional*: open the demonstration, accept with a reason. *Project manager*: Submit to client. *Client*: Decision Intelligence → approve or request changes. Project Memory's activity list shows every step.

**D. Professional proposal.** *Professional*, real revisions, original REV-0001 and revised REV-0002 → "Register a professional proposal", optionally linking REV-0003 as its geometry.

## Tests

```powershell
..\..\.venv\Scripts\python.exe -B -m unittest discover -p "test_*.py"
cd decision_engine; ..\..\..\.venv\Scripts\python.exe -B -m unittest test_objectives test_calculations; cd ..
$env:PYTHONIOENCODING = "utf-8"
..\..\.venv\Scripts\python.exe -B dev_controls\di\browser_suite.py 8851
..\..\.venv\Scripts\python.exe -B dev_controls\regression\workflow_suite.py 8853
```

The browser suites use disposable stores, installed Edge, and Ahmed's IFC files from the Desktop folder. They overwrite their own screenshots and `results.json`.
