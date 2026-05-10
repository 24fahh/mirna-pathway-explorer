#!/usr/bin/env python3

from pathlib import Path
import pandas as pd
import re

# =========================
# SETTINGS
# =========================

BASE_DIR = Path("/volumes/XXIV/mirpathdb2/mirpathdb_v2/p_value_matrices/hsa")
MIRNA_LIST_FILE = Path("/volumes/XXIV/mirpathdb2/mirpathdb_v2/pathway_centric_vegf_mirnas_long.csv")
OUTPUT_DIR = Path("/volumes/XXIV/mirpathdb2/mirpathdb_v2/mirna_centric_from_vegf_lists")

P_MIN = 0.0
P_MAX = 0.05

EVIDENCE_MAP = {
    "prediction_intersection": "predicted-intersection",
    "prediction_union": "predicted-union",
    "strong": "strong experimental evidence",
    "all": "any experimental evidence",
}

OUTPUT_DIR.mkdir(exist_ok=True)

# =========================
# HELPERS
# =========================

def get_evidence_type(filename):
    for key, label in EVIDENCE_MAP.items():
        if filename.name.endswith(f"_{key}.csv"):
            return label
    return None

def count_per_mirna(df):
    df_numeric = df.apply(pd.to_numeric, errors="coerce")
    mask = (df_numeric > P_MIN) & (df_numeric < P_MAX)
    return mask.sum(axis=1)

def parse_mirna_cell(cell):
    if pd.isna(cell):
        return []
    text = str(cell).strip()
    if not text or text in {"FILE_NOT_FOUND", "PATHWAY_NOT_FOUND"}:
        return []
    return [x.strip() for x in text.split(";") if x.strip()]

def slugify(text):
    text = str(text)
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s/]+", "_", text.strip())
    return text[:120]

def build_mirna_centric_table(target_mirnas, base_dir):
    results = {
        mirna: {e: 0 for e in EVIDENCE_MAP.values()}
        for mirna in target_mirnas
    }

    for csv_path in sorted(base_dir.glob("*.csv")):
        evidence = get_evidence_type(csv_path)
        if evidence is None:
            continue

        print(f"[PROCESSING] {csv_path.name}")

        df = pd.read_csv(csv_path, index_col=0)

        present = df.index.intersection(target_mirnas)
        if len(present) == 0:
            continue

        df = df.loc[present]
        counts = count_per_mirna(df)

        for mirna, count in counts.items():
            results[mirna][evidence] += int(count)

    out_df = pd.DataFrame.from_dict(results, orient="index")
    ordered_cols = [
        "predicted-intersection",
        "predicted-union",
        "strong experimental evidence",
        "any experimental evidence",
    ]
    out_df = out_df[ordered_cols]
    out_df.index.name = "miRNA"
    out_df = out_df.sort_index()
    return out_df

# =========================
# MAIN
# =========================

def main():
    mirna_df = pd.read_csv(MIRNA_LIST_FILE)

    required_cols = {"Pathway", "miRNAs"}
    missing = required_cols - set(mirna_df.columns)
    if missing:
        raise ValueError(f"Missing required columns in {MIRNA_LIST_FILE}: {missing}")

    pathway_to_mirnas = {}

    for _, row in mirna_df.iterrows():
        pathway = row["Pathway"]
        mirnas = parse_mirna_cell(row["miRNAs"])

        if pathway not in pathway_to_mirnas:
            pathway_to_mirnas[pathway] = set()

        pathway_to_mirnas[pathway].update(mirnas)

    # 1) combined table for all pathways together
    all_mirnas = sorted(set().union(*pathway_to_mirnas.values())) if pathway_to_mirnas else []
    combined_df = build_mirna_centric_table(all_mirnas, BASE_DIR)
    combined_file = OUTPUT_DIR / "all_pathways_mirna_centric.csv"
    combined_df.to_csv(combined_file)

    print(f"\n[SAVED] {combined_file}")
    print("\nCombined preview:")
    print(combined_df.to_string())

    # 2) one table per pathway
    summary_rows = []

    for pathway, mirna_set in sorted(pathway_to_mirnas.items()):
        mirna_list = sorted(mirna_set)

        pathway_df = build_mirna_centric_table(mirna_list, BASE_DIR)
        out_file = OUTPUT_DIR / f"{slugify(pathway)}_mirna_centric.csv"
        pathway_df.to_csv(out_file)

        print(f"[SAVED] {out_file}")

        summary_rows.append({
            "Pathway": pathway,
            "miRNA_count": len(mirna_list),
            "output_file": out_file.name,
        })

    summary_df = pd.DataFrame(summary_rows)
    summary_file = OUTPUT_DIR / "pathway_table_index.csv"
    summary_df.to_csv(summary_file, index=False)

    print(f"[SAVED] {summary_file}")


if __name__ == "__main__":
    main()