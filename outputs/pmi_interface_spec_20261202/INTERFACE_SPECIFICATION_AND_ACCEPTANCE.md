# Independent specification: physical interface identity and joint chains (proposal)

2 December 2026. **Specification only.** No code, rule or evidence was changed. The autonomous candidate, the export ZIP, the unzipped export and the current release are untouched. This is a design for future work, not a correction of the original rules. It is also not an impact engine. Scope is `hypothetical_fixture_only`, `real_project_eligible: false`. D13 is active. All 88 approvals are PENDING and AP-TOL is unset. Nothing here is engineering-approved.

**Status of the requirements.** Every requirement below comes either from a finding in the export or from an engineering reading that Nandini must confirm. Items marked **[NANDINI]** need her decision. This spec does not decide them. It is to be reviewed after her independent comparison and must not be implemented before.

## 0. Evidence this spec rests on (from the export)

| Observation | Where |
|---|---|
| The engine assigns no interface IDs. The `interface` object on a joint activity holds only element GlobalIds and a contact ID. | `05_activity_register` |
| In V2 each column–slab pair carries three declarations (two vertical, one horizontal, e.g. J13, J14, J15 for C01/S01), but the engine has 4 JOINT_PREP and 4 JOINT_INSPECT nodes per revision, one per element pair. | `14_interface_predicate_comparison` |
| All 28 V2 joint edges are ambiguous (`ambiguous_V2:J13\|J14\|J15` and the other three triples), so `interface_id` is null. | `06_dependency_edge_register` |
| The engine detects 16 contacts in V2. The declared physical interfaces number 24. | `00_counts`, source B inventory |
| The beam–slab horizontal bounds are reachable, but the path runs through another interface's joint nodes. | `P1_path_activities` for J03 |
| The vertical STRIP→FORM bounds are never reachable: 0/8 (V1) and 0/16 (V2). | predicate summary |
| 8 (V1) and 12 (V2) declarations have no matching engine edge. | `10_unmatched_engineering_declarations` |

## 1. Unique physical interface identity

**Requirement.** Each physical interface needs a stable identity in the engine's own output. It is distinct from the geometric contact, the support candidate and the engineering J-number.

- **IF-1. Identity key.** `interface_uid = UUIDv5(namespace, model_sha256 | sorted(element_a_gid, element_b_gid) | face_a_id | face_b_id | contact_surface_id | orientation)`. Never use only the element pair.
- **IF-2. Evidence level.** Record `evidence_level` ∈ {`geometry_only`, `registered_face_register`, `engineering_declared`}. Identities from geometry alone are `candidate`, and only a registered face or contact register may promote them.
- **IF-3. Mapping to J-numbers.** J-numbers are external engineering labels. Store them as `external_labels[]` with source, source hash and revision. Match by face or contact-surface identity. **Never match by element pair when more than one declaration shares the pair.** An unmatched or ambiguous label stays unresolved. It is never guessed.
- **IF-4. Orientation.** `horizontal` and `vertical` are properties of the interface. They come from the contact normal and the declared role. They are not inferred from the element classes. **[NANDINI]**: confirm the rule for a stop-end interface on a column cap (a vertical declaration on a geometrically horizontal contact face).
- **IF-5. No new facts.** The engine states what it has measured. Support, exposure and access remain declarations.

## 2. Multiple interfaces between the same element pair

- **MI-1.** The interface count per pair is unbounded. The engine must emit one record per distinct contact surface, never one per pair.
- **MI-2.** Contact detection must not collapse co-located faces. In V2 the target is 24 interface records. The cause of 16 versus 24 must be established (surface merging, the 0.05 m tolerance, bounding-box contacts), and not assumed. Record any reduction as a diagnostic with both counts.
- **MI-3.** Pair-level lookups are allowed only as a diagnostic (`pair_shared_with_n_interfaces`). Predicates and edges are always interface-level.
- **MI-4.** When a pair has more than one interface, an edge or activity carrying only a pair is a **defect** to be reported (test A3).

## 3. Interface-specific joint activity generation

- **JA-1.** Generate JOINT_PREP and JOINT_INSPECT **per `interface_uid`**, not per element pair. Activity identity is derived from the interface UID and the type.
- **JA-2.** Each joint activity carries `interface_uid`, `orientation`, the external labels and the method key (section 4). Each is null when unknown.
- **JA-3.** Each joint activity has **exactly one** interface. An activity that names two interfaces is rejected.
- **JA-4.** Chain edges are interface-scoped: `predecessor_bound → prep(uid) → inspect(uid) → successor_bound`. The bounds follow the interface's declared bound pair (section 4).
- **JA-5.** A joint node is never reused to satisfy another interface. A path through another interface's nodes does not count (cf. J03 in the export).
- **JA-6.** Where no engineering input exists for effort or inspection, the nodes are generated as `obligation_only` with the missing-input codes. They are not silently omitted (cf. B's `missing_joint_fields`).

## 4. Horizontal versus vertical joint construction methods

- **JM-1.** The method belongs to the interface orientation, not to the element pair. Each method is a named, versioned rule in the library with its own bound pair, activities and required inputs.
- **JM-2. Horizontal.** The declared bound pair in the export is RELEASE→POUR, with preparation and inspection between them.
- **JM-3. Vertical.** The declared bound pair is STRIP→FORM. Exposure of the covered face follows STRIP, and preparation and inspection finish before the later element's FORM. **[NANDINI]**: confirm that this order, and whether anything else must be ordered against slab reinforcement (limitation L1 in B's report).
- **JM-4. Stop-end removal.** In V2 the column-STRIP→slab-FORM links (role `stop_end_removal`) are a separate role from vertical joint preparation. The spec keeps them distinct. **[NANDINI]**: confirm whether the two share nodes.
- **JM-5.** The chosen method and its basis are recorded on the activity. The library never mixes the two methods in a single chain.
- **JM-6.** All method parameters (hold, effort, inspection basis) stay `missing` until supplied. This spec adds no durations and no default values.

## 5. Revision tracking of physical interfaces

- **RT-1.** Interfaces are tracked across revisions by **physical identity**, never by label. The match key is the pair of element GlobalIds plus the face or surface identity. The J-number is not stable across revisions (V2 has additional interfaces that renumber from J13 onward).
- **RT-2.** Status per interface between revisions: `unchanged`, `modified` (geometry, area or orientation changed), `added`, `removed`, `ambiguous` (several candidate matches, so not auto-resolved).
- **RT-3.** A record is `{interface_uid_V1, interface_uid_V2, status, evidence, label_V1, label_V2}`. The label mapping is derived data. It is never the key.
- **RT-4.** A change in orientation or role (for example horizontal to vertical because of a stop-end) is `modified`, with both values kept.
- **RT-5.** Derived joint activities inherit the status of their interface. Impact analysis may consume this record. Building impact analysis is out of scope here and belongs to Codex.

## 6. Explicit engineering dependency provenance

- **PV-1.** Each edge has exactly one `origin` ∈ {`rule_derived`, `engineering_declared`, `both`}. `both` means the rule derived an edge and a declaration matches the same endpoints.
- **PV-2.** An `engineering_declared` edge carries the declaration ID, its source file and hash, its approval IDs, and `approval_state` (PENDING for all of them now). It also carries lag, basis and calendar exactly as declared.
- **PV-3.** A declaration the engine does not realise as an edge is reported as unmatched, with a reason code (`no_such_activity`, `no_exact_pair`, `ambiguous_interface`, `conflicts_with_rule`). It is never added silently (the existing behaviour, kept).
- **PV-4.** A rule edge never takes engineering status from a geometric contact. `engineering_confirmed` stays reserved for exact declaration matches, and does not mean approved.
- **PV-5.** Lag is never defaulted. If no declaration applies, it is `unavailable`.

## 7. Detection of incomplete joint chains

Each interface gets a **chain status** computed from the graph. It is never inferred from counts.

| Status | Meaning |
|---|---|
| `complete` | Strict chain predecessor-bound → prep(uid) → inspect(uid) → successor-bound, all for that interface. |
| `missing_prep` / `missing_inspect` | The node does not exist for the interface. |
| `unordered` | The nodes exist but one of the three edges is missing. |
| `wrong_order` | The edges run in a different order from the interface's method. |
| `wrong_attribution` | The chain consists of another interface's nodes. |
| `reachable_without_joint` | The bounds are reachable (P1), but through no joint nodes of this interface. |
| `unreachable` | Even P1 fails. |
| `ambiguous` | The interface cannot be told apart from another one in the same pair. |

- **DT-1.** Per-interface statuses and a summary go into the readiness output. Any status other than `complete` blocks promotion to timed use. This does not change the existing block (timed scheduling is not eligible).
- **DT-2.** The statuses of the V1 and V2 exports serve as baseline expectations (section 8, B-cases).

## 8. Independent acceptance cases

These are black-box cases for the verifier. They run on a **copy** of any future candidate, never on the current one. Inputs are the registered S4 V1 and V2 (hashes `f142bef8…`, `bb97ad70…`) and small synthetic fixtures declared `hypothetical_fixture`. None of the cases uses a real project.

### A. Identity and attribution
| ID | Case | Expected |
|---|---|---|
| A1 | **V2 ambiguity.** The V2 C01/S01 pair, which has three declarations (J13, J14, J15). | Three distinct `interface_uid`s. Each J-label maps to exactly one. None of the 3 maps to a pair. |
| A2 | The same for the C02, C03 and C04 pairs with S01. | Same as A1 for all four pairs: 12 labels, 12 UIDs. |
| A3 | **Incorrect attribution.** Hand-modify a copy so that one of the three joint nodes of C01/S01 is linked to J15's chain only. | The checker returns `wrong_attribution` for the interface whose nodes were swapped, and does not report `complete`. |
| A4 | A declaration whose label matches no face. | `unresolved`, with a reason. It is not attached to any interface. |
| A5 | Re-run twice on identical bytes, with `PYTHONHASHSEED` varied. | Identical UIDs and statuses. |
| A6 | One extra contact surface added to a synthetic pair. | The interface count goes up by exactly one. Existing UIDs are unchanged. |
| A7 | Element pair given in swapped order. | Same UID. |

### B. Chains and ordering
| ID | Case | Expected |
|---|---|---|
| B1 | **V1 baseline.** The 4 beam–slab horizontal interfaces (J03, J06, J09, J12). | None is `complete`. `reachable_without_joint` or `missing_prep` is reported. The export's P3 = 0 for them must not be hidden. |
| B2 | Column–slab horizontals (V1 J13–J16). | `complete` only if the strict chain exists for that interface. |
| B3 | **Missing vertical ordering.** The 8 V1 and 16 V2 vertical interfaces. In the export STRIP→FORM is unreachable. | `unreachable` or `unordered` for every vertical interface where the STRIP→FORM order is absent. No vertical is `complete`. |
| B4 | Synthetic: a vertical joint where prep runs after the successor's FORM. | `wrong_order`. |
| B5 | Synthetic: prep present, inspect removed. | `missing_inspect`. |
| B6 | Synthetic: both nodes present, no edge between them. | `unordered`. |
| B7 | Horizontal and vertical interfaces on one pair, a chain for the horizontal only. | The horizontal is `complete` and the vertical is not. A joint chain is never shared. |
| B8 | A stop-end removal link (V2 role) with no vertical preparation. | The removal edge is accepted, and the vertical joint is still flagged. |
| B9 | Acyclicity after adding interface chains to V1 and V2. | No cycles. Phase-graph mutual links stay as documented. |

### C. Provenance and revisions
| ID | Case | Expected |
|---|---|---|
| C1 | Declarations matched by an exact edge (8 V1, 8 V2 in the export). | `origin` is `engineering_declared` or `both`, with the declaration ID, hash, `PENDING` and lag 0 elapsed. |
| C2 | Unmatched declarations (8 V1, 12 V2). | Each has a reason code. The edge count is unchanged. |
| C3 | An edge with no declaration. | Lag is `unavailable`, never 0 by default. |
| C4 | A declaration with a wrong hash. | Refused. |
| C5 | V1→V2 tracking. | Interfaces V1 J13–J16 match the V2 interfaces by physical identity. The mapping is not by J-number. The 8 added interfaces are `added`. Nothing is `removed` unless a surface actually disappeared. Orientation changes are `modified`. |
| C6 | Swap the labels in a copy (J-numbers renumbered). | The tracking result is unchanged. |
| C7 | Ambiguous V1→V2 candidates (synthetic). | `ambiguous`, never auto-resolved. |

### D. Guardrails (all must hold in every case)
- D-1. The registered IFC bytes and every registered hash are unchanged.
- D-2. The frozen R0 path, the production seams, the manifests and Candidate 03 are untouched.
- D-3. Outputs keep `scope: hypothetical_fixture_only` and `real_project_eligible: false`. No value is labelled approved or validated. All 88 approvals stay PENDING.
- D-4. No duration, date, cost or schedule is produced. D13 stays active.
- D-5. Nothing is claimed that the geometry only suggests. Contacts stay `not verified support`.
- D-6. The 81/108 baseline outputs of the current release are reproduced byte for byte by the unmodified current candidate, and are kept as the regression reference. A new candidate lives in a separate directory.

## 9. Preparing the independent review of Codex's impact implementation

Codex's candidate is not available yet, so no review has started and none is claimed. When it arrives, I will do the following.

1. **Intake.** Record the candidate path, its file list and its SHA-256 values before running anything. Copy it to a scratch location and run all checks on the copy. Do not execute it from inside its own folder.
2. **Scope check against this brief.** The candidate must not alter the autonomous engine rules, the registered inputs, the protected seams or the frozen R0 path. It must not label any impact result as approved, and it must not produce schedules, costs or dates (D13).
3. **Reproduce.** Re-run its tests and its own reported counts in the correct environments (`.venv` for the Python 3.14 suites). Use the baseline of 83 tests, and compare the new candidate's counts with the recorded ones. Compare no `PYTHONHASHSEED`-dependent dates.
4. **Interface handling.** Apply sections 1–7 and the A, B and C cases as a lens to its use of the export (pair-level versus interface-level, J-labels as keys, ambiguity, vertical ordering). Findings are labelled as spec gaps if the candidate never claimed to cover them.
5. **Impact logic.** Check that every impacted element or activity traces to a V1→V2 change recorded in the registered pair (4 authored changes, 4 computational consequences, 1 metadata-only slab). Check that the output distinguishes physical change, rule-derived consequence and engineering declaration. Check that no input comes from Nandini's comparison before she has finished it. Check negative controls: identical inputs give no impact, and an unregistered model gets no S4 evidence.
6. **Reporting.** Findings get IDs, severity and evidence. They go to `research/validation/autonomous_verifier/`, in the verifier's own area. The verdict vocabulary is PASS, CONDITIONAL PASS or NO-GO, at computational-verification level only. It is never engineering acceptance.

## 10. Open decisions (for the lead and Nandini, not decided here)
1. IF-4 and JM-4: the treatment of stop-end faces, and whether removal and preparation share nodes.
2. JM-3: the confirmed vertical order and the relation to slab reinforcement.
3. MI-2: why V2 shows 16 contacts against 24 declared interfaces. This should be diagnosed before any rule change.
4. Whether interface UIDs should be introduced as a new entry point beside the frozen candidate or inside a new candidate. The current candidate must not be edited.
5. When this spec moves from proposal to a work package. It waits for Nandini's independent comparison.
