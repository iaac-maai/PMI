# Phase A (synthetic GraphSAGE) methodological review packet for Codex

Prepared by the lead on 2026-11-30.
- **Status:** frozen and pending methodological review. Not trained. `REVIEW_APPROVED` is absent, so full training and evaluation refuse.
- **Code:** implemented by a research subagent; the lead re-verified the protocol hash, the 34/34 tests, the absence of `pmi_core` imports and the absence of `REVIEW_APPROVED`.
- **Separation:** Phase B (DSLIB v3.4 temporal and LSTM feasibility) belongs to Agent 3 and is not part of this packet.

## Frozen inventory (LF SHA-256; lines)

| File | SHA-256 | Lines |
|---|---|---|
| `PROTOCOL.md` | `fb8da0e3de7422a91fa43cc479a5120aa773b87e4b1f3200e8e7ab8359bb124a` | 210 |
| `PROTOCOL.sha256` | `6d8a99d4020ac7c5524585e012942fc5c3503166929c4c77639025ae05c1bfab` | 1 |
| `PROTOCOL_ERRATA.md` (ER01–ER05, all open) | `ddad9c90e3431800ca26bd858a62275bb0bbba0095bed79d06fc58e9619d07da` | 9 |
| `EXPERIMENT_INVENTORY.md` (E1–E8) | `17719d560ff2db0d614ac9563e2abc5c676793310da15b892d0c12446cfe9774` | 23 |
| `generator.py` | `0caa53f48d3c0064ccce3fa60e126d8dc8e889f7a709e5cb58e011aa8795368a` | 213 |
| `simulator.py` | `c143a639f97f708fec000bfe76856280a10c34493c8c2c3dff620137a34fdffd` | 189 |
| `graph.py` | `2c9ae790b7b9dc58301b60e01c86ff368161b5956a32dd705c04e30520377fbe` | 137 |
| `baselines.py` | `524187fcb3cf1695cf08bb06c38ed8aa81f906622479c974b1b6e31dbe4a4614` | 90 |
| `models.py` | `4b977bb04ccc69979efcd6ef383bcfdf522a0b5bca2691b6cfb0533ed5e41fa9` | 63 |
| `train.py` | `c0cc86ce8433ceea54880f3182cc967d22644af386271d78c36159d0c6a36242` | 192 |
| `evaluate.py` | `11e58293a29d74afac827b7a746d73eb9206d0428adbbf175667da94ab08a15a` | 167 |
| `tests/test_simulator.py` | `7f459cfd0427ecc334d74d2d132de5c1acf54425221ddeaa8b345878748a8248` | 111 |
| `tests/test_data_pipeline.py` | `3cceb003deff9616d41a12d2a2de5d5814de001b5f5763ff98fcf43092b3f2f8` | 117 |
| `tests/test_models_and_gates.py` | `697f5350f56489052e56667f3c8bd31d87ac0bddd6e1d8a0cb524c30dabd4b85` | 93 |

All paths are under `research/implementation/ai_track/`. There are 14 files, 1,615 lines. The aggregate fingerprint is in `2026-11-30_PhaseA_review_packet.json`, written alongside this file. Smoke artefacts in `outputs/ai_track/smoke/` (git-ignored) are not results.

## Freeze record (from PROTOCOL.md)

- Frozen 2026-11-30, before any model training.
- Only the simulator, generator and graph unit tests had run.
- Training-family label summary statistics were inspected once to sanity-check the generator: zero-wait fraction 0.64–0.88 per training family. No validation or test labels were inspected.
- Corrections go only to `PROTOCOL_ERRATA.md`.

## Test coverage: 34/34 OK

| Group | Tests |
|---|---|
| Calendar (4) | `test_next_working`, `test_worked_and_inverse`, `test_finish_spans_lunch`, `test_week_total` |
| Dispatch simulator, hand-computed (8) | `test_two_activities_one_resource`, `test_zero_wait_unconstrained`, `test_nonworking_gap_not_counted`, `test_hold_not_counted_as_resource_wait`, `test_hold_then_resource_wait`, `test_dependency_wait_not_counted`, `test_demand_above_capacity_rejected`, `test_decomposition_identity_on_generated` |
| Generator (3) | `test_determinism_by_seed`, `test_all_families_valid`, `test_variants_share_structure` |
| Splits (3) | `test_family_disjoint_and_complete`, `test_groups_do_not_straddle_splits`, `test_held_out_topology` |
| Leakage (4) | `test_feature_names_clean`, `test_features_independent_of_labels`, `test_graph_module_does_not_import_simulator`, `test_competition_edges_are_incomparable_and_symmetric` |
| Independence (1) | `test_no_pmi_core_in_generator_or_simulator` |
| Models and controls (4) | `test_controls_have_identical_parameter_count`, `test_forward_on_generated_graph`, `test_no_edge_mode_ignores_edges`, `test_shuffle_preserves_degrees` |
| Metrics (3) | `test_metrics_hand_values`, `test_bootstrap_point_values`, `test_undefined_relative_reported_absolute` |
| Review gates (4) | `test_protocol_hash_matches`, `test_review_file_absent`, `test_full_training_refused_without_review`, `test_full_evaluation_refused_without_review` |

## Reproduction (read only; no training)

```powershell
& .\.venv\Scripts\python.exe -B -m unittest discover -s research/implementation/ai_track/tests -v
# protocol hash (LF):
& .\.venv\Scripts\python.exe -B -c "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('research/implementation/ai_track/PROTOCOL.md').read_bytes().replace(b'\r\n',b'\n')).hexdigest())"
```

Environment: `.venv`, Python 3.14.7, torch 2.15.0+cpu, torch_geometric 2.8.1, scikit-learn 1.9.1. Nothing was installed. The subagent estimates the full run at ≤ 21 min CPU, from about 0.5 s per epoch for the GraphSAGE arm; the budget is 45 min.

## Remaining limitations and open review points

1. **ER01, blocking before the full run:** the secondary target `y2` (protocol §9) is not yet wired into `train.py` or `evaluate.py`. Fixing it changes code fingerprints, so a new packet will be issued.
2. **Single dispatch policy:** labels come from one deterministic RPW dispatcher, so the model may learn that rule (§14).
3. **Graph contribution:** every learned arm receives hand-made resource-load aggregates. A GraphSAGE arm without aggregates would test whether edges alone carry competition information. **Reviewer decision:** add it via erratum or not.
4. **Other §14 limitations:** approximate hold conversion in CPM features; one calendar; invented family parameters; three seeds only.
5. **One pre-freeze look at training labels:** declared in the freeze record.
6. **Hash check normalisation (ER02):** the gate normalises CRLF to LF before comparing.
7. **Claims:** synthetic only; no S4 data; no production integration; LSTM and GNN-LSTM deferred.

Training requires methodological acceptance **and** Chloe's separate authorization (creating `REVIEW_APPROVED`).
