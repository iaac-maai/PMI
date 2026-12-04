from dataclasses import dataclass
from quantities import Input, State, check_inputs, result


@dataclass(frozen=True)
class Resource:
    resource_id: str
    effort: Input
    capacity: Input


def calculate(resources, process_floor, basis):
    """Compute a simultaneous fixed-crew productivity bound in working hours."""
    resources = tuple(resources)
    unit = "working_hour"
    inputs = (process_floor, *(item for row in resources for item in (row.effort,row.capacity)))
    if not resources:
        return result(None,unit,basis,State.MISSING,inputs,"no resource receipts")
    identifiers = [row.resource_id for row in resources]
    if not all(identifiers) or len(set(identifiers)) != len(identifiers):
        raise ValueError("Resource IDs must be nonempty and distinct")
    state, reason = check_inputs((process_floor,), (unit,))
    if reason:
        return result(None,unit,basis,state,inputs,reason)
    working_time = process_floor.value
    for row in resources:
        effort, capacity = row.effort,row.capacity
        state, reason = check_inputs((effort,capacity),
                                    (f"{row.resource_id}.hour",f"{row.resource_id}.unit"))
        if reason:
            return result(None,unit,basis,state,inputs,reason)
        if not capacity.value or capacity.value != capacity.value.to_integral_value():
            return result(None,unit,basis,State.UNRESOLVED,inputs,"capacity must be a positive whole resource count")
        working_time = max(working_time,effort.value/capacity.value)
    return result(working_time,unit,basis,State.HYPOTHETICAL,inputs)
