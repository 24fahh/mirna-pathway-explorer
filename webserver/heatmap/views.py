from django.shortcuts import render
from django.http import JsonResponse
import os
import math
import pandas as pd
from django.conf import settings


DATASETS = ["GO_BP", "GO_CC", "GO_MF", "KEGG", "REACTOME", "WIKIPATHWAYS"]

def heatmap_page(request):
    metric_options = [
        ("pred_intersection", "Prediction intersection"),
        ("pred_union", "Prediction union"),
        ("strong", "Validated (strong)"),
        ("any", "Validated (all)"),
    ]

    return render(
        request,
        "heatmap_page.html",
        {
            "databases": DATASETS,
            "metrics": metric_options,
        },
    )


# folder that contains the CSVs (adjust later)
PVAL_DIR = os.path.join(settings.BASE_DIR, "miRPathDB_working_directory/miRPathDB/final_results/p_value_matrices")

# metric key -> filename suffix
CSV_BY_METRIC = {
    "pred_intersection": "prediction_intersection",
    "pred_union": "prediction_union",
    "strong": "validated_miRTarBase_strong",  # if you have these
    "any": "validated_miRTarBase_all",        # if you have these
}

def heatmap_api(request):

    dataset = request.GET.get("dataset", "GO_BP")
    metric_key = request.GET.get("metric", "pred_intersection")
    suffix = CSV_BY_METRIC.get(metric_key, CSV_BY_METRIC["pred_intersection"])

    csv_path = os.path.join(PVAL_DIR, f"{dataset}_{suffix}.csv")

    if not os.path.exists(csv_path):
        return JsonResponse({"data": [], "error": f"Missing file: {os.path.basename(csv_path)}"})

    # This works even though the header row has no “first empty cell”
    df = pd.read_csv(csv_path, index_col=0)

    # show only “significant-ish” rows/cols (like the screenshot behavior)
    p_cut = 0.05
    sig_rows = df.index[(df.min(axis=1) < p_cut)]
    sig_cols = df.columns[(df.min(axis=0) < p_cut)]
    df = df.loc[sig_rows, sig_cols]

    # convert p -> score = -log10(p); p<=0 becomes None
    def p_to_score(p):
        try:
            p = float(p)
        except Exception:
            return None
        if p <= 0: 
            return None
        return -math.log10(p)

    data = []
    for mirna_id, row in df.iterrows():
        for pathway_name, pval in row.items():
            score = p_to_score(pval)
            if score is None:
                continue
            data.append({"miRNA": mirna_id, "pathway": pathway_name, "score": score})

    return JsonResponse({"data": data})

