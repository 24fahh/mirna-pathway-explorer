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

def _species(request):
    return request.GET.get("species", "hsa")


def _targets_file(species, mirna):
    fp = Path(settings.TARGETS_DIR) / species / f"{mirna}.h5ad"
    if not fp.exists():
        raise Http404(f"targets file not found: {fp}")
    return fp


def _pathways_file(species, mirna):
    fp = Path(settings.SIGNIFICANT_PATHWAYS_DIR) / species / f"{mirna}.h5ad"
    if not fp.exists():
        return None
    return fp


def _as_dataframe(obj):
    """Convert common h5ad-stored table formats back to a DataFrame."""
    if obj is None:
        return None

    if isinstance(obj, pd.DataFrame):
        return obj.copy()

    if isinstance(obj, dict):
        try:
            return pd.DataFrame(obj)
        except Exception:
            return None

    if isinstance(obj, (list, tuple, np.ndarray)):
        try:
            return pd.DataFrame(obj)
        except Exception:
            return None

    return None


def _read_h5ad_table(fp):
    """
    Read a tabular h5ad file.

    Priority:
      1. adata.uns['table'] / ['data'] / ['records'] if present
      2. adata.obs
      3. adata.var

    Keeps the index as a searchable fallback column named `id`.
    """
    fp = Path(fp)
    if not fp.exists():
        raise FileNotFoundError(str(fp))

    adata = ad.read_h5ad(str(fp), backed="r")
    try:
        df = None
        for key in ("table", "data", "records"):
            if key in adata.uns:
                df = _as_dataframe(adata.uns[key])
                if df is not None:
                    break

        if df is None or df.empty:
            df = adata.obs.copy()

        if df is None or df.empty:
            df = adata.var.copy()
    finally:
        if getattr(adata, "file", None) is not None:
            adata.file.close()

    df = df.copy()
    df.index = df.index.astype(str)

    # Always keep index values. Many h5ad exports store target/pathway names there.
    index_col = df.index.name or "id"
    if index_col in df.columns:
        index_col = "id"
    df.insert(0, index_col, df.index)

    return df


def _clean_value(value):
    if value is None:
        return ""

    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")

    if isinstance(value, np.ndarray):
        return ",".join(str(_clean_value(v)) for v in value.tolist())

    if isinstance(value, (list, tuple, set)):
        return ",".join(str(_clean_value(v)) for v in value)

    if isinstance(value, dict):
        return ",".join(f"{k}:{_clean_value(v)}" for k, v in value.items())

    try:
        if pd.isna(value):
            return ""
    except Exception:
        pass

    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass

    return value


def _row_get(row, *names, default=""):
    # exact match first
    for name in names:
        if name in row.index:
            return _clean_value(row.get(name))

    # then case-insensitive / dash-insensitive match
    normalized = {
        str(col).lower().replace("_", "-"): col
        for col in row.index
    }
    for name in names:
        key = str(name).lower().replace("_", "-")
        if key in normalized:
            return _clean_value(row.get(normalized[key]))

    return default


def _df_to_records(df, builder):
    rows = []
    for _, row in df.iterrows():
        item = builder(row)
        rows.append({key: _clean_value(value) for key, value in item.items()})
    return rows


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
    reverse = order_dir == "desc"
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


def _filter_rows(rows, search_value):
    if not search_value:
        return rows

    q = search_value.lower()
    return [
        row for row in rows
        if any(q in str(_clean_value(v)).lower() for v in row.values())
    ]


def _truthy(value):
    value = _clean_value(value)
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "t"}
    return bool(value)


def _targets_evidence(row):
    evidence = _row_get(row, "evidence", "source", "sources")
    if evidence:
        return evidence

    keys = [
        "miRTarBase_strong",
        "miRTarBase_all",
        "union",
        "intersection",
    ]
    return ",".join(k for k in keys if _truthy(_row_get(row, k, default=False)))


# ------------------------------------------------------------
# TARGETS API
# ------------------------------------------------------------

def mirna_targets_api(request, name):
    species = _species(request)
    draw, start, length, search_value = _get_datatables_paging(request)
    fp = _targets_file(species, name)

    df = _read_h5ad_table(fp)

    rows = _df_to_records(df, lambda r: {
        "target": _row_get(r, "target", "gene", "symbol", "name", "id"),
        "evidence": _targets_evidence(r),
    })
    rows = [row for row in rows if row.get("target")]

    records_total = len(rows)
    rows = _filter_rows(rows, search_value)
    records_filtered = len(rows)

    col_map = {
        "0": "target",
        "1": "evidence",
    }
    order_field, reverse = _get_datatables_ordering(request, col_map, default="target")
    rows = _safe_sort(rows, order_field, reverse=reverse)

    if length != -1:
        rows = rows[start:start + length]

    return JsonResponse({
        "draw": draw,
        "recordsTotal": records_total,
        "recordsFiltered": records_filtered,
        "data": rows,
    })


# ------------------------------------------------------------
# SIGNIFICANT PATHWAYS / MIRNAS API
# ------------------------------------------------------------

def mirna_significant_pathways_api(request, name):
    species = _species(request)
    draw, start, length, search_value = _get_datatables_paging(request)
    fp = _pathways_file(species, name)

    if not fp:
        return JsonResponse({
            "draw": draw,
            "recordsTotal": 0,
            "recordsFiltered": 0,
            "data": [],
        })

    df = _read_h5ad_table(fp)

    rows = _df_to_records(df, lambda r: {
        "database": _row_get(r, "database", "db", "source"),
        "pathway": _row_get(r, "pathway", "pathway_name", "term", "term_name", "name", "id"),
        "pathway_id": _row_get(r, "reference", "pathway_id", "pathway-id", "term_id", "id"),
        "evidence": _row_get(r, "evidence", "source", "sources"),
        "hits": _row_get(r, "hits", "overlap", "observed_hits"),
        "expected_hits": _row_get(r, "expected-hits", "expected_hits", "expectedHits"),
        "p_value": _row_get(r, "p-value", "p_value", "pvalue", "p", "padj", "adjusted_p_value"),
        "targets": _row_get(r, "targets", "target", "genes", "gene", "target_genes"),
    })

    records_total = len(rows)
    rows = _filter_rows(rows, search_value)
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
    order_field, reverse = _get_datatables_ordering(request, col_map, default="p_value")
    rows = _safe_sort(rows, order_field, reverse=reverse)

    if length != -1:
        rows = rows[start:start + length]

    return JsonResponse({
        "draw": draw,
        "recordsTotal": records_total,
        "recordsFiltered": records_filtered,
        "data": rows,
    })


# ------------------------------------------------------------
# EXPORT
# ------------------------------------------------------------

def mirna_targets_export(request, name):
    species = _species(request)
    fp = _targets_file(species, name)
    df = _read_h5ad_table(fp)

    export_data_list = _df_to_records(df, lambda r: {
        "target": _row_get(r, "target", "gene", "symbol", "name", "id"),
        "evidence": _targets_evidence(r),
    })
    export_data_list = [row for row in export_data_list if row.get("target")]

    headers = [
        ["target", "Target"],
        ["evidence", "Evidence"],
    ]

    return export_data(request, export_data_list, headers, filename=f"{name}_targets")


def mirna_pathways_export(request, name):
    species = _species(request)
    fp = _pathways_file(species, name)

    if not fp:
        raise Http404("Pathways file not found")

    df = _read_h5ad_table(fp)

    export_data_list = _df_to_records(df, lambda r: {
        "database": _row_get(r, "database", "db", "source"),
        "pathway": _row_get(r, "pathway", "pathway_name", "term", "term_name", "name", "id"),
        "evidence": _row_get(r, "evidence", "source", "sources"),
        "hits": _row_get(r, "hits", "overlap", "observed_hits"),
        "expected_hits": _row_get(r, "expected-hits", "expected_hits", "expectedHits"),
        "p_value": _row_get(r, "p-value", "p_value", "pvalue", "p", "padj", "adjusted_p_value"),
        "targets": _row_get(r, "targets", "target", "genes", "gene", "target_genes"),
    })

    headers = [
        ["database", "Database"],
        ["pathway", "Pathway"],
        ["evidence", "Evidence"],
        ["hits", "Hits"],
        ["expected_hits", "Expected Hits"],
        ["p_value", "P-Value"],
        ["targets", "Targets"],
    ]

    return export_data(request, export_data_list, headers, filename=f"{name}_pathways")
