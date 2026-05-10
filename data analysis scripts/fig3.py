#!/usr/bin/env python3

import os
import csv

MIRNA = "hsa-miR-34a-5p"
BASE_DIR = "/volumes/XXIV/hiwi/mirpathdb_v1/hsa_genetrail2_results"

PATHWAYS = [
    {"pathway": "MicroRNAs in cancer", "database": "KEGG.txt", "evidence": "strong"},
    {"pathway": "Notch signaling pathway", "database": "NCI.txt", "evidence": "strong"},
    {"pathway": "Mesodermal Commitment Pathway", "database": "WikiPathways.txt", "evidence": "strong"},
    {"pathway": "Neural Crest Differentiation", "database": "WikiPathways.txt", "evidence": "strong"},
    {"pathway": "Notch Signaling Pathway", "database": "WikiPathways.txt", "evidence": "strong"},
]

OUTPUT_CSV = f"{MIRNA}_recreated_results.csv"


def read_tab_file(file_path):
    rows = []
    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            rows.append(row)
    return rows


def find_pathway_row(file_path, pathway_name):
    rows = read_tab_file(file_path)

    for row in rows:
        name = row.get("#Name", "").strip()
        if name.lower() == pathway_name.lower():
            hits = int(row["Hits"]) if row.get("Hits", "").strip() else 0
            expected_hits = float(row["Expected Score"]) if row.get("Expected Score", "").strip() else 0.0
            pvalue = float(row["P-value"]) if row.get("P-value", "").strip() else 0.0
            targets = row.get("Info", "").strip()

            return {
                "hits": hits,
                "expected_hits": expected_hits,
                "pvalue": pvalue,
                "targets": targets,
            }

    return None


def main():
    results = []

    for item in PATHWAYS:
        pathway = item["pathway"]
        database = item["database"]
        evidence = item["evidence"]

        mirna_folder = f"{MIRNA}_{evidence}.txt"
        file_path = os.path.join(BASE_DIR, mirna_folder, database)

        row = {
            "Database": database.replace(".txt", ""),
            "Pathway": pathway,
            "Evidence": f"experimental ({evidence})",
            "Hits": "",
            "Expected hits": "",
            "P-value": "",
            "Targets": "",
            "Status": "not found",
        }

        if os.path.exists(file_path):
            found = find_pathway_row(file_path, pathway)
            if found:
                row["Hits"] = found["hits"]
                row["Expected hits"] = found["expected_hits"]
                row["P-value"] = found["pvalue"]
                row["Targets"] = found["targets"]
                row["Status"] = "ok"
            else:
                row["Status"] = "pathway not found"
        else:
            row["Status"] = "file not found"

        results.append(row)

    for r in results:
        print(r)

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["Database", "Pathway", "Evidence", "Hits", "Expected hits", "P-value", "Targets", "Status"]
        )
        writer.writeheader()
        writer.writerows(results)

    print(f"\nSaved to {OUTPUT_CSV}")


if __name__ == "__main__":
    main()