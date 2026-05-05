import json
import re
from pathlib import Path

from django.conf import settings
from django.http import JsonResponse, Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.views.generic import TemplateView

from functools import lru_cache

from .export import export_data
# -------------------------------------------------------------------
# helper functions
# -------------------------------------------------------------------

def _extract_pathway_name(reference_value):
    if not reference_value:
        return None

    try:
        ref = json.loads(reference_value)
        return ref.get("name")
    except Exception:
        return None


def _file_database_from_stem(stem):
    m = re.match(r"(.+)_\d+$", stem)
    return m.group(1) if m else stem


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

        if v is None or v == "":
            return (1, 0, "")

        if isinstance(v, (int, float)):
            return (0, 0, float(v))

        if isinstance(v, str):
            try:
                return (0, 0, float(v))
            except ValueError:
                return (0, 1, v.lower())

        return (0, 1, str(v).lower())

    return sorted(rows, key=keyfn, reverse=reverse)


@lru_cache(maxsize=32)
def _build_pathway_index(species):
    base = Path(settings.FINAL_RESULTS_DIR) / "significant_mirnas" / species
    index = {}

    if not base.exists():
        return index

    for fp in base.glob("*.json"):
        try:
            payload = json.loads(fp.read_text())
            if not payload:
                continue

            first = payload[0]
            file_database = _file_database_from_stem(fp.stem)
            ref_name = _extract_pathway_name(first.get("reference"))

            if file_database and ref_name:
                index[(file_database, ref_name)] = fp.stem

        except Exception:
            continue

    return index


def _find_pathway_file_key(species, database, pathway_name):
    index = _build_pathway_index(species)
    return index.get((database, pathway_name))


# -------------------------------------------------------------------
# resolver
# -------------------------------------------------------------------

def resolve_pathway(request):
    species = request.GET.get("species", "hsa")
    database = request.GET.get("database")
    pathway_name = request.GET.get("name")

    if not database or not pathway_name:
        raise Http404("Missing pathway resolver parameters")

    key = _find_pathway_file_key(species, database, pathway_name)

    if not key:
        raise Http404("Pathway file not found")

    url = reverse("database:pathway_detail", kwargs={"pathway": key})
    return redirect(f"{url}?species={species}")


# -------------------------------------------------------------------
# detail view
# -------------------------------------------------------------------

class PathwayDetailView(TemplateView):
    template_name = "pathway_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)

        pathway = kwargs.get("pathway")
        species = self.request.GET.get("species", "hsa")

        base = Path(settings.FINAL_RESULTS_DIR) / "significant_mirnas" / species
        fp = base / f"{pathway}.json"

        pathway_name = pathway

        if fp.exists():
            try:
                payload = json.loads(fp.read_text())
                if payload:
                    extracted_name = _extract_pathway_name(payload[0].get("reference"))
                    if extracted_name:
                        pathway_name = extracted_name
            except Exception:
                pass

        ctx["pathway_file"] = pathway
        ctx["pathway_name"] = pathway_name
        ctx["species"] = species

        return ctx


# -------------------------------------------------------------------
# api
# -------------------------------------------------------------------

def pathway_mirnas_api(request, pathway):
    species = request.GET.get("species", "hsa")
    draw, start, length, search_value = _get_datatables_paging(request)

    base = Path(settings.FINAL_RESULTS_DIR) / "significant_mirnas" / species
    fp = base / f"{pathway}.json"

    if not fp.exists():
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
            "mirna": r.get("mirna"),
            "database": r.get("database"),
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
        "0": "mirna",
        "1": "database",
        "2": "evidence",
        "3": "hits",
        "4": "expected_hits",
        "5": "p_value",
        "6": "targets",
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

# -------------------------------------------------------------------
# export    
# -------------------------------------------------------------------
def pathway_mirnas_export(request, pathway):
    species = request.GET.get("species", "hsa")

    base = Path(settings.FINAL_RESULTS_DIR) / "significant_mirnas" / species
    fp = base / f"{pathway}.json"

    if not fp.exists():
        raise Http404("Pathway file not found")

    payload = json.loads(fp.read_text())

    export_data_list = []
    for r in payload:
        export_data_list.append({
            "mirna": r.get("mirna"),
            "database": r.get("database"),
            "evidence": r.get("evidence"),
            "hits": r.get("hits"),
            "expected_hits": r.get("expected-hits"),
            "p_value": r.get("p-value"),
            "targets": r.get("targets"),
        })

    headers = [
        ["mirna", "miRNA"],
        ["database", "Database"],
        ["evidence", "Evidence"],
        ["hits", "Hits"],
        ["expected_hits", "Expected Hits"],
        ["p_value", "P-Value"],
        ["targets", "Targets"],
    ]

    return export_data(request, export_data_list, headers, filename=f"{pathway}_mirnas")