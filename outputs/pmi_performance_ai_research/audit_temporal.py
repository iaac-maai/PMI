"""Audit DSLIB workbook timestamps and available columns without exporting measurements."""
from collections import Counter
import csv
from datetime import datetime
from pathlib import Path
import json
import re
from statistics import median

from openpyxl import load_workbook


OUT = Path(__file__).resolve().parent
REPO = OUT.parents[1]
SOURCE = REPO / "data" / "raw" / "ghent" / "construction_excel"
FEATURES = {"Baseline Start", "Baseline End", "Actual Start", "Actual Duration", "Remaining Duration",
            "Percentage Completed", "Earned Value (EV)", "Planned Value (PV)", "Resource Demand"}


def audit_workbook(path):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        sheets = []
        for name in workbook.sheetnames:
            match = re.fullmatch(r"(?:Project Control\s*-\s*)?TP\s*(\d+)", name)
            if match:
                sheets.append((int(match[1]), name))
        observations = []
        for period, name in sorted(sheets):
            preview = list(workbook[name].iter_rows(min_row=1, max_row=8, max_col=40, values_only=True))
            date = None
            found = set()
            for row in preview:
                for col, value in enumerate(row[:-1]):
                    if value == "TP Status Date" and isinstance(row[col+1], datetime):
                        date = row[col+1]
                found.update(cell for cell in row if isinstance(cell, str) and cell in FEATURES)
            observations.append((period, date, found))
        valid = [date for _, date, _ in observations if date is not None]
        period_ids = {period for period, _, _ in observations}
        return {
            "sheet_count": len(observations),
            "dated_sheets": len(valid),
            "unique_period_ids": len(period_ids) == len(observations),
            "strictly_increasing_dates": all(a < b for a, b in zip(valid, valid[1:])),
            "fields": dict(Counter(field for _, _, fields in observations for field in fields)),
        }
    finally:
        workbook.close()


def main():
    with (REPO / "data" / "processed" / "gnn_dslib" / "manifest.csv").open(encoding="utf-8-sig", newline="") as stream:
        manifest = list(csv.DictReader(stream))
    included = [row for row in manifest if row["included"] == "True"]
    results = [audit_workbook(SOURCE / row["file"]) for row in included]
    feature_counts = Counter()
    for row in results:
        feature_counts.update(row["fields"])
    sizes = [row["sheet_count"] for row in results]
    valid = [r for r in results if r["sheet_count"] >= 2 and r["sheet_count"] == r["dated_sheets"]
             and r["unique_period_ids"] and r["strictly_increasing_dates"]]
    output = {"manifest_records": len(manifest), "previous_gg_included_workbooks": len(included),
              "temporal_sheet_count_min_median_max": [min(sizes), median(sizes), max(sizes)],
              "tracking_sheets": sum(sizes), "dated_tracking_sheets": sum(r["dated_sheets"] for r in results),
              "workbooks_with_monotonic_complete_dates_and_two_observations": len(valid),
              "field_header_presence_by_sheet": dict(sorted(feature_counts.items())),
              "completion_labels_validated": False,
              "availability_asof_validated": False,
              "aligned_ifc_tabular_temporal_corpus_identified": False}
    print(json.dumps(output, indent=2))
    (OUT / "temporal_audit.json").write_text(json.dumps(output, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
