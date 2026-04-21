import json
from pathlib import Path
from django.conf import settings
from django.http import JsonResponse, Http404
from django.views.generic import TemplateView
from django.shortcuts import redirect
from django.http import HttpResponseBadRequest
from django.urls import reverse
from urllib.parse import urlencode

from .export import export_data
# ------------------------------------------------------------
# URL REDIRECTS (legacy support)
# ------------------------------------------------------------

def legacy_mirna_redirect(request):
    mirna = request.GET.get("mirna")
    organism = request.GET.get("organism")

    if not mirna:
        return HttpResponseBadRequest("Missing mirna parameter")

    url = reverse("database:mirna_detail", kwargs={"name": mirna})

    if organism:
        url += "?" + urlencode({"species": organism})

    return redirect(url)


# ------------------------------------------------------------
# HTML PAGE
# ------------------------------------------------------------

class MirnaDetailView(TemplateView):
    template_name = "mirna_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        ctx["mirna_name"] = kwargs.get("name")
        ctx["species"] = self.request.GET.get("species", "hsa")

        return ctx


# ------------------------------------------------------------
# FILE HELPERS
# ------------------------------------------------------------

def _targets_file(species, mirna):
    fp = Path(settings.FINAL_RESULTS_DIR) / "targets" / species / f"{mirna}.json"
    if not fp.exists():
        raise Http404(f"targets file not found: {fp}")
    return fp


def _pathways_file(species, mirna):
    fp = Path(settings.FINAL_RESULTS_DIR) / "significant_pathways" / species / f"{mirna}.json"
    if not fp.exists():
        return None
    return fp


# ------------------------------------------------------------
# DATATABLES HELPERS
# ------------------------------------------------------------ 
def _get_datatables_paging(request):
    draw = int(request.GET.get("draw", "1"))
    start = int(request.GET.get("start", "0"))
    length = int(request.GET.get("length", "10"))
    search_value = request.GET.get("search[value]", "").strip()
    return draw, start, length, search_value


def _get_datatables_ordering(request, col_map, default):
    order_col = request.GET.get("order[0][column]", "0")
    order_dir = request.GET.get("order[0][dir]", "asc")
    field = col_map.get(order_col, default)
    reverse = (order_dir == "desc")
    return field, reverse


def _safe_sort(rows, field, reverse=False):
    def keyfn(x):
        v = x.get(field)

        # Always push None/empty to the end
        if v is None or v == "":
            return (1, 0, "")

        # If it's already numeric, sort numerically
        if isinstance(v, (int, float)):
            return (0, 0, float(v))

        # Try to coerce numeric strings ("0.03", "17.2709")
        if isinstance(v, str):
            try:
                return (0, 0, float(v))
            except ValueError:
                return (0, 1, v.lower())

        # Fallback: string comparison for any other type
        return (0, 1, str(v).lower())

    return sorted(rows, key=keyfn, reverse=reverse)


# ------------------------------------------------------------
# TARGETS API
# ------------------------------------------------------------

def mirna_targets_api(request, name):
    """
    miRNA detail - Targets table (target + evidence)
    Reads ONE file: targets/<species>/<name>.json
    """
    species = request.GET.get("species", "hsa")
    fp = _targets_file(species, name)

    draw, start, length, search_value = _get_datatables_paging(request)

    try:
        with fp.open("r", encoding="utf-8") as f:
            payload = json.load(f)
    except Exception:
        raise Http404(f"could not read targets json: {fp}")

    if isinstance(payload, dict):
        payload = payload.get("data", []) if "data" in payload else []

    if not isinstance(payload, list):
        payload = []

    rows = []
    for item in payload:
        if not isinstance(item, dict):
            continue

        target = item.get("target")
        if not target:
            continue

        rows.append({
            "target": target,
            "evidence": ",".join(
                k for k in [
                    "miRTarBase_strong",
                    "miRTarBase_all",
                    "union",
                    "intersection"
                ] if item.get(k)
            )
        })

    if search_value:
        sv = search_value.lower()
        rows = [
            r for r in rows
            if sv in (r.get("target") or "").lower()
            or sv in (r.get("evidence") or "").lower()
        ]

    col_map = {
        "0": "target",
        "1": "evidence",
    }
    order_field, reverse = _get_datatables_ordering(request, col_map, default="target")
    rows = _safe_sort(rows, order_field, reverse=reverse)

    records_total = len(payload)
    records_filtered = len(rows)
    data = rows[start:start + length]

    return JsonResponse({
        "draw": draw,
        "recordsTotal": records_total,
        "recordsFiltered": records_filtered,
        "data": data,
    })


# ------------------------------------------------------------
# SIGNIFICANT PATHWAYS API
# ------------------------------------------------------------

def mirna_significant_pathways_api(request, name):
    species = request.GET.get("species", "hsa")
    fp = _pathways_file(species, name)

    draw, start, length, search_value = _get_datatables_paging(request)

    if not fp:
        return JsonResponse({
            "draw": draw,
            "recordsTotal": 0,
            "recordsFiltered": 0,
            "data": []
        })

    payload = json.loads(fp.read_text())

    rows = []
    for r in payload:
        rows.append({
            "database": r.get("database"),
            "pathway": r.get("pathway"),
            "pathway_id": r.get("reference"),
            "evidence": r.get("evidence"),
            "hits": r.get("hits"),
            "expected_hits": r.get("expected-hits"),
            "p_value": r.get("p-value"),
            "targets": r.get("targets"),
        })

    records_total = len(rows)

    if search_value:
        q = search_value.lower()

        def matches(row):
            for v in row.values():
                if v is not None and q in str(v).lower():
                    return True
            return False

        rows = [row for row in rows if matches(row)]

    records_filtered = len(rows)

    col_map = {
        "0": "database",
        "1": "pathway",
        "2": "pathway_id",
        "3": "evidence",
        "4": "hits",
        "5": "expected_hits",
        "6": "p_value",
        "7": "targets",
    }

    order_field, reverse = _get_datatables_ordering(
        request,
        col_map=col_map,
        default="p_value"
    )

    rows = _safe_sort(rows, order_field, reverse=reverse)

    if length != -1:
        rows = rows[start:start + length]

    return JsonResponse({
        "draw": draw,
        "recordsTotal": records_total,
        "recordsFiltered": records_filtered,
        "data": rows
    })

# ------------------------------------------------------------
#export 
#------------------------------------------------------------
def mirna_targets_export(request, name):
    species = request.GET.get("species", "hsa")
    fp = _targets_file(species, name)

    try:
        with fp.open("r", encoding="utf-8") as f:
            payload = json.load(f)
    except Exception:
        raise Http404(f"could not read targets json: {fp}")

    if isinstance(payload, dict):
        payload = payload.get("data", []) if "data" in payload else []

    if not isinstance(payload, list):
        payload = []

    export_data_list = []
    for item in payload:
        if not isinstance(item, dict):
            continue

        target = item.get("target")
        if not target:
            continue

        export_data_list.append({
            "target": target,
            "evidence": ",".join(
                k for k in [
                    "miRTarBase_strong",
                    "miRTarBase_all",
                    "union",
                    "intersection"
                ] if item.get(k)
            )
        })

    headers = [
        ["target", "Target"],
        ["evidence", "Evidence"],
    ]

    return export_data(request, export_data_list, headers, filename=f"{name}_targets")

def mirna_pathways_export(request, name):
    species = request.GET.get("species", "hsa")
    fp = _pathways_file(species, name)

    if not fp:
        raise Http404("Pathways file not found")

    payload = json.loads(fp.read_text())

    export_data_list = []
    for r in payload:
        export_data_list.append({
            "database": r.get("database"),
            "pathway": r.get("pathway"),
            #"pathway_id": r.get("reference"),
            "evidence": r.get("evidence"),
            "hits": r.get("hits"),
            "expected_hits": r.get("expected-hits"),
            "p_value": r.get("p-value"),
            "targets": r.get("targets"),
        })

    headers = [
        ["database", "Database"],
        ["pathway", "Pathway"],
        #["pathway_id", "Pathway ID"],
        ["evidence", "Evidence"],
        ["hits", "Hits"],
        ["expected_hits", "Expected Hits"],
        ["p_value", "P-Value"],
        ["targets", "Targets"],
    ]

    return export_data(request, export_data_list, headers, filename=f"{name}_pathways")