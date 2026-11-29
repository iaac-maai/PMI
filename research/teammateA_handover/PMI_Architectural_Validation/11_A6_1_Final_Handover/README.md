# PMI architectural workstream: final handover (Teammate A, A1–A6.1)

**Audience:** Chloe (scheduler owner), the scheduling agents, and Teammate B.
**Status:** the architectural handover is complete and reproducible. **Scheduling execution is NOT authorised.**
**Scheduler reference:** iaac-maai/PMI `d05e284b2bcdb61dd0dd455c0925d20fe1288504`, `PENDING_OWNER_CONFIRMATION`.

## Contents of this folder

| File | Purpose |
|---|---|
| `README.md` | This overview |
| `Architectural_Handover_Manifest.json` | All 125 A1–A6 files with SHA-256, a classification and whether each is in the transfer package |
| `Canonical_IFC_Input_Register.csv` | The four frozen IFC4 models: hashes, counts, volumes, revision summary |
| `Engineering_Requirements_Summary.csv` | The 2,253-row A6 template condensed to 20 engineering requirements |
| `Outstanding_Decisions_Register.csv` | 19 open decisions with owners |
| `Proposed_Repository_Integration.md` | Proposal only: where this work could live in iaac-maai/PMI, and the conflicts |
| `Reproduction_Instructions.md` | Exact commands |
| `Final_Architectural_Readiness_Report.md` | Decisions |
| `frozen_research_reference/` | Byte-exact original V4 RVT (read-only) |
| `transfer_package/` | Clean copy of the 97 files needed to use, verify and reproduce the work (50 MB) |
| `tools/` | `a61_build.py` (builds this folder), `verify_handover.py` (checks it) |

The original research tree (`01_`…`10_`) was neither modified nor deleted.

## 1. What Teammate A implemented

| Stage | Folder | Output | Kind of work |
|---|---|---|---|
| A1 | `01_Baseline_V1`, `02_Revisions`, `scripts/` | Concrete frame V1 (48 columns, 72 beams, 3 slabs, 4 storeys) and three revisions, built by a C# Revit add-in; IFC4 + IFC2X3 export; IFC validation | BIM authoring and processing |
| A2 | `06_A2_IFC_Revision_Audit` | GlobalId-based revision detection (direct vs indirect), quantity audit | Deterministic algorithm on BIM data |
| A3 | `07_A3_Work_Package_Mapping` | Nine proposed work packages (trade × storey × zone × class), membership fingerprints, spatial register, scheduling handover JSON | Deterministic rule-based grouping |
| A4 | `08_A4_Engineering_Handover` | Volume reconciliation; 11 engineering decisions requested (EA-01..05, TX-01..06), not approved; Teammate B quantity handover; integration gates | Documentation and reconciliation |
| A5 | `09_A5_Scheduler_Contract_Compatibility` | Field-by-field check against the Stage 5.4B scheduler contract; read-only probes | Contract verification |
| A6 | `10_A6_Integration_Adapter_Design` | Isolated adapter: crosswalk, cross-version identity register, candidate payload (not authorised), sidecar for unsupported fields, engineering input template; 32 tests | Deterministic data transformation |
| A6.1 | `11_A6_1_Final_Handover` | This handover | Packaging |

### Which techniques were used, and which were not

- **BIM processing:** Revit API (C# add-in) for authoring; IfcOpenShell 0.9.0.post1 for reading entities, relationships, `Qto_*BaseQuantities` and geometry.
- **Deterministic algorithms:**
  - GlobalId matching across versions;
  - SHA-256 hashing and membership fingerprints;
  - rule-based grouping into packages;
  - deterministic field transformations and joins.

  The same inputs always give the same outputs, and tests check this byte for byte.
- **Engineering calculations:** none were performed by Teammate A. IFC net volumes are reported and reconciled as IFC facts, not as engineering-accepted quantities. No durations, costs, rebar or formwork quantities were produced.
- **Constraint optimisation:** the scheduler's CP-SAT optimizer (OR-Tools) belongs to Chloe's Stage 5.4B. In A5, Teammate A ran only its existing test fixtures, in an isolated copy, to check the contract. The optimizer has **never** been run on the A3 models.
- **Machine learning:** **none** in A1–A6.1. No model was trained or used. (The shared repository has separate GNN/ML research that this workstream does not use.)

## 2. The A1–A6 pipeline

```
Revit add-in (A1) ─► V1..V4 .rvt ─► IFC4 export ─► validate_ifc (A1)
                                        │
                                        ▼
         A2 GlobalId revision audit (direct / indirect / unchanged, ΔV)
                                        │
                                        ▼
         A3 nine proposed work packages + fingerprints + handover JSON
                                        │
                                        ▼
         A4 reconciliation + engineering approval requests (not approved)
                                        │
                                        ▼
         A5 contract verification vs scheduler d05e284 (read-only)
                                        │
                                        ▼
         A6 isolated adapter ─► crosswalk · identity register · payload (NOT AUTHORISED)
                                 · sidecar · engineering input template
```

## 3. How to reproduce

See `Reproduction_Instructions.md`. In short:

```
cd 11_A6_1_Final_Handover
python -I -B tools/verify_handover.py
```

This verifies 97 file hashes, rebuilds the five A6 outputs byte for byte, confirms that the payload is refused for scheduling, and checks the four IFC hashes.

Full suites: A2 26, A3 23 and A4 15 tests (pytest), and A6 32 tests (unittest). All pass on the original tree.

## 4. What the adapter does and does not do

**It does:**
- read A3/A4/A5 outputs and the scheduler's Stage 5.2A construction outputs captured in A5;
- apply the 8 transformations A5 justified;
- copy the other 18 A3 fields, unchanged, into a sidecar;
- emit a crosswalk, an identity register, a template and a candidate payload marked `NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION`.

**It does not:**
- import or run the scheduler;
- set `scope: hypothetical_fixture_only` or fixture exceptions;
- create durations, costs, resources, calendars or dependencies;
- approve anything;
- produce an optimizer problem. `export_for_scheduler()` always raises.

## 5. How IFC revision tracking works

- **Identity:** the IFC GlobalId. The same 123 GlobalIds exist in V1–V4.
- **Change classification (A2):**
  - DIRECT: the element's own type changed;
  - INDIRECT: geometry changed only through joins with a changed neighbour;
  - UNCHANGED.
- **Package continuity (A3):** a package keeps its ID, and its fingerprint (`sha256(sorted GlobalIds)[:16]`) shows whether membership changed. Membership is identical in all versions.
- **Scheduler IDs:** these are version-specific. They are derived from the IFC checksum and the import `project_id`, so all 123 change in every revision. The identity register records them but never uses them as permanent identity.

| Version | Change | Direct | Indirect | Unchanged | Total m³ | Δ vs V1 |
|---|---|---:|---:|---:|---:|---:|
| V1 | baseline | – | – | 123 | 274.848 | 0 |
| V2_Columns | columns 400→500 | 48 | 72 | 3 | 288.510 | +13.662 |
| V3_Slab | slabs 200→250 mm | 3 | 120 | 0 | 318.696 | +43.848 |
| V4_Beams | beams 600→700 deep | 72 | 0 | 51 | 286.944 | +12.096 |

## 6. Nine architectural packages vs 123 scheduler packages

- **Architectural (A3, proposed):** many-to-one. 123 elements form 9 packages: COL S00–S02, BEAM S01–S03, SLAB S01–S03, one zone per storey.
- **Scheduler (Stage 5.2A):** one-to-one. Each element is its own package with 5 candidate activities (rebar, form, place, cure, strip). That gives 123 packages and 615 activities per version, none of them schedulable.
- **Link:** the crosswalk keys on the GlobalId. A3 membership is attached to the scheduler's activities as `evidence_ref = "A3:<package>@<fingerprint>"` plus `activity_metadata.package_id`. Nothing assumes the scheduler can group elements. Whether activities should be per element or per package is decision OD-C04.

## 7. Why the current scheduler cannot execute these models

1. The optimizer accepts only `scope == "hypothetical_fixture_only"` (`pmi_core/optimization/engine.py:28`).
2. Estimation and CPM run only on the controlled fixture IFC (`pmi_core/estimation/engine.py:190-194`, `pmi_core/scheduling/fixture.py:74`).
3. There is no route for approved engineering inputs: `engineer_approved` is rejected, and the registry must hold exactly 88 PENDING approvals.
4. No durations, resources, calendars, crew modes or inter-package dependencies exist, and the scheduler accepts IFC concrete volume for only 1 of 123 elements.

Items 1–3 are deliberate controls that only the scheduler owner can change. Item 4 needs engineering input.

## 8. Outstanding engineering inputs and approvals

`Engineering_Requirements_Summary.csv` condenses the template into 20 requirements. Teammate B does **not** need to fill 2,253 rows one by one. If engineering approves reuse, most rows collapse into project or family rules:

- **Concrete volume (488 rows):** one acceptance rule for IFC NetVolume (ER-13).
- **Rebar mass (492 rows):** at most 19 element signatures (ER-14).
- **Sequence choice (192 rows):** one policy (ER-12).
- **Productivity (216 rows):** at most 11 work-item rates (ER-15).
- **Design decisions (276 rows):** roughly 12–23 family- or project-level choices (ER-04..ER-11).
- **Formwork area (492 rows):** the one item that is genuinely per element, unless a geometric derivation rule is approved (ER-16).

Approvals outstanding: EA-01..05 and TX-01..06 (A4), plus 28 scheduler-register approvals on the candidate activities.

## 9. Decisions Chloe must make before A7

From `Outstanding_Decisions_Register.csv`:

- **OD-C01:** confirm or replace commit `d05e284`.
- **OD-C02:** real-project scope policy.
- **OD-C03:** route for approved inputs and EA/TX IDs.
- **OD-C04:** activity granularity.
- **OD-C05:** identity carrier (string fields vs first-class fields).
- **OD-C06/C07:** repository placement and the line-ending manifest fix.
- **OD-C08:** project_id for running the construction stage on the A3 IFCs.
- **OD-C09:** A7 scope.
