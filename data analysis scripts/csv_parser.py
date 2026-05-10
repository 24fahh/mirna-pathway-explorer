#!/usr/bin/env python3

import csv
import json
from pathlib import Path

input_json = Path("PI3K_AKT_signaling_pathway.json")
output_csv = Path("PI3K_AKT_signaling_pathway.csv")


with input_json.open("r", encoding="utf-8") as f:
    data = json.load(f)

# FIX HERE
if isinstance(data, list):
    original_content = data
else:
    original_content = data.get("original_content", [])

fieldnames = ["miRNA", "Evidence", "Hits", "Expected hits", "P-value", "Targets"]

with output_csv.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()

    for item in original_content:
        writer.writerow({
            "miRNA": item.get("mirna", ""),
            "Evidence": item.get("evidence", ""),
            "Hits": item.get("hits", ""),
            "Expected hits": item.get("expected-hits", ""),
            "P-value": item.get("p-value", ""),
            "Targets": item.get("targets", ""),
        })

print("Done")