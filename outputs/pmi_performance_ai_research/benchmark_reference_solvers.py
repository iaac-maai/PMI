"""Time the registered non-project construction demonstration problem."""
from copy import deepcopy
from pathlib import Path
from statistics import median
import csv
import sys
import time

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[1]))

from research.implementation.stage5_4b.demo import construction_demo, cpm_comparison, benchmark_path
from research.implementation.stage5_4b.engine import solve


def main():
    problem = construction_demo(version="v1.1")
    assert problem["scope"] == "hypothetical_fixture_only"
    rows = []
    for name, operation in (("CPM comparison", cpm_comparison), ("CP-SAT solve", solve)):
        values = []
        timings = []
        for _ in range(6):
            staged = deepcopy(problem)
            start = time.perf_counter()
            result = operation(staged)
            timings.append((time.perf_counter() - start) * 1000)
            if name == "CP-SAT solve":
                assert result["status"] == "OPTIMAL" and result["validated"]
                values.append(result["objective_minutes"])
            else:
                values.append(result["makespan_minutes"])
        assert len(set(values)) == 1
        rows.append({"operation": name, "first_ms": timings[0], "warm_median_ms": median(timings[1:]),
                     "warm_samples": 5, "fixture_makespan_minutes": values[0],
                     "scope": "hypothetical_fixture_only", "fixture": benchmark_path(False, "v1.1").name})
    with (OUT / "REFERENCE_SOLVER_BENCHMARKS.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(rows)


if __name__ == "__main__":
    main()
