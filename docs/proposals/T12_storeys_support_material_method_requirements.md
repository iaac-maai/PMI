# T12: multi-storey, support-relationship, construction-method and C30/37 specification requirements

**Task:** T12 (priority 2), `docs/task_queue.md`. **Decisions applied:** D2, D3, D4, D13 (`docs/development_handover.md`, 2026-11-29 rows).
**Author:** PMI construction-planning specialist, delegated by the lead developer. **Date:** 2026-11-29.
**Status:** requirements and design proposal only. Nothing has been implemented. Nothing here approves anything:
- all 88 engineering approvals stay PENDING (75 register rows plus 13 AP-X);
- AP-TOL is unset;
- outputs keep `scope: hypothetical_fixture_only` and `real_project_eligible: false`;
- nine-element scheduling execution is **not authorized** (D13), and no schedule was run for this document.

**Evidence labels:**
- **[V] VERIFIED:** read in the cited file or produced by a read-only probe run for this document.
- **[C] CLAIMED:** stated in a teammate document and not reproduced here.
- **[I] INFERRED:** design reasoning or domain knowledge. It needs review.

**Paths:**
- `S3/` = `research/teammateA_handover/latest_speckle_transfer/14_S3_Integration_Handover/`
- `S4/` = `research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC/`
- `KB/` = `research/construction_knowledge/stage5_2_preparation/`
- `MS/` = `research/implementation/speckle_milestone/`

**Read-only probes run for this document.** The scripts are in the session scratchpad, outside the repository. No repository file other than this document was created or changed.
1. An IfcOpenShell inspection of the storeys, containment, materials and property sets of `S4/ifc/S4_V1_computational_IFC4.ifc`, `S4/ifc/S4_V2_…`, and the S1 V1 and V2 prototypes in `S3/source/12_S1_…/ifc_prototype/`.
2. A call to the unmodified `pmi_core.construction.classification.classify` on synthetic material names.
3. A read-only `openpyxl` read of Nandini's workbook `research/teammateB_handover/speckle_structural_test_01/workbooks/PMI_Speckle_Structural_Test_01_comparison_v1.xlsx`. The integration assessment §0 says this workbook "could not be read". It can be read with `.venv` openpyxl. It contains no engineering values, and its `Open_items` sheet lists the engineering configuration as MISSING [V].

---

## 1. Code map: where the current assumptions live

### 1.1 Single storey and containment (milestone entry point, Agent 1's file, never edited)

| Location | Assumption | Label |
|---|---|---|
| `MS/engineering.py:61-62` | Only the registered hypothetical source (`input_state`, `source_sha256`) is accepted | V |
| `MS/engineering.py:64-65` | `len(model.by_type("IfcBuildingStorey")) != 1` raises "Expected one IFC4 storey." This is a model-wide count, not a per-element check | V |
| `MS/engineering.py:68-70` | Element scope is limited to IfcColumn, IfcBeam and IfcSlab, and the GlobalId set must equal `config["elements"]` | V |
| `MS/engineering.py:71-74` | Every element has exactly one `ContainedInStructure`, and it is an `IfcBuildingStorey` | V |
| `MS/engineering.py:103` | `element_id, = package["element_ids"]`: one element per package (S3 GAP-15) | V |
| `MS/engineering.py:189` | Packages carry `global_ids` but no storey GlobalId. `storey_id` is passed through from Stage 5.2 | V |
| `pmi_core/construction/classification.py:22-32` | Walks the containers up to the **first** `IfcBuildingStorey`. This already works for any number of storeys | V |
| `classification.py:69` | `storey_id` = PMI spatial-element ID, `storey` = name | V |
| `pmi_core/bim/elements.py:46-50` | The PMI element ID (and so the storey ID) is `stable_id(version_id, "element", GlobalId)`. It is **version-scoped**: V1 and V2 storey IDs always differ, even for equal GlobalIds | V |
| `pmi_core/construction/engine.py:150-154` | A package record has `storey_id` (version-scoped PMI ID) and no storey GlobalId | V |
| `pmi_core/estimation/engine.py:22, 71-91` | `group_packages` groups by a `storey` string for reporting only; it does not change the graph | V |

**Conclusion [V/I].** The only hard single-storey gate is `engineering.py:64`. The Stage 5.2 library and classifier already resolve storeys per element. However, nothing downstream preserves the storey **GlobalId**, and the only storey key available is version-scoped.

### 1.2 Support links and cross-package ordering

| Location | Behaviour | Label |
|---|---|---|
| `pmi_core/construction/dependencies.py:39-68` | `package_dependencies` materializes only the **intra-package** rules DR05 to DR08. DR09 and DR10 are never generated | V |
| `pmi_core/construction/engine.py:155` | Dependencies are generated per package; no cross-element edge exists in Stage 5.2 output | V |
| `pmi_core/construction/engine.py:228-229` | `dependency_issues` (invalid endpoints, conflicting relations, cycles) runs on the Stage 5.2 graph only | V |
| `MS/engineering.py:178-187` | Hard-coded intra-package milestone graph: 8 FS edges per package (DR05/DR06, DR06 ×3, DR07, DR08 ×3) | V |
| `MS/engineering.py:188` | The only addressable link endpoints are `POUR`, `FORM`, `STRIP` and `RELEASE` | V |
| `MS/engineering.py:196-198` | `support_links` from the manifest become FS edges with a fixed `rule_id` `"DR09"`, lag 0, `lag_basis` `elapsed` | V |
| `MS/manifest.json:89-102` | Link fields: `predecessor_gid`, `predecessor`, `successor_gid`, `successor`. **No** link ID, provenance, `input_state`, `declared_by`, evidence or approval reference | V |
| `MS/engineering.py:196-198` | An unknown GlobalId or event fails with a bare `KeyError`, not a validated refusal. There is no duplicate, self-link or cycle check before the handover; a cycle is caught later by CPM (`pmi_core/scheduling/cpm.py:34`) | V |
| `KB/construction_dependency_rules.csv:11` | DR09: COL-CONC (+CURE criterion) → BEAM-FORM / SLAB-FORM of the storey above; criterion = engineer input | V |
| `KB/construction_dependency_rules.csv:12` | DR10: storey n → storey n+1, "no inference from spatial adjacency" | V |
| `KB/construction_dependency_rules.csv:17` | DR15: "Spatial adjacency, contact or containment alone NEVER creates a dependency" (mandatory) | V |
| `KB/element_classification_rules.csv:15` | CR14: spatial adjacency never creates a classification or precedence | V |
| `KB/engineering_approval_register.csv:55-56, 61` | AP-DR09, AP-DR10 and AP-DR15 are PENDING | V |

### 1.3 Material and construction-method classification

| Location | Behaviour | Label |
|---|---|---|
| `classification.py:7-17` | Ordered regex list: CR02 AAC → CR03 block → CR04 precast → **CR05 cast-in-place** (`\bihw\b\|in het werk\|in[- ]situ\|cast[- ]in[- ]place\|现场浇注\|ter plaatse`) → **CR06 method unstated** (`beton\|concrete\|hormig\|混凝土\|砼\|\bC\d{2}/\d{2}\b\|\bHA-\d`) → CR09 → CR07 → CR08 | V |
| `classification.py:34-37` | The first matching rule wins. No material gives CR10; an unmatched name gives CR01 `other_material` | V |
| `classification.py:40-43` | If any material on the element fails the CR05 pattern, a CR05 result becomes `mixed_material_cast_in_place_candidate` | V |
| `classification.py:18, 72-73` | `scope` is `candidate` only when `category == "cast_in_place_concrete"` **and** `family in FAMILIES.values()`, where `FAMILIES` (line 18) maps only IfcColumn/IfcBeam/IfcSlab to {COL, BEAM, SLAB}. FND (set at lines 47-54 for IfcFooting and for CR11 foundation-name matches, i.e. an IfcBeam/IfcSlab/IfcWall whose own name or storey name matches `FOUNDATION`, line 19) and family `None` (for example IfcWall) are **always** `classification_only`. Everything else is `classification_only` | V |
| `engine.py:137-140` | Review inputs come from a **chained conditional** (`["UI07"] if CR11 … else ["UI06"] if category in {…} else []`), so at most one input is added. If `CR11` is in the rule IDs, the element gets `UI07` (line 138) and **not** `UI06`, even when its category is `concrete_method_unstated` (CR11 + CR06). Otherwise `UI06` is added when the category is `concrete_method_unstated`, `no_material` or `mixed_material_cast_in_place_candidate` (lines 139-140). A CR12 IfcFooting does **not** get UI07; with a `C30/37` name it gets only UI06 | V |
| `engine.py:142-143` | A non-candidate scope creates no package | V |
| `KB/required_user_inputs.csv:7` | UI06 "Construction method per element group (cast-in-place / precast / composite)", "Resolves CR06", default NONE, missing → BLOCKED | V |
| `KB/element_classification_rules.csv:6-7` | CR05 routes to RC items; CR06 is "HOLD - user confirms cast-in-place vs precast", citing RST names that give only the strength class (C25/30, C35/45) | V |

**Probe results** (unmodified `classify`) [V]:

| Material name(s) | Result |
|---|---|
| `C30/37` | CR06, `concrete_method_unstated`, `classification_only` |
| `Concrete_C30_37` (Nandini's USDZ name) | CR06 |
| `Cast-in-place concrete` (3-element frame) | CR05, `candidate`; adds CR13 on a slab |
| `C30/37 cast-in-place`, `C30/37 in situ` | CR05, `candidate` |
| `Precast C30/37` | CR04, `classification_only` |
| `Concrete masonry C30/37` | CR03 |
| `C25/30`, `HA-30/P/20/XC2` | CR06 |
| `C100/115` | **no rule matches**, CR01 `other_material`. The CR06 strength regex accepts only two-digit classes. This is a side finding; the outcome is blocked anyway |
| Two materials, `Cast-in-place concrete` + `C30/37` | `mixed_material_cast_in_place_candidate`, `classification_only` |

The last row means that adding a second material that states the method would **not** work, as well as conflicting with D3.

### 1.4 Concrete specification and BCCA catalogue

| Location | Behaviour | Label |
|---|---|---|
| `MS/engineering.py:154-155` | Refuses any `concrete_specification` other than `HA-25/P/20/XC2` | V |
| `pmi_core/estimation/engine.py:259-260` | The frozen `estimate_frame` (R0) applies the same HA-25 check | V |
| `MS/manifest.json:4, 37-39` | Milestone specification `HA-25/P/20/XC2`. Codes 05HHP00003 (COL), 05HHJ00003 (BEAM), 05HHL00003 (SLAB) | V |
| `KB/bcca_reference_mapping.csv:28-29, 34-35, 40-41` | For COL, BEAM and SLAB concrete, HA-25/P/20/XC2 is the primary row and **HA-30/P/20/XC2 an alternative**: 05HHP00103, 05HHJ00103, 05HHL00103. Concept dates 051222 and 160122 | V |
| `research/validation/engineering_approval_review/stage5_3_reference_selection.csv` (`5dcab26e…`, 14 rows) | Contains the HA-30 alternatives for COL, BEAM and SLAB-CONC. There is **no C30/37-named row**, and no other strength class | V |
| `pmi_core/estimation/references.py:58` | Each reference row must be `approval_status == "PENDING"` | V |
| `KB/engineering_approval_register.csv:12, 15, 18` | AP-W-COL-CONC, AP-W-BEAM-CONC and AP-W-SLAB-CONC descriptions say "concrete **HA-25**" | V |
| `KB/required_user_inputs.csv:9` | UI08 "Concrete class and consistency", selects the BCCA code, default NONE | V |
| `pmi_core/estimation/engine.py:25-68` | `estimate_operation` is generic and specification-agnostic: it reads coefficients and prices from `ref` | V |

**Strength correspondence [I, not verified from any repository source].** Under the Spanish designation `HA-fck/consistency/aggregate/exposure`, HA-30 nominally corresponds to fck = 30 N/mm² (cylinder), which is the cylinder value of EN 206 C30/37. However, "C30/37" alone does not fix the consistency (P), the maximum aggregate (20 mm) or the exposure class (XC2). Mapping C30/37 to `HA-30/P/20/XC2` is therefore an engineering declaration for Nandini (UI08, AP-W-*-CONC). PMI must not derive it.

### 1.5 Output flags and integrity gates

- `MS/engineering.py:200-204`: `scope: hypothetical_fixture_only` and `eligible_for_real_scheduling: False` [V].
- `MS/application.py:15-16`: the registered source and manifest hashes are hard-coded (`d06a3a78…`, `56548a75…`) [V].
- `MS/application.py:17-22`: the hashes of the two approval registers are hard-coded [V].
- `pmi_core/construction/library.py:51-53`: refuses any approval that is not PENDING [V].
- `library.py:63-64`: refuses universal default durations [V].

---

## 2. Teammate evidence: what PMI must preserve

### 2.1 Storeys and element-to-storey assignment

Inspected directly with IfcOpenShell [V]. The S3 and S4 documents make the same claims [C].

| File (SHA-256 prefix) | Storey GlobalId | Name | Elevation | Contained elements |
|---|---|---|---|---|
| S4 V1 (`f142bef8…`) and S1 V1 (`769f9f07…`) | `0miDfXgZLIxvNDdFmFztXs` | Level 00 | 0.0 | C01–C04 |
| | `0SGn$ecEPPQQ4Rxy4eewgn` | Level 01 | 3.5 | B01–B04, S01 |
| S4 V2 (`bb97ad70…`) and S1 V2 (`21e38e14…`) | `0kqmGD34LOkAs2I_ttzvm$` | Level 00 | 0.0 | C01–C04 |
| | `3MohjdSx9JpuC3UfxFaIWO` | Level 01 | 3.5 | B01–B04, S01 |

Full hashes [V]:
- S4 V1: `f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109`
- S4 V2: `bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc`

Observations:
- **The storey GlobalIds differ between V1 and V2; the names are equal** [V]. This matches GAP-12 and the S4 contract §1 "never join versions by storey" [C].
- **The S4 files keep the S1 storey GlobalIds for each version** [V].
- **Every element is directly contained in exactly one storey** [V].
- **There are 0 `IfcRelConnectsElements` in all four files** [V]. The IFC carries no structural connection data.
- **Storey elevation is not a sequencing basis** [V values, I conclusion]. Level 01 has elevation 3.5, but its contained beams occupy z 3.0–3.3 and the slab z 3.3–3.5 (S4 handover §1 [C], and the `PMI_Computational_Geometry.TopologyChange` property [V]). The beams lie wholly below their storey's elevation. Ordering by storey or by elevation would therefore be wrong. Only declared links may order packages.

### 2.2 Element identifiers PMI must preserve (all stable from V1 to V2 [V for the GlobalIds; C for the other identifiers])

The "Section" column is the **S1 authored (architectural) section** (`PMI_Speckle_Source.Section`, S3 request CSV). It is not the S4 computational body. In S4 the beam bodies are 0.3 × 0.3 m (z 3.0–3.3, between column faces: 5.6 m long in V1, 5.5 m in V2), because the slab region above z 3.3 is allocated to S01 (S4 handover §1 [C]; the `PMI_Computational_Geometry.TopologyChange` property [V]). The V1 columns are trimmed to z 0–3.3. The V2 columns are a 0.5 × 0.5 shaft to z 3.3 plus a non-convex cap from z 3.3 to 3.5 [C]. Formwork and quantities must use the S4 bodies, not the authored sections.

| PMI ID | IFC GlobalId (join key) | Class | Storey (name) | S1 authored section V1 → V2 |
|---|---|---|---|---|
| C01 | `1q9w92yLH2X9pK57tttiAJ` | IfcColumn | Level 00 | 400×400 → 500×500 |
| C02 | `3300177xbB3P5AOMkNew$$` | IfcColumn | Level 00 | 400×400 → 500×500 |
| C03 | `3iaIMNC$99zwYSETIMq3JB` | IfcColumn | Level 00 | 400×400 → 500×500 |
| C04 | `0FdNrAFPL18BaX$wvtF$nG` | IfcColumn | Level 00 | 400×400 → 500×500 |
| B01 | `0zxRDM5ED8AxdTswzzoyhG` | IfcBeam | Level 01 | 300×500 |
| B02 | `2USON08CPAZuDsNPCYG6me` | IfcBeam | Level 01 | 300×500 |
| B03 | `1TfS0F2fP69P_MghhltJby` | IfcBeam | Level 01 | 300×500 |
| B04 | `0yu823q8TCXRmHtxVGiqct` | IfcBeam | Level 01 | 300×500 |
| S01 | `1_XSb_$xrF_ecL9LBCzt20` | IfcSlab | Level 01 | 200 mm |

- **Other identifiers to carry through unchanged:**
  - `speckle_application_id` = the Rhino GUID (`S3/S3_Identity_Crosswalk.csv`), and the PMI ID (`PMI_Speckle_Source.PMI_ID`) [V];
  - the Speckle project `ee5d87be2f`, model `a23d927f70`, and versions V1 `dc8f18a010` and V2 `42e005c4d4` [V];
  - the source prototype SHA-256 in `PMI_Computational_Geometry.SourcePrototypeSHA256` [V].
- **Derived, not source:** the GlobalIds are derived as `ifcopenshell.guid.compress(application_id)` (`PMI_Speckle_Source.GlobalIdProvenance` [V]).
- **Material:** every element in all four files has the single `IfcMaterial` named `C30/37` [V]. PredefinedType is unset on all nine [V].

### 2.3 Contact registers: evidence only, never support

`S4/nandini/S4_Contact_Surface_Register.csv` has 40 rows: 16 in V1 and 24 in V2 [V]. Every row has `geometric_contact_only = True` and `formwork_requirement = NOT_DETERMINED (Nandini)` [V].

- **The pairs are unordered** (`element_a` and `element_b` are alphabetical) and carry **no** direction, load path or support semantics [V].
- **V1 contacts:**
  - beam to column end faces: 8 pairs, 0.09 m² each;
  - beam to slab at Z = 3.3: 4 pairs, 1.68 m²;
  - column to slab at Z = 3.3: 4 pairs, 0.16 m².
- **V2 contacts:** the same pattern with 1.65 m² beam-slab and 0.2025 m² column-slab contacts. In addition, each column cap touches the slab **edge laterally** on two vertical planes (X = −0.2 / 6.2 and Y = −0.2 / 6.2, 0.09 m²), giving 8 extra rows [V].
- **What this shows [I]:** a lateral edge contact is not a bearing support, so contact and support differ even in this small model.
- **What PMI may do with the register:** cite a register row as `contact_evidence_ref` on a link that an engineer has declared. It can never create, complete or validate a link.

### 2.4 What Nandini has been asked for and has not yet supplied

- `S3/S3_Nandini_Engineering_Input_Request.md` and the `.csv` (18 rows, 9 elements × V1/V2): every engineering column is blank, and `nandini_status = NOT_RECEIVED` [V].
- `S4/nandini/S4_Nandini_Geometry_Handover.md` §4 states explicitly that formwork, reinforcement, sequence and support links, holds, crews, calendar, concrete variant and construction method are all for Nandini to determine [C].
- `S3/source/12_S1_…/handover/S1_Engineering_Configuration.json`, `missing_engineering_inputs` [V], lists:
  - UI06, UI08 to UI17;
  - "inter-element dependencies and lags";
  - "acceptance of the net-volume allocation convention".
- `S4/app/src/s2_engineering.py:35-51` (Ahmed) validates only the **identifiers** (project, model, version, PMI ID, application ID) in a received configuration, and displays the values as HYPOTHETICAL [V]. T13 must not duplicate this. T13 checks completeness, types, units, provenance and consistency with qualification (§3.5).

---

## 3. Design

**Placement principle.** Every change goes into **new modules and new entry points**. The following stay unchanged:
- `MS/engineering.py`, `MS/manifest.json`, `MS/application.py` and the other milestone files;
- `pmi_core/construction/{classification,engine,dependencies,library}.py`;
- `pmi_core/estimation/engine.py` (including `estimate_frame`) and `pmi_core/scheduling/fixture.py`;
- `r0_worker`, the IFC4D R0 constants and the Stage 5.2 CSVs.

Proposed new modules (names for the lead to confirm, see Q6) [I]:

| Module | Purpose |
|---|---|
| `pmi_core/construction/storeys.py` | Storey register, V1/V2 storey-identity report |
| `pmi_core/construction/method_routing.py` | Construction-method declarations, `classify_with_method` |
| `pmi_core/construction/method_packages.py` | Parallel package builder for UI06-resolved elements (see §3.3 strategy) |
| `pmi_core/construction/support_links.py` | Support-link contract validation and edge materialization |
| `pmi_core/estimation/concrete_specification.py` | C30/37 (or any) concrete-specification contract |
| `research/implementation/controlled_multistorey/qualification.py` | The integrating entry point `qualify_multistorey(source, config)`. It deliberately avoids a `stage5_5` name, because Stage 5.5 is not authorized |

### 3.1 (a) Multi-storey qualification entry point

`qualify_multistorey(source, config, *, project_id, output)` returns a qualification and estimation handover. It **never** schedules. Its scheduling consumers stay behind D13. Requirements:

1. **Registered source.**
   - `config["source_sha256"] == sha256(source bytes)`.
   - `config["input_state"] == "hypothetical_fixture"`.
   - The IFC4 schema only.
   - Until D13 authorizes otherwise, tests use only synthetic fixtures generated in a temporary directory (see Q7).
2. **Storey register.**
   - **One record per IfcBuildingStorey,** with `storey_global_id`, `name`, `elevation` (as authored, with its unit), the version-scoped `pmi_storey_id`, the `source_sha256` and the contained element GlobalIds.
   - **The count is ≥ 1, and there is no maximum.** Instead, the declared storey set must match: `config["storeys"]` lists the expected storey GlobalIds **for this source hash**. Any IFC storey that is not declared, or declared storey that is absent, is refused (code `STOREY_SET_MISMATCH`).
   - **Duplicate storey GlobalIds** are refused.
3. **Containment.**
   - Every in-scope element is directly contained in exactly one IfcBuildingStorey: the same predicate as `engineering.py:71-74`, re-implemented in the new module.
   - The classifier's storey (`classification.py:22-32`) must resolve to the same storey. A disagreement is refused (`STOREY_CONTAINMENT_CONFLICT`).
   - Each element's `storey_global_id` must equal `config["elements"][gid]["storey_global_id"]` if Nandini's configuration states it. A mismatch is refused, never corrected.
4. **Preservation.**
   - Every package, activity and element-quantity record gains `storey_global_id` and `storey_name`, keeping the existing `storey_id`. These fields are additive and appear only in the new entry point's output.
   - The IFC bytes are never rewritten. Hash the source before and after.
5. **V1/V2 storey identity.**
   - A separate pure function, `compare_storey_registers(reg_v1, reg_v2)`, reports `{name, v1_storey_global_id, v2_storey_global_id, global_ids_equal, elements_v1, elements_v2}`. The S4 pair gives two rows with `global_ids_equal: false`.
   - The function **joins nothing**: version comparison uses element GlobalIds only.
   - A comparison or reporting call that tries to key V1/V2 records by `storey_id`, `storey_global_id` or storey name raises `STOREY_JOIN_REFUSED`.
6. **Cross-storey ordering.**
   - Packages on different storeys, and packages on the same storey, are ordered **only** by the explicit support links of §3.2.
   - No edge is created from storey order, elevation, element class, DR10, containment or contact (DR15, CR14).
   - A configuration with zero links therefore yields only intra-package edges. That is a test (T-ST-08).
7. **Unchanged gates.**
   - Geometry qualification (non-convex V2, solid intersection, computational tolerance) belongs to T09 and D1/D12. This entry point consumes T09's qualified result and does **not** relax `engineering.py:193-195` or `pmi_core/bim/geometry.py:55-58`.
   - Until T09 lands, the entry point refuses any input that the existing predicates refuse.
8. **Scale caveat [V rule, I numbers].**
   - Nine elements × 7 activities = 63 activities, at least 40, so the CP-SAT dates are nondeterministic.
   - Any later authorized run is compared on status, makespan, cost and feasibility, against an independent CPM and violation check, never on dates.

### 3.2 (b) Support-relationship input contract

`support_links` becomes a list of records. Every field is required unless it is marked optional. No field has a default.

| Field | Type / allowed values | Rule |
|---|---|---|
| `link_id` | string | Unique within the configuration |
| `source_sha256` | 64-hex | Must equal the run's source hash. Links are **per version** (Q8): V2 geometry differs, for example by the lateral cap contacts |
| `supporting_global_id` | IFC GlobalId | In the qualified scope |
| `supported_global_id` | IFC GlobalId | In scope and ≠ the supporting element |
| `predecessor_event` | `RELEASE` \| `STRIP` \| `POUR` | Endpoint in the supporting package. The existing `MS/engineering.py:188` vocabulary, minus `FORM`. The final set is Q4 |
| `successor_event` | `FORM` (proposed initial set) | Endpoint in the supported package. Q4 |
| `relation` | `FS` only | The CP-SAT core is FS-only. SS, FF, SF and monolithic pours are refused (`UNSUPPORTED_RELATION`) |
| `lag_minutes` | number ≥ 0 | **Explicit,** even when 0 |
| `lag_basis` | `elapsed` \| `working` | Explicit |
| `rule_id` | `DR09` \| `DR10` | Must exist in the loaded library (`library.tables["dependencies"]`). The rule is **cited**, never auto-materialized |
| `support_basis` | non-empty text | Nandini's engineering statement, e.g. "beam bears on column head; props removed after release" |
| `declared_by` | non-empty text | E.g. "Nandini (Teammate B)" |
| `declared_on` | ISO date | |
| `evidence_ref` | non-empty text | Where the statement is recorded |
| `input_state` | exactly `hypothetical_fixture` | Anything else is refused |
| `approval_ids` | list, must include the rule's approval (AP-DR09 or AP-DR10) | Every listed ID must exist in the registered registers with status PENDING. `APPROVED`, or an unregistered ID, is refused |
| `contact_evidence_ref` | optional, a list of `S4_Contact_Surface_Register.csv` row keys (`version`, `element_a`, `element_b`, `contact_plane`) | Informational only. It is never required and never sufficient. If it is present, the pair must match the link's elements, otherwise `CONTACT_REF_MISMATCH`. Its absence does not block, because support may come through temporary works |

**Element-level boundary declaration** (proposal, Q3): `config["elements"][gid]["support_boundary"]` is either `supported_by_links` or `ground_or_foundation_not_modelled`, with `support_boundary_basis`, `declared_by` and `evidence_ref`.
- An element declared `supported_by_links` must be the `supported_global_id` of at least one link.
- An element declared as a boundary must not be.
- This makes an omitted link a refusal instead of a silently unconstrained package. The S4 column bases are EXTERNAL faces with no foundation modelled [C], so the columns would be declared as boundaries by Nandini, not by PMI.

**Validation and materialization** (`support_links.py`):
1. Refuse the configuration on any of the following, reporting **all** issues and not only the first:
   - a missing field, wrong type or wrong value;
   - an unknown GlobalId;
   - a self-link or a duplicate `link_id`;
   - a duplicate (supporting, supported, events) tuple;
   - a link whose `source_sha256` belongs to another version;
   - a record whose provenance or approval fields come from a contact register instead of an engineer (for example `declared_by` empty, or `evidence_ref` pointing only to `S4_Contact_Surface_Register.csv`): `CONTACT_IS_NOT_SUPPORT`.
2. Materialize each link as one edge: `{predecessor_id, successor_id, relation: "FS", rule_id, lag_minutes, lag_basis, link_id, state: "declared_hypothetical", supporting_storey_global_id, supported_storey_global_id}`.
3. Run `pmi_core.construction.dependencies.dependency_issues` (reused, unmodified) on the **complete** graph (intra-package edges plus links). Any `DEPENDENCY_CYCLE`, `INVALID_DEPENDENCY` or `CONFLICTING_RELATIONSHIPS` result is refused before any handover is written.
4. **No storey-direction rule.** A link whose supporting element is on a higher-elevation storey than the supported element is **flagged** `STOREY_ORDER_REVIEW` in the output, not refused and not corrected. Elevation is not a reliable basis (§2.1).

**Proposed schema extensions (not part of this contract).** The Nandini request, `docs/handover/2026-11-29_Nandini_engineering_decision_request.md` §4.7, proposes three extra fields:
- `version` (V1/V2) on each link, which would be mapped to and checked against `source_sha256`;
- `allowed_link_events` (predecessor and successor lists), which would record her answer to Q4;
- `approval_coverage_opinion` (text), a governance note only, never an approval.

These are **PROPOSED only**. They are not part of this contract until the lead accepts them after independent review. No validation logic may depend on them before then. Until then, the link-event vocabulary above stays as written, and `source_sha256` is the only version binding.

**What is offered to Nandini, outside the engine:** a read-only "candidate pairs for your review" table, generated from the contact register: unordered pairs with areas, every row `status: NOT_A_SUPPORT_LINK`. It is a convenience for her to declare links. It is never an input to the engine. Whether to produce it is for the lead to decide, because Ahmed's register may already be sufficient.

### 3.3 (c) Classification change: construction method separate from strength

**Input contract:** `config["construction_methods"]`, keyed by GlobalId or by an explicit element-group list.

| Field | Values | Rule |
|---|---|---|
| `global_ids` | list | Each GlobalId occurs in at most one declaration |
| `construction_method` | `cast_in_place` \| `precast` \| `composite` | The UI06 enum (`KB/required_user_inputs.csv:7`) |
| `input_id` | `UI06` | Fixed |
| `declared_by`, `declared_on`, `evidence_ref`, `basis` | non-empty | Nandini's statement |
| `input_state` | `hypothetical_fixture` | Required |
| `approval_ids` | must include AP-CR06, all PENDING | |

**`classify_with_method(element, materials, spatial, declaration)`** calls the unmodified `classify()` first, then applies this table. The regex and the CSV are not changed:

| `classify()` result | Declaration | Outcome |
|---|---|---|
| `concrete_method_unstated` (CR06) | none | Unchanged: `classification_only`, UI06 blocker. This is today's behaviour |
| `concrete_method_unstated` (CR06), family **not** in {COL, BEAM, SLAB} (FND from IfcFooting/CR12 or from a CR11 foundation-name match, or family `None`, e.g. an IfcWall with no foundation-name match) | `cast_in_place` | **Not promoted:** stays `classification_only`. The declaration is recorded, and the element is reported as `METHOD_FAMILY_NOT_SUPPORTED`. This mirrors `classification.py:72-73`, which never grants `candidate` outside {COL, BEAM, SLAB} |
| `concrete_method_unstated` (CR06), family ∈ {COL, BEAM, SLAB} | `cast_in_place` | `category: cast_in_place_concrete`, `scope: candidate`. The rule IDs **keep CR06** (the evidence path), plus `method_resolution: {input_id: UI06, method, declared_by, evidence_ref}` and `routing_rule_id: CR05` (the outcome applied). The pending approvals become the union of AP-CR06 and AP-CR05 (Q2). CR13 is added for slabs, as at `classification.py:56-57` |
| `concrete_method_unstated` (CR06) | `precast` or `composite` | Refused: `METHOD_UNSUPPORTED` (there is no BCCA route: CR04, UI19, SLAB-PRECAST blocked). The element is **not** silently routed |
| `cast_in_place_concrete` (CR05 from the name) | `cast_in_place` | Consistent. The CR05 result is unchanged and the declaration is recorded as corroboration |
| `cast_in_place_concrete` (CR05) | `precast` or `composite` | Refused: `METHOD_CONFLICT` |
| `precast_concrete` (CR04), `concrete_block_masonry`, `aerated_concrete_block`, `steel`, `timber`, `masonry` | any | Refused: `METHOD_CONFLICT` or `METHOD_NOT_APPLICABLE`. A declaration never overrides a name-based exclusion |
| `mixed_material_cast_in_place_candidate`, `no_material`, `other_material` | any | Refused: `METHOD_NOT_APPLICABLE`. These need separate qualification |
| Foundation (family FND: CR11 foundation-name match or CR12 IfcFooting) | any | Never promoted (row above); CR11 elements never have scope `candidate`. The existing review inputs are unchanged: a CR11 foundation-name match keeps UI07 and, because `engine.py:137-140` is a chained conditional, does not also get UI06 (even with a `C30/37` name). A CR12 IfcFooting gets no UI07 from the engine, only UI06 when its name is CR06. A method declaration does not confirm a foundation or its type (UI07, CR12 PredefinedType) |

**Design rule (explicit):** `classify_with_method` promotes a CR06 result to `candidate` **only** when `family ∈ {COL, BEAM, SLAB}`. Foundations, walls and any other family stay non-candidate whatever the declaration says (test T-CM-12).

**Strength preserved:**
- The resolved classification also records `strength_designation` = the IFC material name verbatim (`"C30/37"`), together with the material evidence IDs.
- The IFC is not modified, no material is renamed or added (D3), and the name is never parsed into a different grade.
- **Why C30/37 cannot reach CR05 by accident:** the regex order is untouched and the probe shows that `C30/37` alone always gives CR06. The only path to `candidate` is an explicit UI06 declaration, which the output records.

**Package-builder strategy** (Q1). `build_construction` calls `classify` internally (`engine.py:131`) and skips non-candidates (`engine.py:142`). Editing it would change an existing Agent 1 file. The recommended route is **Option 6, a parallel builder with an equivalence oracle**:
- **Run unchanged:** run the unmodified `build_construction`.
- **Rebuild resolved elements:** for each element that `classify_with_method` resolves from CR06 to `candidate`, `method_packages.py` builds its package, activities, quantity requirements and catalogue options. It reuses `package_dependencies`, `catalogue_selection`, `validate_catalogue_choices`, `OPERATIONS` and `stable_id`. It never re-implements the dependency rules.
- **Merge and re-check:** merge the results, then re-run `dependency_issues`.
- **Oracle test:** for a `Cast-in-place concrete` element, `method_packages` must produce records **byte-identical** (canonical JSON) to what `build_construction` produces for the same element, except for the added `method_resolution`, `routing_rule_id` and `strength_designation` fields. The oracle is what keeps the duplicated loop body from drifting.
- **Alternative (Option 1):** an additive keyword-only parameter `construction_methods=None` in `build_construction`. It is less code, but it edits an Agent 1 file and needs an explicit lead exception to the roles decision. Option 4 (rewriting the material name in a copy of the import result) is **rejected**, because it is a renamed material in effect, which D3 forbids.

### 3.4 (d) Concrete-specification contract (C30/37 as a distinct specification)

**Input:** `config["concrete_specifications"]`, a list. Elements reference a specification by `specification_id`. Every field is required. A missing field is **refused**, never defaulted. All fields come from Nandini unless marked "PMI-checked".

| Field | Source | Refusal rule |
|---|---|---|
| `specification_id` | Nandini | Unique |
| `strength_class` | Nandini, PMI-checked | Must equal the IFC material name of every element that references it, byte for byte (`C30/37`). A mismatch gives `STRENGTH_MISMATCH` |
| `design_code_designation` | **Nandini** | E.g. a designation of the form HA-fck/consistency/aggregate/exposure. PMI never derives it from `strength_class` |
| `consistency`, `max_aggregate_mm`, `exposure_classes` | **Nandini** | Must be consistent with `design_code_designation` (string-level check only) |
| `strength_correspondence_basis` | **Nandini** | A text statement of why `design_code_designation` corresponds to `strength_class`, with its reference. Required because the correspondence is an engineering statement (§1.4 [I]) |
| `catalogue` | **Nandini** | `{COL-CONC, BEAM-CONC, SLAB-CONC: bcca_code}` for each family present. Each code must exist in the registered reference selection (`reference_sha256`), and its `bcca_summary` must contain `design_code_designation` verbatim. Otherwise `CATALOGUE_GRADE_MISMATCH`, which covers silent substitution: for example, a HA-25 code under a C30/37 specification is refused |
| `curing` | **Nandini** | Per family or per element: `curing_method`, `curing_elapsed_hours` (> 0), `curing_criterion` (time or strength, with the value and unit, e.g. % of fck), `conditions_assumed` (temperature or season), `evidence_ref`. Applies to UI12, AP-W-CURE and AP-DR07 |
| `release_and_striking` | **Nandini** | Per family, separately for **sides** and for **soffit/props** (UI13): `striking_elapsed_hours_from_pour` (> 0), `release_criterion` (time or strength), `reshoring` (bool + text), `evidence_ref`. Applies to AP-DR08 and AP-W-FRM-STRIP. A projected release never clears a field hold |
| `inspection` | **Nandini** | `inspection_elapsed_hours`, **`inspection_hours_basis`** (inspector working time or elapsed hold; this is M6 / UI17 / GAP-16), `inspection_condition` |
| `productivity` | **Nandini** | Either `catalogue_coefficients_only: true` (the BCCA labour and equipment coefficients are used unadjusted), or an explicit list of adjustments `{work_item, factor, basis, evidence_ref}`, each applied **exactly once** |
| `crews`, `crew_by_operation`, `equipment`, `concurrent_throughput` | **Nandini** | UI14. Positive integer capacities. Positive demand with zero capacity makes the mode invalid (the existing `estimate_operation` rule) |
| `supply` | **Nandini** | `manual_handling_and_staged_supply` (bool) and any restart or batching allowance (F01 pattern) |
| `declared_by`, `declared_on`, `evidence_ref`, `input_state` = `hypothetical_fixture` | Nandini | Required |
| `approval_ids` | PMI-checked | Must include the AP-W-{COL,BEAM,SLAB}-CONC approvals for the families present, plus AP-W-CURE, AP-DR07 and AP-DR08. All PENDING |

**Behaviour:**
- `validate_concrete_specification(spec, ifc_materials, references, registers)` returns the full list of missing or invalid fields, then raises. It never returns a partially filled specification.
- There is **no** default specification and no fallback to `HA-25/P/20/XC2`. The HA-25 literal exists only in the frozen paths (`engineering.py:154`, `estimation/engine.py:259`), and those paths are not touched.
- Estimation reuses the unmodified `estimate_operation` with the selected reference row. Every cost record carries the label **"BCCA catalogue estimate for Andalucía, Dec-2023"**, plus `concept_price_date_ddmmyy`, the cost breakdown and the coefficient units, unchanged from the reference row.
- **Catalogue rows today [V]:** the registered selection holds HA-30/P/20/XC2 alternatives, so a C30/37 specification is possible **only** if Nandini declares that designation. Any other designation (for example HA-30/B/20/XC2 or a different exposure) has **no** registered reference row and is refused. A new reference selection would need its own registration and review, which is outside T12.
- **Approval-text caveat [V]:** AP-W-COL-CONC, AP-W-BEAM-CONC and AP-W-SLAB-CONC describe "concrete HA-25". Whether these same PENDING approvals cover a HA-30 variant, or whether a separate pending AP-X row is needed, is a question for the lead (Q5b). PMI must not add or edit approval rows.

### 3.5 (e) Engineering-configuration intake fields for T13

T13 checks a received configuration against this list. It reports missing values and **never fills them**. It reuses Ahmed's identifier check (`S4/app/src/s2_engineering.py:35-51`) by reference, and adds the value-level checks below. It is keyed by `ifc_global_id` and `source_sha256` **per version**.

**Document level:**
- `project_id`, `source_sha256` (per version), `reference_sha256`, `input_state`;
- `storeys` (the storey GlobalIds per source hash, §3.1);
- `construction_methods` (§3.3);
- `concrete_specifications` (§3.4);
- `support_links` (§3.2);
- `crews`, `crew_by_operation` (FORM / REBAR / CONC / STRIP), `equipment`;
- `catalogue` for the REBAR, FORM and FRM-STRIP items (one code per work item, each in the registered selection);
- the `scheduling` block: calendar timezone, working windows, date exceptions, `evidence_ref`, start, horizon, tick, resource capacities. This block is **checked only**; it is used only once D13 is lifted.

**Per element** (`ifc_global_id`):

| Field | Unit / type | Input |
|---|---|---|
| `storey_global_id` (optional cross-check) | GlobalId | |
| `specification_id` | ref | UI08 |
| `support_boundary` (+ basis) | enum | §3.2 |
| `formwork_m2`, `formwork_rule` | m², text | UI10 / UI11. Depends on the Option A geometry; Ahmed's face register is evidence |
| `reinforcement_kg`, `reinforcement_boq` | kg, text | UI09. No kg/m³ conversion |
| `sequence` | `cage_first` (COL) \| `formwork_first` (BEAM, SLAB) | `overlap` is refused (SS, FS-only core). Nandini states it; it is not copied from the engine constraint |
| `inspection_elapsed_hours`, `inspection_hours_basis`, `inspection_condition` | h, enum, text | UI17 / M6 |
| `curing_elapsed_hours`, `curing_condition` | h, text | UI12. May instead come from the specification; exactly one source, never both |
| `striking_elapsed_hours_from_pour`, `striking_condition` | h, text | UI13. Same rule |
| `manual_handling_and_staged_supply` | bool | |
| `evidence_ref` | text | |

**Intake verdicts per field:** `PRESENT_VALID`, `MISSING`, `INVALID_TYPE`, `INVALID_VALUE`, `CONFLICT` (for example both element-level and specification-level curing), `UNKNOWN_IDENTIFIER`, `NOT_HYPOTHETICAL` (an `input_state` other than `hypothetical_fixture`, or any value labelled approved).
- A number must be finite and of the right sign. A bool is refused where a number is expected (the existing `references.number` rule).
- A blank is `MISSING`, never 0.

### 3.6 (f) Acceptance criteria

**Implementation acceptance, later.** None of this is claimed now.
1. All new tests pass, with hand-calculated expectations.
2. **R0 is byte-identical:**
   - the registered digests match (`controlled_frame.ifc` `8932ed0e…`, `r0_5_schedule.json` `c892fe27…`, `r0_15_schedule.json` `04ad9df1…`, and the full list in `research/implementation/stage5_4d/test_results.md`);
   - `check_integrity.py` reports 0 changed, missing or added;
   - `git diff --stat` is empty for every frozen and Agent 1 path listed in §3.
3. **The 3-element milestone is byte-identical:**
   - `engineering_handover.json` (deterministic, no solver) and the canonical JSON of `schedule.json`'s `activities`, `dependencies`, `work_packages`, `element_quantities` and `cpm` equal a golden capture taken **before** the first implementation commit (Q9);
   - CP-SAT OPTIMAL 20,295 min, 21 activities and 26 edges hold.
4. `pmi-regression-runner` gives `COMPLETE_BASELINE_PASS` 83/83, and the new tests are counted separately.
5. The old entry point still refuses two storeys and C30/37. This regression test proves the generalization is isolated.
6. No output contains `APPROVED`, every output keeps the 88 approvals PENDING and AP-TOL unset, and `real_project_eligible` is false.
7. A separate independent-verifier review is done.
8. No nine-element schedule is run until D13 is lifted.

### 3.7 Test plan (unittest; synthetic fixtures generated in temporary directories)

**Fixture F2S** (synthetic two-storey frame, built in a temporary directory with `ifcopenshell.api` in the same way as `create_frame`; never one of Ahmed's files):
- **Elements:** one column on storey "L0" and one beam on storey "L1", with disjoint solids, material `C30/37`, and new GlobalIds.
- **Variant F2S-CIP:** material `Cast-in-place concrete`, for the oracle.
- **Variant F2S-V2:** the same elements with regenerated storey GlobalIds (simulating V1/V2).

**Hand-calculated structural expectations** for F2S with one declared link (column RELEASE → beam FORM, FS, lag 0):
- 2 packages × 7 activities = **14 activities**;
- 2 × 8 intra-package edges + 1 link = **17 edges**;
- 0 graph issues;
- topological order: column FORM/REBAR before column POUR before column RELEASE before beam FORM.

**Hand-calculated CPM expectation** (written when the test is written):
- Use a 24/7 elapsed calendar in the test.
- Use declared productive hours that are whole numbers.
- The network has branches (`MS/engineering.py:178-187`). After each POUR, CURE and RELEASE run in parallel and both feed STRIP. The support link leaves the column **RELEASE only**; column CURE → column STRIP is a parallel branch that does not feed the link.
- Notation: durations d(·), link lag L, and P_c = finish of the column POUR = d(col REBAR) + d(col FORM) + d(col INSP) + d(col POUR) (cage first; INSPECTION waits for both FORM and REBAR, which are sequential here).
- Column branch end: E_col = P_c + max(d(col CURE), d(col RELEASE)) + d(col STRIP).
- Beam branch end: E_beam = P_c + d(col RELEASE) + L + d(beam FORM) + d(beam REBAR) + d(beam INSP) + d(beam POUR) + max(d(beam CURE), d(beam RELEASE)) + d(beam STRIP) (formwork first).
- **Expected makespan = max(E_col, E_beam).** It is not a single chain sum. The test must choose the values so that both branch ends are stated, and should include one case where the column CURE is longer than its RELEASE, to show that CURE does not delay the beam.
- Each term is stated in the test.
- The CPM result is compared with an independent check of dependencies, durations, calendar and capacity. CP-SAT is not needed below 40 tasks; if it is run, it must be OPTIMAL and validated.

| ID | Test | Expectation |
|---|---|---|
| T-ST-01 | `qualify_multistorey` on F2S (cast-in-place declared) | Accepted. Each package carries the correct `storey_global_id` and name |
| T-ST-02 | Old `MS.engineering.estimate` on F2S | Still raises "Expected one IFC4 storey." |
| T-ST-03 | An element without containment, or with two containers | Refused |
| T-ST-04 | A declared storey set that differs from the IFC set (missing, extra or duplicate) | `STOREY_SET_MISMATCH` |
| T-ST-05 | `compare_storey_registers(F2S, F2S-V2)` | 2 rows, `global_ids_equal: false`, equal names. Element join by GlobalId succeeds |
| T-ST-06 | Any attempt to key V1/V2 by storey | `STOREY_JOIN_REFUSED` |
| T-ST-07 | The source IFC hash before and after qualification | Equal |
| T-ST-08 | F2S with zero links (both elements declared boundary) | Exactly 16 edges: no inferred cross-package edge, no DR10 edge |
| T-SL-01 to 12 | Support-link contract: each missing required field; unknown GlobalId; self-link; duplicate; FS-only (SS refused); lag missing; `input_state` ≠ hypothetical; `APPROVED` or unregistered approval ID; wrong `source_sha256` (other version); contact-register-only provenance (`CONTACT_IS_NOT_SUPPORT`); `contact_evidence_ref` pair mismatch; cycle (two mutual links) | Each refused with its code. All issues reported together |
| T-SL-13 | A `supported_by_links` element without a link; a boundary element with a link | Refused (if Q3 is accepted) |
| T-SL-14 | A supporting element on the higher storey | Accepted and flagged `STOREY_ORDER_REVIEW`; no edge changed |
| T-CM-01 to 09 | Method table §3.3, every row, including `C30/37` + no declaration (unchanged), `C30/37` + `cast_in_place` (candidate, CR06 kept, UI06 recorded, `routing_rule_id` CR05), `Precast C30/37` + `cast_in_place` (conflict), mixed materials, steel, a CR11 foundation-name match (with a `C30/37` name) that keeps UI07 and does not get UI06, and a GlobalId in two declarations | As in the table |
| T-CM-10 | `strength_designation` | Equals `"C30/37"` verbatim. The IFC material name is unchanged |
| T-CM-11 | Oracle: `method_packages` vs `build_construction` on F2S-CIP | Byte-identical canonical JSON, except for the 3 added fields |
| T-CM-12 | (i) IfcFooting + `C30/37` + `cast_in_place` declaration. (ii) IfcWall + `C30/37` + `cast_in_place` declaration, where the wall's name (e.g. "Wall W1") **and** its storey name (e.g. "L0") do not match `FOUNDATION` (`classification.py:19`). Otherwise the wall becomes a CR11 FND case, which T-CM-01 to 09 cover. The fixture asserts the wall has family `None` and no CR11 before checking the outcome | Both stay `classification_only` (`METHOD_FAMILY_NOT_SUPPORTED`). No package is created. The footing (CR12) gets UI06 and no UI07; the wall gets UI06 |
| T-CS-01 to 10 | Specification: each missing field; a HA-25 code under C30/37 (`CATALOGUE_GRADE_MISMATCH`); a designation with no registered row; a strength mismatch with the IFC; bool, NaN, 0 or negative hours; curing given at both the element and specification level (`CONFLICT`); no specification at all (refused, no default); a productivity adjustment listed twice (refused) | Refused, all issues listed |
| T-CS-11 | A valid hypothetical specification on F2S using the registered HA-30/P/20/XC2 rows (05HHP00103 / 05HHJ00103) | Cost = quantity × published unit price, hand-calculated from the CSV row. Hours and cost are reconciled separately. The label "BCCA catalogue estimate for Andalucía, Dec-2023" and the concept date are present |
| T-IN-01 to 06 | T13 intake verdicts on a synthetic configuration: one case per verdict code | As specified in §3.5 |
| T-GOV-01 | All outputs: no `APPROVED`; 88 PENDING; AP-TOL unset; `real_project_eligible` false; `scope: hypothetical_fixture_only` | Pass |
| T-REG-01 | The R0 digests and `check_integrity.py` | Unchanged |
| T-REG-02 | The 3-element golden comparison (§3.6.3) | Byte-identical |
| T-REG-03 | `pmi-regression-runner` | 83/83 `COMPLETE_BASELINE_PASS` |

**Environments:** the IFC and construction tests run in `.venv`; any CPM or CP-SAT test runs in `.venv-planning`. Nothing is installed.

---

## 4. Values required from Nandini (none exist today [V])

1. **Construction method** (UI06) per element or element group, with basis and evidence. The cast-in-place route is the only one supported for packaging.
2. **The C30/37 concrete specification** (§3.4):
   - the design-code designation, consistency, maximum aggregate and exposure class(es);
   - the strength-correspondence basis;
   - the BCCA codes for COL-, BEAM- and SLAB-CONC.
3. **Curing:** method, elapsed hours, criterion (time or strength) and assumed conditions (UI12).
4. **Release and striking:** sides vs soffit/props, hours from the pour, criterion, and reshoring (UI13).
5. **Inspection:** hours, the **basis** (inspector working time or elapsed hold, M6) and the condition (UI17).
6. **Productivity:** either confirmation that the BCCA coefficients are used unadjusted, or explicit adjustments each applied once. Also crews, crew per operation, equipment, throughput and capacities (UI14).
7. **Per element** (for V1 and V2 separately):
   - `formwork_m2` and its rule, and `reinforcement_kg` and its basis (UI09, UI10, UI11);
   - `sequence`;
   - `manual_handling_and_staged_supply`;
   - `evidence_ref`.
8. **Support links,** per version, in the §3.2 contract, and the support-boundary declarations (for example the column bases).
9. **REBAR, FORM and FRM-STRIP catalogue codes,** or confirmation of the existing selection rows.
10. **Proposals for the scheduling block** (crew capacities). The calendar is Chloe's decision (UI15).

---

## 5. Open questions for the lead

- **Q1.** Package-builder strategy: approve Option 6 (a parallel builder plus a byte-equivalence oracle), or grant an exception for Option 1 (an additive keyword in `pmi_core/construction/engine.py`)?
- **Q2.** For UI06-resolved elements: keep `rule_ids` with CR06, add `routing_rule_id: CR05`, and put both AP-CR05 and AP-CR06 on the pending list?
- **Q3.** Adopt the support-completeness rule (each element is either `supported_by_links` or an explicit boundary declared by Nandini)?
- **Q4.** The link endpoint vocabulary: is the predecessor RELEASE, STRIP or POUR, and the successor FORM only? Lags are explicit. Monolithic or SS relations are refused while the core is FS-only.
- **Q5.**
  - (a) Refuse any declared catalogue proxy outright (recommended under D4), or allow a labelled hypothetical proxy?
  - (b) Do AP-W-*-CONC (described as HA-25) cover a HA-30 variant, or is a separate pending AP-X row needed? PMI will not add one.
- **Q6.** The module locations and names in §3. The research folder deliberately avoids a `stage5_5` name.
- **Q7.** May `qualify_multistorey` be run (qualification and estimation only, no scheduling) on the S4 V1 file after T09, before D13 is lifted? Or synthetic fixtures only?
- **Q8.** Confirm that support links are declared **per version** (bound to `source_sha256`), although the element GlobalIds are equal.
- **Q9.** Authorize a pre-implementation golden capture of the 3-element milestone outputs under `outputs/t12/golden/`. This is the 3-element run, not the nine-element one.
- **Q10.** Should the contact-derived "candidate pairs for review" table (§3.2) be produced, or is Ahmed's register sufficient?
- **Side findings for the record** [V], with no change proposed by this task:
  - (i) The CR06 strength regex misses three-digit classes (`C100/115` falls to CR01).
  - (ii) `MS/engineering.py:196-198` fails on bad links with a bare `KeyError` and does no pre-handover cycle check.
  - (iii) The integration assessment's note that the `.xlsx` workbook is unreadable is outdated; `.venv` openpyxl reads it.

---

## 6. What could not be verified

- **The C30/37 ↔ HA-30 strength correspondence** is domain knowledge [I]. No repository source states it.
- **No new code exists,** so all of §3 is design [I]. No test was written or run, and no baseline was run (excluded by the task).
- **Ahmed's claims about S4 are not reproduced here** [C]: geometry validity, zero overlaps and EXPRESS results. They are T09's scope.
- **Nandini's values** do not exist yet, and nothing in this document stands in for them.
