#!/usr/bin/env python3

from pathlib import Path
import pandas as pd
import re
import sys

# =========================
# SETTINGS
# =========================

# folder that contains all csv files
BASE_DIR = Path("/volumes/XXIV/hiwi/mirpathdb_v1/hsa_pvalues")

# output file
OUTPUT_FILE = "recreated_table.csv"

# p-value range
P_MIN = 0.0
P_MAX = 0.05

# table rows to recreate from your screenshot
TARGETS = [
    {"database": "KEGG",         "pathway": "MicroRNAs in cancer"},
    {"database": "KEGG",         "pathway": "Pathways in cancer"},
    {"database": "WikiPathways", "pathway": "Signaling Pathways in Glioblastoma"},
    {"database": "WikiPathways", "pathway": "DNA Damage Response (only ATM dependent)"},
    {"database": "KEGG",         "pathway": "Prostate cancer"},
    {"database": "Reactome",     "pathway": "Generic Transcription Pathway"},
    {"database": "KEGG",         "pathway": "Hepatitis B"},
    {"database": "WikiPathways", "pathway": "Integrated Pancreatic Cancer Pathway"},
    {"database": "WikiPathways", "pathway": "Integrated Breast Cancer Pathway"},
    {"database": "KEGG",         "pathway": "PI3K Akt signaling pathway"},
    {"database": "KEGG",         "pathway": "Chronic myeloid leukemia"},
    {"database": "WikiPathways", "pathway": "miRNA Regulation of DNA Damage Response"},
    {"database": "WikiPathways", "pathway": "DNA Damage Response"},
    {"database": "WikiPathways", "pathway": "G1 to S cell cycle control"},
]

# evidence -> filename suffix
EVIDENCE_TO_SUFFIX = {
    "predicted-intersection": "prediction_intersection",
    "predicted-union": "prediction_union",
    "weak experimental evidence": "weak",
    "strong experimental evidence": "strong",
    "any experimental evidence": "all",
}

# database display name -> filename prefix
DATABASE_TO_PREFIX = {
    "KEGG": "KEGG",
    "WikiPathways": "WikiPathways",
    "Reactome": "Reactome",
    "Biocarta": "Biocarta",
    "NCI": "NCI",
    "Pfam": "Pfam",
    "GO Biological Process": "GO_Biological_Process",
    "GO Cellular Component": "GO_Cellular_Component",
    "GO Molecular Function": "GO_Molecular_Function",
    "Chromosomes": "Chromosomes",
    "Cytogenic bands": "Cytogenic_bands",
}

# =========================
# HELPERS
# =========================

def normalize_text(s: str) -> str:
    s = str(s).strip().lower()
    s = s.replace("&", "and")
    s = re.sub(r"[_\-]+", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s

def find_matching_column(columns, target_pathway):
    target_norm = normalize_text(target_pathway)

    # exact normalized match
    for col in columns:
        if normalize_text(col) == target_norm:
            return col

    # fallback: contains match
    candidates = [col for col in columns if target_norm in normalize_text(col)]
    if len(candidates) == 1:
        return candidates[0]

    # fallback: reverse contains match
    candidates = [col for col in columns if normalize_text(col) in target_norm]
    if len(candidates) == 1:
        return candidates[0]

    return None

def load_csv(csv_path: Path):
    # first column is miRNA index
    df = pd.read_csv(csv_path, index_col=0)
    return df

def count_significant(df: pd.DataFrame, pathway_col: str, p_min=0.0, p_max=0.05):
    values = pd.to_numeric(df[pathway_col], errors="coerce")
    return ((values > p_min) & (values < p_max)).sum()

# =========================
# MAIN
# =========================

def main():
    results = []

    for item in TARGETS:
        database = item["database"]
        pathway = item["pathway"]

        if database not in DATABASE_TO_PREFIX:
            print(f"[WARNING] Unknown database mapping: {database}")
            continue

        row = {
            "Database": database,
            "Pathway": pathway,
        }

        db_prefix = DATABASE_TO_PREFIX[database]

        for evidence_display, evidence_suffix in EVIDENCE_TO_SUFFIX.items():
            csv_name = f"{db_prefix}_{evidence_suffix}.csv"
            csv_path = BASE_DIR / csv_name

            if not csv_path.exists():
                print(f"[WARNING] Missing file: {csv_path}")
                row[evidence_display] = "FILE_NOT_FOUND"
                continue

            try:
                df = load_csv(csv_path)
            except Exception as e:
                print(f"[WARNING] Could not read {csv_path}: {e}")
                row[evidence_display] = "READ_ERROR"
                continue

            matched_col = find_matching_column(df.columns, pathway)

            if matched_col is None:
                print(f"[WARNING] Pathway not found in {csv_name}: {pathway}")
                row[evidence_display] = "PATHWAY_NOT_FOUND"
                continue

            count = count_significant(df, matched_col, P_MIN, P_MAX)
            row[evidence_display] = int(count)

            print(
                f"[OK] {database} | {pathway} | {evidence_display} "
                f"-> file={csv_name} | column={matched_col} | count={count}"
            )

        results.append(row)

    out_df = pd.DataFrame(results)

    ordered_cols = [
        "Database",
        "Pathway",
        "predicted-intersection",
        "predicted-union",
        "weak experimental evidence",
        "strong experimental evidence",
        "any experimental evidence",
    ]
    out_df = out_df[ordered_cols]

    out_df.to_csv(OUTPUT_FILE, index=False)
    print(f"\nSaved result table to: {OUTPUT_FILE}")
    print("\nResult preview:")
    print(out_df.to_string(index=False))


if __name__ == "__main__":
    main()