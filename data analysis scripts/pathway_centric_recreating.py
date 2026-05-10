#!/usr/bin/env python3

from pathlib import Path
import pandas as pd
import re

import os
print("RUNNING SCRIPT:", os.path.abspath(__file__))
# =========================
# SETTINGS
# =========================

BASE_DIR = Path("/volumes/XXIV/mirpathdb2/mirpathdb_v2/p_value_matrices/hsa")
print("BASE_DIR RAW:", repr(str(BASE_DIR)))

P_MIN = 0.0
P_MAX = 0.05

OUTPUT_COUNTS = "pathway_centric_vegf_counts.csv"
OUTPUT_MIRNAS_WIDE = "pathway_centric_vegf_mirnas_wide.csv"
OUTPUT_MIRNAS_LONG = "pathway_centric_vegf_mirnas_long.csv"

# only the pathways you want
TARGETS = [
    {"group": "GO_BP", "label": "Sprouting angiogenesis (GO:0002040)", "name": "Sprouting angiogenesis", "id": "GO:0002040"},
    {"group": "GO_BP", "label": "Positive regulation of sprouting angiogenesis (GO:1903672)", "name": "Positive regulation of sprouting angiogenesis", "id": "GO:1903672"},
    {"group": "GO_BP", "label": "Cell migration involved in sprouting angiogenesis (GO:0002042)", "name": "Cell migration involved in sprouting angiogenesis", "id": "GO:0002042"},
    {"group": "GO_BP", "label": "Regulation of cell migration involved in sprouting angiogenesis (GO:0090049)", "name": "Regulation of cell migration involved in sprouting angiogenesis", "id": "GO:0090049"},
    {"group": "GO_BP", "label": "Angiogenesis involved in wound healing (GO:0060055)", "name": "Angiogenesis involved in wound healing", "id": "GO:0060055"},
    {"group": "GO_BP", "label": "Blood vessel endothelial cell proliferation involved in sprouting angiogenesis (GO:0002043)", "name": "Blood vessel endothelial cell proliferation involved in sprouting angiogenesis", "id": "GO:0002043"},
    {"group": "GO_BP", "label": "Regulation of sprouting angiogenesis (GO:1903670)", "name": "Regulation of sprouting angiogenesis", "id": "GO:1903670"},
    {"group": "GO_BP", "label": "Positive regulation of endothelial cell chemotaxis by VEGF-activated vascular endothelial growth factor receptor signaling pathway (GO:0038033)", "name": "Positive regulation of endothelial cell chemotaxis by VEGF-activated vascular endothelial growth factor receptor signaling pathway", "id": "GO:0038033"},
    {"group": "GO_BP", "label": "Angiogenesis (GO:0001525)", "name": "Angiogenesis", "id": "GO:0001525"},

    {"group": "WIKIPATHWAYS", "label": "VEGFA-VEGFR2 Signaling Pathway (WikiPathways: WP3888)", "name": "VEGFA-VEGFR2 Signaling Pathway", "id": "WP3888"},
    {"group": "KEGG", "label": "VEGF Signaling Pathway (KEGG: hsa04370)", "name": "VEGF Signaling Pathway", "id": "hsa04370"},
    {"group": "REACTOME", "label": "Signaling by VEGF (Reactome: R-HSA-194138)", "name": "Signaling by VEGF", "id": "R-HSA-194138"},
    {"group": "REACTOME", "label": "VEGF binds to VEGFR leading to receptor dimerization (Reactome: R-HSA-195399)", "name": "VEGF binds to VEGFR leading to receptor dimerization", "id": "R-HSA-195399"},
    {"group": "REACTOME", "label": "VEGFR2 mediated cell proliferation (Reactome: R-HSA-5218921)", "name": "VEGFR2 mediated cell proliferation", "id": "R-HSA-5218921"},
    {"group": "REACTOME", "label": "VEGFA-VEGFR2 Pathway (Reactome: R-HSA-4420097)", "name": "VEGFA-VEGFR2 Pathway", "id": "R-HSA-4420097"},
    {"group": "REACTOME", "label": "VEGF ligand-receptor interactions (Reactome: R-HSA-194313)", "name": "VEGF ligand-receptor interactions", "id": "R-HSA-194313"},
    



    {"group": "KEGG", "label": "Apoptosis (KEGG: hsa04210)", "name": "Apoptosis", "id": "hsa04210"},
    {"group": "GO_BP", "label": "Programmed cell death (GO:0012501)", "name": "Programmed cell death", "id": "GO:0012501"},
    {"group": "GO_BP", "label": "Apoptotic process (GO:0006915)", "name": "Apoptotic process", "id": "GO:0006915"},
    {"group": "REACTOME", "label": "Programmed Cell Death (Reactome: R-HSA-5357801)", "name": "Programmed Cell Death", "id": "R-HSA-5357801"},

    {"group": "GO_BP", "label": "Protein ubiquitination (GO:0016567)", "name": "Protein ubiquitination", "id": "GO:0016567"},
    {"group": "GO_BP", "label": "Cell death (GO:0008219)", "name": "Cell death", "id": "GO:0008219"},
    {"group": "GO_BP", "label": "Regulation of cell death (GO:0010941)", "name": "Regulation of cell death", "id": "GO:0010941"},
    {"group": "GO_BP", "label": "Positive regulation of cell death (GO:0010942)", "name": "Positive regulation of cell death", "id": "GO:0010942"},
    {"group": "GO_BP", "label": "Regulation of programmed cell death (GO:0043067)", "name": "Regulation of programmed cell death", "id": "GO:0043067"},
    {"group": "GO_BP", "label": "Positive regulation of programmed cell death (GO:0043068)", "name": "Positive regulation of programmed cell death", "id": "GO:0043068"},

    {"group": "GO_MF", "label": "Ubiquitin-protein transferase activity (GO:0004842)", "name": "Ubiquitin-protein transferase activity", "id": "GO:0004842"},
    {"group": "GO_MF", "label": "Ubiquitin-like protein transferase activity (GO:0019787)", "name": "Ubiquitin-like protein transferase activity", "id": "GO:0019787"},
    {"group": "GO_BP", "label": "Ubiquitin-dependent protein catabolic process (GO:0006511)", "name": "Ubiquitin-dependent protein catabolic process", "id": "GO:0006511"},
    {"group": "GO_MF", "label": "Ubiquitin protein ligase activity (GO:0061630)", "name": "Ubiquitin protein ligase activity", "id": "GO:0061630"},
    {"group": "GO_BP", "label": "Protein polyubiquitination (GO:0000209)", "name": "Protein polyubiquitination", "id": "GO:0000209"},
    {"group": "GO_BP", "label": "Proteasome-mediated ubiquitin-dependent protein catabolic process (GO:0043161)", "name": "Proteasome-mediated ubiquitin-dependent protein catabolic process", "id": "GO:0043161"},

    {"group": "KEGG", "label": "Cytokine-cytokine receptor interaction (KEGG: hsa04060)", "name": "Cytokine-cytokine receptor interaction", "id": "hsa04060"},
    {"group": "GO_BP", "label": "Immune response (GO:0006955)", "name": "Immune response", "id": "GO:0006955"},
    {"group": "GO_BP", "label": "Inflammatory response (GO:0006954)", "name": "Inflammatory response", "id": "GO:0006954"},
    {"group": "GO_BP", "label": "Cytokine-mediated signaling pathway (GO:0019221)", "name": "Cytokine-mediated signaling pathway", "id": "GO:0019221"},
    {"group": "REACTOME", "label": "Interleukin-1 signaling (Reactome: R-HSA-9020702)", "name": "Interleukin-1 signaling", "id": "R-HSA-9020702"},
    {"group": "WIKIPATHWAYS", "label": "Structural Pathway of Interleukin 1 (IL-1) (WikiPathways: WP2637)", "name": "Structural Pathway of Interleukin 1 (IL-1)", "id": "WP2637"},
    {"group": "REACTOME", "label": "Interleukin-4 and Interleukin-13 signaling (Reactome: R-HSA-6785807)", "name": "Interleukin-4 and Interleukin-13 signaling", "id": "R-HSA-6785807"},
    {"group": "REACTOME", "label": "TNF signaling (Reactome: R-HSA-75893)", "name": "TNF signaling", "id": "R-HSA-75893"},

    {"group": "GO_BP", "label": "Collagen fibril organization (GO:0030199)", "name": "Collagen fibril organization", "id": "GO:0030199"},
    {"group": "GO_BP", "label": "Smooth muscle cell proliferation (GO:0048659)", "name": "Smooth muscle cell proliferation", "id": "GO:0048659"},
    {"group": "GO_BP", "label": "Positive regulation of smooth muscle cell proliferation (GO:0048661)", "name": "Positive regulation of smooth muscle cell proliferation", "id": "GO:0048661"},
]

# file naming in your new dataset
EVIDENCE_FILES = {
    "predicted-intersection": "{group}_prediction_intersection.csv",
    "predicted-union": "{group}_prediction_union.csv",
    "strong experimental evidence": "{group}_validated_miRTarBase_strong.csv",
    "any experimental evidence": "{group}_validated_miRTarBase_all.csv",
}

# =========================
# HELPERS
# =========================

def normalize_text(s: str) -> str:
    s = str(s).strip().lower()
    s = s.replace("–", "-")
    s = s.replace("—", "-")
    s = s.replace("&", "and")
    s = re.sub(r"[_]+", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s

def find_matching_column(columns, pathway_name, pathway_id):
    cols = list(columns)
    name_norm = normalize_text(pathway_name)
    id_norm = str(pathway_id).strip().lower()

    # 1) exact ID match
    exact_id = [
        col for col in cols
        if str(col).strip().lower() == id_norm
    ]
    if len(exact_id) == 1:
        return exact_id[0]
    if len(exact_id) > 1:
        print(f"[WARNING] Multiple exact ID matches for {pathway_name} ({pathway_id}):")
        for c in exact_id[:10]:
            print("   -", c)
        return None

    # 2) exact normalized full-name match
    exact_name = [
        col for col in cols
        if normalize_text(col) == name_norm
    ]
    if len(exact_name) == 1:
        return exact_name[0]
    if len(exact_name) > 1:
        print(f"[WARNING] Multiple exact name matches for {pathway_name} ({pathway_id}):")
        for c in exact_name[:10]:
            print("   -", c)
        return None

    # 3) exact ID contained in structured header like:
    #    "Angiogenesis (GO:0001525)"
    id_hits = [
        col for col in cols
        if id_norm in str(col).strip().lower()
    ]
    if len(id_hits) == 1:
        return id_hits[0]
    if len(id_hits) > 1:
        print(f"[WARNING] Multiple ID-containing matches for {pathway_name} ({pathway_id}):")
        for c in id_hits[:10]:
            print("   -", c)
        return None

    print(f"[PATHWAY NOT FOUND] {pathway_name} ({pathway_id})")
    return None

def read_matrix(csv_path: Path) -> pd.DataFrame:
    return pd.read_csv(csv_path, index_col=0)

def significant_mirnas(df: pd.DataFrame, pathway_col: str):
    vals = pd.to_numeric(df[pathway_col], errors="coerce")
    mask = (vals > P_MIN) & (vals < P_MAX)
    return list(df.index[mask])

# =========================
# MAIN
# =========================

def main():
    counts_rows = []
    mirna_rows_long = []
    mirna_rows_wide = []

    for target in TARGETS:
        row_counts = {
            "Group": target["group"],
            "Pathway": target["label"],
        }
        row_mirnas_wide = {
            "Group": target["group"],
            "Pathway": target["label"],
        }

        print(f"\n=== {target['label']} ===")

        for evidence, pattern in EVIDENCE_FILES.items():
            csv_path = BASE_DIR / pattern.format(group=target["group"])
            print("Trying file:", csv_path)

            if not csv_path.exists():
                print(f"[MISSING FILE] {csv_path.name}")
                row_counts[evidence] = "FILE_NOT_FOUND"
                row_mirnas_wide[evidence] = "FILE_NOT_FOUND"
                mirna_rows_long.append({
                    "Group": target["group"],
                    "Pathway": target["label"],
                    "Evidence": evidence,
                    "Matched column": "",
                    "Count": "",
                    "miRNAs": "FILE_NOT_FOUND",
                })
                continue

            df = read_matrix(csv_path)
            matched_col = find_matching_column(df.columns, target["name"], target["id"])

            if matched_col is None:
                print(f"[PATHWAY NOT FOUND] {target['label']} in {csv_path.name}")
                row_counts[evidence] = "PATHWAY_NOT_FOUND"
                row_mirnas_wide[evidence] = "PATHWAY_NOT_FOUND"
                mirna_rows_long.append({
                    "Group": target["group"],
                    "Pathway": target["label"],
                    "Evidence": evidence,
                    "Matched column": "",
                    "Count": "",
                    "miRNAs": "PATHWAY_NOT_FOUND",
                })
                continue

            mirnas = significant_mirnas(df, matched_col)
            count = len(mirnas)
            mirna_text = "; ".join(mirnas)

            print(f"[OK] {evidence} | file={csv_path.name} | column={matched_col} | count={count}")

            row_counts[evidence] = count
            row_mirnas_wide[evidence] = mirna_text

            mirna_rows_long.append({
                "Group": target["group"],
                "Pathway": target["label"],
                "Evidence": evidence,
                "Matched column": matched_col,
                "Count": count,
                "miRNAs": mirna_text,
            })

        counts_rows.append(row_counts)
        mirna_rows_wide.append(row_mirnas_wide)

    counts_df = pd.DataFrame(counts_rows)
    mirnas_wide_df = pd.DataFrame(mirna_rows_wide)
    mirnas_long_df = pd.DataFrame(mirna_rows_long)

    counts_cols = [
        "Group",
        "Pathway",
        "predicted-intersection",
        "predicted-union",
        "strong experimental evidence",
        "any experimental evidence",
    ]
    mirna_cols = [
        "Group",
        "Pathway",
        "predicted-intersection",
        "predicted-union",
        "strong experimental evidence",
        "any experimental evidence",
    ]

    counts_df = counts_df[counts_cols]
    mirnas_wide_df = mirnas_wide_df[mirna_cols]

    counts_df.to_csv(OUTPUT_COUNTS, index=False)
    mirnas_wide_df.to_csv(OUTPUT_MIRNAS_WIDE, index=False)
    mirnas_long_df.to_csv(OUTPUT_MIRNAS_LONG, index=False)

    print("\nSaved:")
    print(" -", OUTPUT_COUNTS)
    print(" -", OUTPUT_MIRNAS_WIDE)
    print(" -", OUTPUT_MIRNAS_LONG)

    print("\nCounts preview:")
    print(counts_df.to_string(index=False))


if __name__ == "__main__":
    main()