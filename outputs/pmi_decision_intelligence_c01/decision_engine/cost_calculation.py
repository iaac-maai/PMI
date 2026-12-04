from dataclasses import dataclass
from decimal import Decimal
import re
from quantities import Input, State, check_inputs, result


@dataclass(frozen=True)
class CostLine:
    scope_id: str
    quantity: Input
    rate: Input


def calculate(lines, currency, basis):
    """Price disjoint measurement scopes. Each line is a bundle or one defined component."""
    lines = tuple(lines)
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("An explicit three-letter currency is required")
    sources = tuple(item for line in lines for item in (line.quantity, line.rate))
    if not lines:
        return result(None, currency, basis, State.MISSING, (), "no cost lines")
    scopes = [line.scope_id for line in lines]
    if not all(scopes) or len(set(scopes)) != len(scopes):
        raise ValueError("Cost scope IDs must be nonempty and disjoint")
    total = Decimal(0)
    for line in lines:
        q, r = line.quantity, line.rate
        state, reason = check_inputs((q,r),(q.unit,f"{currency}/{q.unit}"))
        if reason:
            return result(None,currency,basis,state,sources,reason)
        total += q.value * r.value
    return result(total,currency,basis,State.HYPOTHETICAL,sources)
