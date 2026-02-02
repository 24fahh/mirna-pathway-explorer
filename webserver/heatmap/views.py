from django.shortcuts import render
from django.http import JsonResponse
import os
import math
import pandas as pd
from django.conf import settings
import time

#directorey where p-value CSVs are stored
PVAL_DIR = settings.PVAL_DIR

#caching for heatmap data to avoid reloading large CSVs repeatedly
_HEATMAP_CACHE = {}
_HEATMAP_TTL = 12 * 60 * 60  # 12 hours

def _cache_get(key):
    item = _HEATMAP_CACHE.get(key)
    if not item:
        return None
    ts, val = item
    if (time.time() - ts) > _HEATMAP_TTL:
        _HEATMAP_CACHE.pop(key, None)
        return None
    return val
t0=time.time()
def _cache_set(key, val):
    _HEATMAP_CACHE[key] = (time.time(), val)
# Optional: nicer labels for known suffixes (NOT required for functionality)
KNOWN_SUFFIX_LABELS = {
    "prediction_intersection": "Prediction intersection",
    "prediction_union": "Prediction union",
    "validated_miRTarBase_strong": "Validated (strong)",
    "validated_miRTarBase_all": "Validated (all)",
}

def _suffix_to_label(suffix: str) -> str:
    return KNOWN_SUFFIX_LABELS.get(suffix, suffix.replace("_", " ").strip().title())

def _path_priority(path: str) -> int:
    """
    Lower = better priority when the same file exists multiple times.
    Priority order:
      0 = root of PVAL_DIR
      1 = hsa
      2 = mmu
      3 = anything else
    """
    rel = os.path.relpath(path, PVAL_DIR)
    parts = rel.split(os.sep)

    if len(parts) == 1:
        return 0
    if parts[0] == "hsa":
        return 1
    if parts[0] == "mmu":
        return 2
    return 3

def _index_csvs():
    found = {}
    datasets = set()
    suffixes = set()

    if not PVAL_DIR or not os.path.isdir(PVAL_DIR):
        return [], [], {}

    for root, _, files in os.walk(PVAL_DIR):
        for fn in files:
            if not fn.endswith(".csv"):
                continue

            base = fn[:-4]  # remove .csv
            parts = base.split("_")
            if len(parts) < 2:
                continue

            # suffix is always one of these patterns, so detect from the end
            known_suffixes = (
                "prediction_intersection",
                "prediction_union",
                "validated_miRTarBase_strong",
                "validated_miRTarBase_all",
            )

            dataset = None
            suffix = None
            for sfx in known_suffixes:
                if base.endswith("_" + sfx):
                    suffix = sfx
                    dataset = base[: -(len(sfx) + 1)]  # remove "_suffix"
                    break

            if not dataset or not suffix:
                # skip unknown naming patterns (future-proof)
                continue

            datasets.add(dataset)
            suffixes.add(suffix)

            full_path = os.path.join(root, fn)
            found.setdefault((dataset, suffix), []).append(full_path)

    best = {}
    for key, paths in found.items():
        best[key] = sorted(paths, key=_path_priority)[0]

    return sorted(datasets), sorted(suffixes), best



def heatmap_page(request):
    datasets, suffixes, best = _index_csvs()


    # If folder is empty / missing, keep UI usable
    if not datasets:
        datasets = ["GO_BP", "GO_CC", "GO_MF", "KEGG", "REACTOME", "WIKIPATHWAYS"]
    if not suffixes:
        suffixes = ["prediction_intersection", "prediction_union", "validated_miRTarBase_strong", "validated_miRTarBase_all"]

    metric_options = [(suf, _suffix_to_label(suf)) for suf in suffixes]

    return render(request, "heatmap_page.html", {
        "databases": datasets,
        "metrics": metric_options,
    })

def heatmap_api(request):
    dataset = request.GET.get("dataset", "")
    metric = request.GET.get("metric", "")  # here metric == suffix (dynamic)

    datasets, suffixes, best = _index_csvs()

    if request.GET.get("debug") == "1":
        return JsonResponse({
            "PVAL_DIR": str(PVAL_DIR),
            "exists": os.path.isdir(PVAL_DIR),
            "listdir_top": sorted(os.listdir(PVAL_DIR))[:50] if os.path.isdir(PVAL_DIR) else [],
            "datasets_found": datasets[:50],
            "suffixes_found": suffixes[:50],
            "some_keys_found": [
                {"dataset": k[0], "suffix": k[1], "path": v}
                for k, v in list(best.items())[:30]
            ],
    })


    if not dataset:
        dataset = datasets[0] if datasets else "GO_BP"
    if not metric:
        metric = suffixes[0] if suffixes else "prediction_intersection"

    csv_path = best.get((dataset, metric))
    if not csv_path or not os.path.exists(csv_path):
        return JsonResponse({
            "data": [],
            "error": f"Missing file for dataset={dataset}, metric={metric}"
        })

    df = pd.read_csv(csv_path, index_col=0)

    cache_key = request.get_full_path()  # includes dataset+metric
    cached = _cache_get(cache_key)
    if cached is not None:
        resp = HttpResponse(cached["body"], content_type="application/json")
        resp["Content-Encoding"] = "gzip"
        resp["X-Cache"] = "HIT"
        resp["X-Time"] = "0"
        return resp


    # show only “significant-ish” rows/cols
    p_cut = 0.05
    sig_rows = df.index[(df.min(axis=1) < p_cut)]
    sig_cols = df.columns[(df.min(axis=0) < p_cut)]
    df = df.loc[sig_rows, sig_cols]

    # prevent huge plots
    MAX_ROWS, MAX_COLS = 80, 80
    df = df.iloc[:MAX_ROWS, :MAX_COLS]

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
    
    
    payload = json.dumps({"data": data}, separators=(",", ":")).encode("utf-8")
    gz = gzip.compress(payload, compresslevel=6)

    _cache_set(cache_key, {"body": gz})

    resp = HttpResponse(gz, content_type="application/json")
    resp["Content-Encoding"] = "gzip"
    resp["X-Cache"] = "MISS"
    resp["X-Time"] = f"{time.time()-t0:.2f}"
    return resp
    
    _cache_set(cache_key, data)
    return JsonResponse({"data": data})



####caching check functions (for testing)####
import time, json, gzip
from django.http import HttpResponse, JsonResponse

_HEATMAP_CACHE = {}
_TTL = 12 * 60 * 60

def _cache_get(key):
    item = _HEATMAP_CACHE.get(key)
    if not item:
        return None
    ts, val = item
    if (time.time() - ts) > _TTL:
        _HEATMAP_CACHE.pop(key, None)
        return None
    return val

def _cache_set(key, val):
    _HEATMAP_CACHE[key] = (time.time(), val)