from dataclasses import dataclass
from decimal import Decimal
from quantities import Result, State
from objectives import (
    Alternative, Objective, Receipt, Status, compare, valid_digest,
)


@dataclass(frozen=True)
class SyntheticAlternative:
    id: str
    fixture_sha256: str
    feasibility: str
    outputs: dict[Objective, Result]


def evaluate(rows, criteria, weights=None, anchors=None):
    """Use the finite ranking algorithm with internally generated synthetic grants."""
    project = "synthetic-comparison-only"
    alternatives, grants, feasibility = [],{},{}
    for row in rows:
        if not valid_digest(row.fixture_sha256):
            raise ValueError("Require one fingerprint of the synthetic fixture")
        receipts = []
        feasibility_ref = f"synthetic:feasible:{row.id}"
        if row.feasibility == "feasible":
            feasibility[feasibility_ref] = (project,row.id,row.fixture_sha256)
        for key, output in row.outputs.items():
            ref = f"synthetic:output:{row.id}:{key}"
            if output.scope != "hypothetical_fixture_only" or output.real_project_eligible is not False:
                raise ValueError("Synthetic ranking only")
            if output.status is State.HYPOTHETICAL:
                if not all(source.startswith("synthetic:") for source in output.sources):
                    raise ValueError("Synthetic provenance required")
                receipt = Receipt(key,row.fixture_sha256,output.basis,output.unit,Status.QUALIFIED,
                                  output.value,row.fixture_sha256,ref)
                grants[ref] = (project,row.id,receipt)
            else:
                status = Status(output.status.value)
                receipt = Receipt(key,row.fixture_sha256,output.basis,output.unit,status,None,reason=output.reason)
            receipts.append(receipt)
        alternatives.append(Alternative(row.id,project,row.fixture_sha256,row.feasibility,
                                       feasibility_ref,tuple(receipts)))
    ranked = compare(alternatives, project, criteria, weights, anchors,
                     grants=grants,feasible_bindings=feasibility)
    ranked["hypothetical_vectors"] = ranked.pop("qualified_vectors")
    ranked["status"] = "hypothetical"
    return ranked
