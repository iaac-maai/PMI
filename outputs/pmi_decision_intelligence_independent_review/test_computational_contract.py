from dataclasses import replace
from decimal import Decimal
import unittest

from computational_contract import Input, Mode, Origin, Provenance, State, migrate_legacy_state, resolve


class Compatibility(unittest.TestCase):
    def setUp(self):
        self.rate = Input("rate", Decimal("3.4"), "EUR/m3", "composite", "fixture", Provenance(
            Origin.SOURCE_DERIVED, "catalogue:record", "a" * 64), State.SUBMITTED)
        self.expected = {"unit": "EUR/m3", "basis": "composite", "scope": "fixture"}

    def gate(self, record, mode=Mode.RESEARCH, **kwargs):
        return resolve(record, **self.expected, mode=mode, **kwargs)

    def test_sourced_research_does_not_change_qualification(self):
        self.assertEqual(self.gate(self.rate).status, "hypothetical")
        self.assertIsNone(self.gate(self.rate, Mode.QUALIFIED).value)
        self.assertEqual(self.rate.qualification, State.SUBMITTED)

    def test_missing_and_withdrawn_never_compute(self):
        missing = replace(self.rate, value=None)
        self.assertEqual(self.gate(missing).status, "missing")
        withdrawn = replace(self.rate, qualification=State.WITHDRAWN)
        self.assertIsNone(self.gate(withdrawn).value)

    def test_scope_units_basis_and_digest_fail_closed(self):
        for field in ("unit", "basis", "scope"):
            self.assertEqual(self.gate(replace(self.rate, **{field: "different"})).status, "unresolved")
        self.assertEqual(self.gate(replace(self.rate, provenance=replace(self.rate.provenance, sha256=None))).status, "unresolved")

    def test_qualified_requires_verified_receipt_and_synthetic_is_never_qualified(self):
        declared = replace(self.rate, qualification=State.QUALIFIED, receipt_id="receipt")
        self.assertIsNone(self.gate(declared, Mode.QUALIFIED).value)
        self.assertIsNone(self.gate(declared, Mode.QUALIFIED, authorize_receipt=lambda r: False).value)
        # This injected verifier is an interface double, not an engineering approval.
        self.assertEqual(self.gate(declared, Mode.QUALIFIED, authorize_receipt=lambda r: r == declared).status, "qualified")
        synthetic = replace(declared, provenance=Provenance(Origin.SYNTHETIC, "fixture"))
        self.assertIsNone(self.gate(synthetic, Mode.QUALIFIED, authorize_receipt=lambda r: True).value)

    def test_legacy_marker_requires_original_provenance(self):
        with self.assertRaises(ValueError):
            migrate_legacy_state("hypothetical", "synthetic:preliminary-scenario:sample")
        with self.assertRaises(ValueError):
            migrate_legacy_state("hypothetical", "synthetic:preliminary-scenario:sample", Origin.SYNTHETIC)
        fields = migrate_legacy_state("source_unqualified", "catalogue:record")
        self.assertEqual(fields, (Origin.SOURCE_DERIVED, State.SUBMITTED))
        recovered = migrate_legacy_state("source_unqualified", "synthetic:preliminary-scenario:sample", Origin.SOURCE_DERIVED)
        self.assertEqual(recovered, fields)
        self.assertEqual(migrate_legacy_state("qualified", "catalogue:record", Origin.SOURCE_DERIVED)[1], State.REVIEWED)


if __name__ == "__main__":
    unittest.main()
