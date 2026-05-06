import json
import re
from functools import lru_cache
from pathlib import Path

import anndata as ad
import pandas as pd
from django.conf import settings
from django.http import JsonResponse, Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.views.generic import TemplateView

from .export import export_data


# -------------------------------------------------------------------
# constants
# -------------------------------------------------------------------

DEFAULT_SPECIES = "hsa"
FALLBACK_SPECIES = ("hsa", "mmu")

MIRNA_COLUMNS = {
    "mirna": ("mirna", "miRNA", "name"),
    "database": ("database",),
    "evidence": ("evidence",),
    "hits": ("hits",),
    "expected_hits": ("expected-hits", "expected_hits"),
    "p_value": ("p-value", "p_value"),
    "targets": ("targets",),
}

DATATABLES_COLUMN_MAP = {
    "0": "mirna",
    "1": "database",
    "2": "evidence",
    "3": "hits",
    "4": "expected_hits",
    "5": "p_value",
    "6": "targets",
}

EXPORT_HEADERS = [
    ["mirna", "miRNA"],
    ["database", "Database"],
    ["evidence", "Evidence"],
    ["hits", "Hits"],
    ["expected_hits", "Expected Hits"],
    ["p_value", "P-Value"],
    ["targets", "Targets"],
]


# -------------------------------------------------------------------
# path and request helpers
# -------------------------------------------------------------------

def _species_from_request(request):
    """Return the selected species from the request, defaulting to human."""
    return request.GET.get("species", DEFAULT_SPECIES)


def _significant_mirnas_base(species):
    """Return the directory containing pathway-detail H5AD files for one species."""
    return Path(settings.FINAL_RESULTS_DIR) / "significant_mirnas" / species


def _significant_mirnas_file(species, pathway):
    """Return the H5AD file path for one pathway and species."""
    return _significant_mirnas_base(species) / f"{pathway}.h5ad"


# -------------------------------------------------------------------
# H5AD and row helpers
# -------------------------------------------------------------------

def _read_h5ad_rows(fp):
    """Read rows from an H5AD file, using adata.uns['table'] or adata.obs."""
    adata = ad.read_h5ad(str(fp), backed="r")
    try:
        table = adata.uns.get("table")
        df = table.copy() if isinstance(table, pd.DataFrame) else adata.obs.copy()
    finally:
        if getattr(adata, "file", None) is not None:
            adata.file.close()

    return df.to_dict("records")


def _clean_value(value):
    """Convert pandas/numpy/list-like values into JSON-safe values."""
    try:
        if pd.isna(value):
            return ""
    except Exception:
        pass

    if hasattr(value, "item"):
        return value.item()

    if isinstance(value, (list, tuple, set)):
        return ",".join(str(v) for v in value)

    return value


def _row_get(row, *names, default=None):
    """Return the first matching column value from a row dictionary."""
    for name in names:
        if name in row:
            return _clean_value(row.get(name))
    return default


def _mirna_row(row):
    """Serialize one H5AD row into the frontend/export row format."""
    return {
        output_name: _row_get(row, *source_names)
        for output_name, source_names in MIRNA_COLUMNS.items()
    }


def _mirna_rows(payload):
    """Serialize all H5AD rows into frontend/export rows."""
    return [_mirna_row(row) for row in payload]


# -------------------------------------------------------------------
# pathway resolver helpers
# -------------------------------------------------------------------

def _extract_pathway_name(reference_value):
    """Extract the pathway name from the JSON stored in the reference column."""
    if reference_value is None or reference_value == "":
        return None

    if isinstance(reference_value, dict):
        return reference_value.get("name")

    if isinstance(reference_value, bytes):
        reference_value = reference_value.decode("utf-8")

    try:
        ref = json.loads(str(reference_value))
        return ref.get("name") if isinstance(ref, dict) else None
    except Exception:
        return None


def _file_database_from_stem(stem):
    """Extract database name from file stem, e.g. GO_BP_1 -> GO_BP."""
    match = re.match(r"(.+)_\d+$", stem)
    return match.group(1) if match else stem


@lru_cache(maxsize=32)
def _build_pathway_index(species):
    """Build and cache a map from (database, pathway name) to H5AD file key."""
    base = _significant_mirnas_base(species)
    index = {}

    if not base.exists():
        return index

    for fp in base.glob("*.h5ad"):
        try:
            payload = _read_h5ad_rows(fp)
            if not payload:
                continue

            first = payload[0]
            file_database = _file_database_from_stem(fp.stem)
            pathway_name = _extract_pathway_name(_row_get(first, "reference"))

            if file_database and pathway_name:
                index[(file_database, pathway_name)] = fp.stem

        except Exception:
            continue

    return index


def _find_pathway_file_key(species, database, pathway_name):
    """Find the H5AD file key for a pathway, with case-insensitive fallback."""
    index = _build_pathway_index(species)

    key = index.get((str(database), str(pathway_name)))
    if key:
        return key

    database = str(database).lower()
    pathway_name = str(pathway_name).lower()

    for (db, name), file_key in index.items():
        if str(db).lower() == database and str(name).lower() == pathway_name:
            return file_key

    return None


def _resolve_pathway_key(species, database, pathway_name):
    """Resolve a pathway in the requested species, then fallback to other species."""
    key = _find_pathway_file_key(species, database, pathway_name)
    if key:
        return species, key

    for fallback_species in FALLBACK_SPECIES:
        if fallback_species == species:
            continue

        key = _find_pathway_file_key(fallback_species, database, pathway_name)
        if key:
            return fallback_species, key

    return species, None


# -------------------------------------------------------------------
# DataTables helpers
# -------------------------------------------------------------------

def _get_datatables_paging(request):
    """Read DataTables paging and search parameters from the request."""
    draw = int(request.GET.get("draw", "1"))
    start = int(request.GET.get("start", "0"))
    length = int(request.GET.get("length", "10"))
    search_value = request.GET.get("search[value]", "").strip()
    return draw, start, length, search_value


def _get_datatables_ordering(request, col_map, default):
    """Read DataTables ordering parameters and map them to row fields."""
    order_col = request.GET.get("order[0][column]", "0")
    order_dir = request.GET.get("order[0][dir]", "asc")
    field = col_map.get(order_col, default)
    reverse = order_dir == "desc"
    return field, reverse


def _safe_sort(rows, field, reverse=False):
    """Sort rows safely, supporting empty, numeric, and string values."""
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
    """Filter rows using the DataTables global search string."""
    if not search_value:
        return rows

    query = search_value.lower()
    return [
        row for row in rows
        if any(value is not None and query in str(value).lower() for value in row.values())
    ]


def _datatable_response(draw, records_total, records_filtered, rows):
    """Return a JSON response in the format expected by DataTables."""
    return JsonResponse({
        "draw": draw,
        "recordsTotal": records_total,
        "recordsFiltered": records_filtered,
        "data": rows,
    })


# -------------------------------------------------------------------
# resolver
# -------------------------------------------------------------------

def resolve_pathway(request):
    """Redirect a clicked pathway name to the correct pathway detail page."""
    species = _species_from_request(request)
    database = request.GET.get("database")
    pathway_name = request.GET.get("name")

    if not database or not pathway_name:
        raise Http404("Missing pathway resolver parameters")

    species, key = _resolve_pathway_key(species, database, pathway_name)

    if not key:
        raise Http404("Pathway file not found")

    url = reverse("database:pathway_detail", kwargs={"pathway": key})
    return redirect(f"{url}?species={species}")


# -------------------------------------------------------------------
# detail view
# -------------------------------------------------------------------

class PathwayDetailView(TemplateView):
    """Render the pathway detail page for one resolved H5AD pathway file."""

    template_name = "pathway_detail.html"

    def get_context_data(self, **kwargs):
        """Add pathway file key, readable pathway name, and species to context."""
        ctx = super().get_context_data(**kwargs)

        pathway = kwargs.get("pathway")
        species = _species_from_request(self.request)
        fp = _significant_mirnas_file(species, pathway)

        pathway_name = pathway

        if fp.exists():
            try:
                payload = _read_h5ad_rows(fp)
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
    """Return paginated miRNA rows for one pathway-detail DataTable."""
    species = _species_from_request(request)
    draw, start, length, search_value = _get_datatables_paging(request)
    fp = _significant_mirnas_file(species, pathway)

    if not fp.exists():
        return _datatable_response(draw, 0, 0, [])

    rows = _mirna_rows(_read_h5ad_rows(fp))
    records_total = len(rows)

    rows = _filter_rows(rows, search_value)
    records_filtered = len(rows)

    order_field, reverse = _get_datatables_ordering(
        request,
        col_map=DATATABLES_COLUMN_MAP,
        default="p_value",
    )
    rows = _safe_sort(rows, order_field, reverse=reverse)

    if length != -1:
        rows = rows[start:start + length]

    return _datatable_response(draw, records_total, records_filtered, rows)


# -------------------------------------------------------------------
# export
# -------------------------------------------------------------------

def pathway_mirnas_export(request, pathway):
    """Export all miRNA rows for one pathway detail file."""
    species = _species_from_request(request)
    fp = _significant_mirnas_file(species, pathway)

    if not fp.exists():
        raise Http404("Pathway file not found")

    export_data_list = _mirna_rows(_read_h5ad_rows(fp))
    return export_data(
        request,
        export_data_list,
        EXPORT_HEADERS,
        filename=f"{pathway}_mirnas",
    )
