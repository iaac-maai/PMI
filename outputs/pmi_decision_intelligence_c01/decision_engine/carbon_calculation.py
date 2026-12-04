from dataclasses import dataclass
from decimal import Decimal
from quantities import Input, State, check_inputs, result


@dataclass(frozen=True)
class CarbonLine:
    component_id: str
    module: str
    amount: Input
    factor: Input
    declared_amount: Decimal


def calculate(lines, modules, basis):
    """Aggregate a declared nonoverlapping boundary using factor declared amounts."""
    lines, modules = tuple(lines), set(modules)
    allowed = {"A1","A2","A3","A1-A3","A4","A5"}
    if not modules or not modules <= allowed or ("A1-A3" in modules and modules & {"A1","A2","A3"}):
        raise ValueError("Incompatible or overlapping environmental modules")
    unit = "kgCO2e"
    inputs = tuple(item for line in lines for item in (line.amount,line.factor))
    keys = [(item.component_id,item.module) for item in lines]
    if any(not item.component_id for item in lines) or len(set(keys)) != len(keys):
        raise ValueError("Duplicate or undefined environmental allocation")
    observed = {item.module for item in lines}
    if observed - modules:
        raise ValueError("Environmental factor lies outside assessment boundary")
    if observed != modules:
        return result(None,unit,basis,State.MISSING,inputs,"declared module has no lines")
    total = Decimal(0)
    for line in lines:
        q, f = line.amount, line.factor
        denom = line.declared_amount
        if not isinstance(denom, Decimal) or not denom.is_finite() or denom <= 0:
            raise ValueError("Factor declared amount must be positive")
        state, reason = check_inputs((q,f),(q.unit,f"{unit}/{q.unit}"))
        if reason:
            return result(None,unit,basis,state,inputs,reason)
        total += q.value / denom * f.value
    return result(total,unit,basis,State.HYPOTHETICAL,inputs)
