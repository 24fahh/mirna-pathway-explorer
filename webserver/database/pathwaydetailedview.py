import json
import re
from pathlib import Path
from functools import lru_cache

import anndata as ad
import pandas as pd
from django.conf import settings
from django.http import JsonResponse, Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.views.generic import TemplateView

from .export import export_data


# -------------------------------------------------------------------
# helper functions
# -------------------------------------------------------------------

def _extract_pathway_name(reference_value):
    if reference_value is None or reference_value == "":
        return None

    if isinstance(reference_value, dict):
        return reference_value.get("name")

    try:
        ref = json.loads(str(reference_value))
        if isinstance(ref, dict):
            return ref.get("name")
    except Exception:
        return None

    return None


def _file_database_from_stem(stem):
    m = re.match(r"(.+)_\d+$", stem)
    return m.group(1) if m else stem


def _species(request):
    return request.GET.get("species", "hsa")


def _significant_mirnas_base(species):
    return Path(settings.SIGNIFICANT_MIRNAS_DIR) / species


def _significant_mirnas_file(species, pathway):
    return _significant_mirnas_base(species) / f"{pathway}.h5ad"


def _read_h5ad_table(fp):
    fp = Path(fp)
    if not fp.exists():
        raise FileNotFoundError(str(fp))

    adata = ad.read_h5ad(str(fp), backed="r")
    try:
        table = adata.uns.get("table")
        if isinstance(table, pd.DataFrame):
            df = table.copy()
        else:
            df = adata.obs.copy()
    finally:
        if getattr(adata, "file", None) is not None:
            adata.file.close()

    if df.index.name:
        df = df.reset_index()
    else:
        df = df.reset_index().rename(columns={"index": "id"})

    return df


def _clean_value(value):
    if isinstance(value, (list, tuple, set)):
        return ",".join(str(v) for v in value)

    try:
        if pd.isna(value):
            return ""
    except Exception:
        pass

    if hasattr(value, "item"):
        return value.item()

    return value


def _row_get(row, *names, default=""):
    for name in names:
        if name in row.index:
            return _clean_value(row.get(name))
    return default


def _df_to_records(df, builder):
    rows = []
    for _, row in df.iterrows():
        item = builder(row)
        rows.append({key: _clean_value(value) for key, value in item.items()})
    return rows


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
        if any(v is not None and q in str(v).lower() for v in row.values())
    ]


@lru_cache(maxsize=32)
def _build_pathway_index(species):
    base = _significant_mirnas_base(species)
    index = {}

    if not base.exists():
        return index

    for fp in base.glob("*.h5ad"):
        try:
            df = _read_h5ad_table(fp)
            if df.empty:
                continue

            first = df.iloc[0]
            file_database = _file_database_from_stem(fp.stem)
            ref_name = _extract_pathway_name(_row_get(first, "reference", "pathway_id"))

            if not ref_name:
                ref_name = _row_get(first, "pathway", "name", default="")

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
    species = _species(request)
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
        species = _species(self.request)
        fp = _significant_mirnas_file(species, pathway)
        pathway_name = pathway

        if fp.exists():
            try:
                df = _read_h5ad_table(fp)
                if not df.empty:
                    extracted_name = _extract_pathway_name(_row_get(df.iloc[0], "reference", "pathway_id"))
                    if extracted_name:
                        pathway_name = extracted_name
                    else:
                        pathway_name = _row_get(df.iloc[0], "pathway", "name", default=pathway)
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
    species = _species(request)
    draw, start, length, search_value = _get_datatables_paging(request)
    fp = _significant_mirnas_file(species, pathway)

    if not fp.exists():
        return JsonResponse({
            "draw": draw,
            "recordsTotal": 0,
            "recordsFiltered": 0,
            "data": [],
        })

    df = _read_h5ad_table(fp)

    rows = _df_to_records(df, lambda r: {
        "mirna": _row_get(r, "mirna", "miRNA", "name"),
        "database": _row_get(r, "database"),
        "evidence": _row_get(r, "evidence"),
        "hits": _row_get(r, "hits"),
        "expected_hits": _row_get(r, "expected-hits", "expected_hits"),
        "p_value": _row_get(r, "p-value", "p_value"),
        "targets": _row_get(r, "targets"),
    })

    records_total = len(rows)
    rows = _filter_rows(rows, search_value)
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


# -------------------------------------------------------------------
# export
# -------------------------------------------------------------------

def pathway_mirnas_export(request, pathway):
    species = _species(request)
    fp = _significant_mirnas_file(species, pathway)

    if not fp.exists():
        raise Http404("Pathway file not found")

    df = _read_h5ad_table(fp)
    export_data_list = _df_to_records(df, lambda r: {
        "mirna": _row_get(r, "mirna", "miRNA", "name"),
        "database": _row_get(r, "database"),
        "evidence": _row_get(r, "evidence"),
        "hits": _row_get(r, "hits"),
        "expected_hits": _row_get(r, "expected-hits", "expected_hits"),
        "p_value": _row_get(r, "p-value", "p_value"),
        "targets": _row_get(r, "targets"),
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
