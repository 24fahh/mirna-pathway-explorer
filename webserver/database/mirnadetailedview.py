from pathlib import Path
from urllib.parse import urlencode

import anndata as ad
import numpy as np
import pandas as pd
from django.conf import settings
from django.http import JsonResponse, Http404, HttpResponseBadRequest
from django.shortcuts import redirect
from django.urls import reverse
from django.views.generic import TemplateView

from .export import export_data


# ------------------------------------------------------------
# CONSTANTS
# ------------------------------------------------------------

TARGET_HEADERS = [
    ["target", "Target"],
    ["evidence", "Evidence"],
]

PATHWAY_HEADERS = [
    ["database", "Database"],
    ["pathway", "Pathway"],
    ["evidence", "Evidence"],
    ["hits", "Hits"],
    ["expected_hits", "Expected Hits"],
    ["p_value", "P-Value"],
    ["targets", "Targets"],
]

TARGET_ORDER_COLUMNS = {
    "0": "target",
    "1": "evidence",
}

PATHWAY_ORDER_COLUMNS = {
    "0": "database",
    "1": "pathway",
    "2": "pathway_id",
    "3": "evidence",
    "4": "hits",
    "5": "expected_hits",
    "6": "p_value",
    "7": "targets",
}


# ------------------------------------------------------------
# URL REDIRECTS
# ------------------------------------------------------------

def legacy_mirna_redirect(request):
    """Redirect old miRNA URLs to the new miRNA detail page."""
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
    """Render the miRNA detail page."""
    template_name = "mirna_detail.html"

    def get_context_data(self, **kwargs):
        """Add miRNA name and selected species to the template context."""
        ctx = super().get_context_data(**kwargs)
        ctx["mirna_name"] = kwargs.get("name")
        ctx["species"] = _get_species(self.request)
        return ctx


# ------------------------------------------------------------
# FILE HELPERS
# ------------------------------------------------------------

def _get_species(request):
    """Return selected species from request, defaulting to hsa."""
    return request.GET.get("species", "hsa")


def _targets_file(species, mirna):
    """Return the H5AD targets file path or raise 404 if missing."""
    base_dir = getattr(
        settings,
        "TARGETS_DIR",
        Path(settings.FINAL_RESULTS_DIR) / "targets",
    )

    fp = Path(base_dir) / species / f"{mirna}.h5ad"

    if not fp.exists():
        raise Http404(f"targets file not found: {fp}")

    return fp


def _pathways_file(species, mirna):
    """Return the H5AD significant pathways file path or None if missing."""
    base_dir = getattr(
        settings,
        "SIGNIFICANT_PATHWAYS_DIR",
        Path(settings.FINAL_RESULTS_DIR) / "significant_pathways",
    )

    fp = Path(base_dir) / species / f"{mirna}.h5ad"

    if not fp.exists():
        return None

    return fp


def _json_safe(value):
    """Convert numpy/pandas/H5AD values into JSON-safe Python values."""
    if value is None:
        return None

    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")

    if isinstance(value, np.generic):
        return value.item()

    if isinstance(value, np.ndarray):
        return [_json_safe(v) for v in value.tolist()]

    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]

    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}

    try:
        if pd.isna(value):
            return None
    except Exception:
        pass

    return value


def _read_h5ad_payload(fp):
    """
    Read H5AD data and return it as a list of dictionaries.

    Preferred locations:
    1. adata.uns["data"]
    2. adata.uns["records"]
    3. adata.uns["table"]
    4. fallback: adata.obs
    """
    try:
        adata = ad.read_h5ad(str(fp))
    except Exception:
        raise Http404(f"could not read h5ad file: {fp}")

    try:
        payload = None

        for key in ("data", "records", "table"):
            if key in adata.uns:
                payload = adata.uns[key]
                break

        if payload is None:
            payload = adata.obs.reset_index(drop=True).to_dict("records")

    finally:
        if getattr(adata, "file", None) is not None:
            adata.file.close()

    payload = _json_safe(payload)

    if isinstance(payload, dict):
        if isinstance(payload.get("data"), list):
            payload = payload["data"]
        else:
            payload = pd.DataFrame(payload).to_dict("records")

    if not isinstance(payload, list):
        return []

    return [row for row in payload if isinstance(row, dict)]


# ------------------------------------------------------------
# DATATABLES HELPERS
# ------------------------------------------------------------

def _get_datatables_paging(request):
    """Read DataTables pagination and search values from the request."""
    draw = int(request.GET.get("draw", "1"))
    start = int(request.GET.get("start", "0"))
    length = int(request.GET.get("length", "10"))
    search_value = request.GET.get("search[value]", "").strip()

    return draw, start, length, search_value


def _get_export_search_value(request):
    """Read search value used by export buttons."""
    return (
        request.GET.get("search[value]")
        or request.GET.get("search")
        or request.GET.get("q")
        or ""
    ).strip()


def _get_datatables_ordering(request, col_map, default):
    """Read DataTables ordering and map column index to row field."""
    order_col = request.GET.get("order[0][column]", "0")
    order_dir = request.GET.get("order[0][dir]", "asc")

    field = col_map.get(order_col, default)
    reverse = order_dir == "desc"

    return field, reverse


def _safe_sort(rows, field, reverse=False):
    """Sort rows safely, supporting empty values, numbers, and strings."""
    def keyfn(row):
        value = row.get(field)

        if value is None or value == "":
            return (1, 0, "")

        if isinstance(value, (int, float)):
            return (0, 0, float(value))

        if isinstance(value, str):
            try:
                return (0, 0, float(value))
            except ValueError:
                return (0, 1, value.lower())

        return (0, 1, str(value).lower())

    return sorted(rows, key=keyfn, reverse=reverse)


def _filter_rows(rows, search_value):
    """Filter rows by checking if search value appears in any column."""
    if not search_value:
        return rows

    query = search_value.lower()

    return [
        row for row in rows
        if any(
            value is not None and query in str(value).lower()
            for value in row.values()
        )
    ]


def _paginate_rows(rows, start, length):
    """Apply DataTables pagination to rows."""
    if length == -1:
        return rows

    return rows[start:start + length]


def _datatable_response(draw, records_total, records_filtered, rows):
    """Return a standard DataTables JSON response."""
    return JsonResponse({
        "draw": draw,
        "recordsTotal": records_total,
        "recordsFiltered": records_filtered,
        "data": rows,
    })


def _prepare_datatable_rows(request, rows, col_map, default_order):
    """Apply filtering, ordering, and pagination for DataTables APIs."""
    draw, start, length, search_value = _get_datatables_paging(request)

    records_total = len(rows)

    rows = _filter_rows(rows, search_value)
    records_filtered = len(rows)

    order_field, reverse = _get_datatables_ordering(
        request,
        col_map=col_map,
        default=default_order,
    )

    rows = _safe_sort(rows, order_field, reverse=reverse)
    rows = _paginate_rows(rows, start, length)

    return draw, records_total, records_filtered, rows


# ------------------------------------------------------------
# ROW BUILDERS
# ------------------------------------------------------------

def _targets_evidence(item):
    """Build evidence text for a target row."""
    if item.get("evidence"):
        return item.get("evidence")

    evidence_keys = [
        "miRTarBase_strong",
        "miRTarBase_all",
        "union",
        "intersection",
    ]

    return ",".join(key for key in evidence_keys if item.get(key))


def _build_target_rows(payload):
    """Convert raw target payload into frontend/export target rows."""
    rows = []

    for item in payload:
        target = item.get("target")

        if not target:
            continue

        rows.append({
            "target": target,
            "evidence": _targets_evidence(item),
        })

    return rows


def _build_pathway_rows(payload, include_pathway_id=True):
    """Convert raw pathway payload into frontend/export pathway rows."""
    rows = []

    for item in payload:
        row = {
            "database": item.get("database"),
            "pathway": item.get("pathway"),
            "evidence": item.get("evidence"),
            "hits": item.get("hits"),
            "expected_hits": item.get("expected-hits"),
            "p_value": item.get("p-value"),
            "targets": item.get("targets"),
        }

        if include_pathway_id:
            row["pathway_id"] = item.get("reference")

        rows.append(row)

    return rows


# ------------------------------------------------------------
# TARGETS API
# ------------------------------------------------------------

def mirna_targets_api(request, name):
    """Return target rows for the miRNA targets DataTable."""
    species = _get_species(request)
    fp = _targets_file(species, name)

    payload = _read_h5ad_payload(fp)
    rows = _build_target_rows(payload)

    draw, records_total, records_filtered, rows = _prepare_datatable_rows(
        request=request,
        rows=rows,
        col_map=TARGET_ORDER_COLUMNS,
        default_order="target",
    )

    return _datatable_response(draw, records_total, records_filtered, rows)


# ------------------------------------------------------------
# SIGNIFICANT PATHWAYS API
# ------------------------------------------------------------

def mirna_significant_pathways_api(request, name):
    """Return pathway rows for the significant pathways DataTable."""
    species = _get_species(request)
    fp = _pathways_file(species, name)

    draw, _, _, _ = _get_datatables_paging(request)

    if not fp:
        return _datatable_response(draw, 0, 0, [])

    payload = _read_h5ad_payload(fp)
    rows = _build_pathway_rows(payload, include_pathway_id=True)

    draw, records_total, records_filtered, rows = _prepare_datatable_rows(
        request=request,
        rows=rows,
        col_map=PATHWAY_ORDER_COLUMNS,
        default_order="p_value",
    )

    return _datatable_response(draw, records_total, records_filtered, rows)


# ------------------------------------------------------------
# EXPORT
# ------------------------------------------------------------

def mirna_targets_export(request, name):
    """Export target rows, including only searched/filtered rows if search is active."""
    species = _get_species(request)
    fp = _targets_file(species, name)

    payload = _read_h5ad_payload(fp)
    rows = _build_target_rows(payload)

    rows = _filter_rows(rows, _get_export_search_value(request))

    return export_data(
        request,
        rows,
        TARGET_HEADERS,
        filename=f"{name}_targets",
    )


def mirna_pathways_export(request, name):
    """Export pathway rows, including only searched/filtered rows if search is active."""
    species = _get_species(request)
    fp = _pathways_file(species, name)

    if not fp:
        raise Http404("Pathways file not found")

    payload = _read_h5ad_payload(fp)
    rows = _build_pathway_rows(payload, include_pathway_id=False)

    rows = _filter_rows(rows, _get_export_search_value(request))

    return export_data(
        request,
        rows,
        PATHWAY_HEADERS,
        filename=f"{name}_pathways",
    )