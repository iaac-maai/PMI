"""Exercise the existing registered seven-element disposable fixture and typed adapter."""

from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(HERE.parent / "engineering")]
from dependency import translate_links
from tests.test_generalized_production import GeneralizedProductionTests, fixture


def rebind(source, qualification):
    elements = {row["element_global_id"]: {"family": row["family"]} for row in qualification["packages"]}
    original = qualification["dependency_events"]
    declarations = []
    for row in original:
        predecessor, first = row["predecessor"].split(":")
        successor, last = row["successor"].split(":")
        provenance = {"approval_state": "PENDING", "evidence_ref": row["relationship_id"]}
        declaration = dict(predecessor_global_id=predecessor, predecessor_event=first,
                           successor_global_id=successor, successor_event=last, lag_minutes=row["lag_minutes"],
                           lag_basis=row["lag_basis"], provenance=provenance)
        declarations.append({**declaration, "relation": row["relation"], "role": "support",
                             "confirmed_declaration": declaration})
    digest = sha256(source.read_bytes()).hexdigest()
    typed = translate_links("disposable", digest, elements, declarations)
    expected = {(row["predecessor"], row["successor"], row["relation"], row["lag_minutes"], row["lag_basis"])
                for row in original}
    actual = {(row.predecessor, row.successor, row.relation, row.lag_minutes, row.lag_basis) for row in typed}
    assert len(elements) == 7 and expected == actual
    return {"source_sha256": digest, "elements": len(elements), "translated_edges": len(typed),
            "registered_compiler_input_unchanged": True}


def main():
    # The protected registration itself checks the exact byte-bound fixture and qualification.
    # No replacement fixture or test monkeypatch can bypass those source checks.
    with TemporaryDirectory(prefix="pmi-phase-ii-synthetic-") as directory:
        source = Path(directory) / "synthetic.ifc"
        qualification, *_ = fixture(source, 3)
        evidence = rebind(source, qualification)
    suite = unittest.TestSuite(GeneralizedProductionTests(name) for name in (
        "test_repeated_packages_existing_estimation_cpm_and_cp_sat",
        "test_shared_ifc4d_round_trip_and_ahmed_handoff",
    ))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    evidence.update(tests=result.testsRun, failures=len(result.failures), errors=len(result.errors),
                    skipped=len(result.skipped), scope="registered_disposable_synthetic_only")
    (HERE / "synthetic_receipt.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    return 0 if result.wasSuccessful() and not result.skipped else 1


if __name__ == "__main__":
    raise SystemExit(main())
