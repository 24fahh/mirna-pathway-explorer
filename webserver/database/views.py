from pathlib import Path

import anndata as ad
import pandas as pd
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render

from .export import export_data


# -----------------------------------------------------------------------------
# H5AD configuration

MIRNA_H5AD_DIR = Path(settings.FINAL_RESULTS_DIR) / "mirnas"
PATHWAY_H5AD_DIR = Path(settings.FINAL_RESULTS_DIR) / "pathways"

SPECIES_ORDER = ("hsa", "mmu")
ALLOWED_SPECIES = set(SPECIES_ORDER)


# -----------------------------------------------------------------------------
# Shared helpers


def get_species(request):
    """Return a safe species code from the request, defaulting to human."""
    species = (
        request.GET.get("species")
        or request.GET.get("organism")
        or request.GET.get("org")
        or "hsa"
    ).lower()

    return species if species in ALLOWED_SPECIES else "hsa"


def read_h5ad_table(file_path):
    """Read the tabular data stored in one H5AD file.

    The preferred location is adata.uns["table"]. If that does not exist,
    adata.obs is used as a fallback. The H5AD file is always closed after read.
    """
    adata = ad.read_h5ad(file_path, backed="r")

    try:
        table = adata.uns.get("table")
        df = table.copy() if isinstance(table, pd.DataFrame) else adata.obs.copy()
        df = df.reset_index()

        if "index" in df.columns and "id" not in df.columns:
            df = df.rename(columns={"index": "id"})

        return df

    finally:
        adata.file.close()


def read_all_species_tables(base_dir, normalizer):
    """Read all species H5AD files from a directory and tag each row.

    Example input files: hsa.h5ad and mmu.h5ad. Each returned row gets:
    - species: "hsa" or "mmu"
    - species_query: "?species=hsa" or "?species=mmu"
    """
    frames = []

    for species in SPECIES_ORDER:
        file_path = base_dir / f"{species}.h5ad"

        if not file_path.exists():
            continue

        df = normalizer(read_h5ad_table(file_path))
        df["species"] = species
        df["species_query"] = f"?species={species}"
        frames.append(df)

    if not frames:
        return pd.DataFrame()

    return pd.concat(frames, ignore_index=True)



def clean_value(value):
    """Convert pandas/numpy missing values into JSON-safe values."""
    if value is None:
        return ""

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


def search_text(series):
    """Convert a dataframe column into safe lowercase text for searching."""
    return series.astype("string").fillna("").str.casefold()


def ensure_columns(df, defaults):
    """Add missing dataframe columns with the provided default values."""
    for column, default in defaults.items():
        if column not in df.columns:
            df[column] = default
    return df


def to_numeric_columns(df, columns):
    """Convert selected dataframe columns to numeric values, using 0 for invalid values."""
    for column in columns:
        df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0)
    return df


def get_datatables_paging(request):
    """Read paging parameters sent by DataTables."""
    draw = int(request.GET.get("draw", 1))
    start = int(request.GET.get("start", 0))
    length = int(request.GET.get("length", 20))
    return draw, start, length


def parse_datatables_ordering(request, mapping, default_field, default_dir="desc"):
    """Translate DataTables sort parameters into dataframe sorting values."""
    sort_field = default_field
    sort_dir = default_dir

    col_idx = request.GET.get("order[0][column]")
    dir_ = request.GET.get("order[0][dir]")

    if col_idx and col_idx.isdigit():
        sort_field = mapping.get(int(col_idx), default_field)

    if dir_ in ("asc", "desc"):
        sort_dir = dir_

    return sort_field, sort_dir


def sort_dataframe(df, request, mapping, default_field):
    """Sort a dataframe according to DataTables request parameters."""
    sort_field, sort_dir = parse_datatables_ordering(request, mapping, default_field)

    if sort_field in df.columns:
        df = df.sort_values(
            by=sort_field,
            ascending=(sort_dir == "asc"),
            kind="mergesort",
        )

    return df


def datatables_response(draw, records_total, records_filtered, data):
    """Return a JSON response in the format expected by DataTables."""
    return JsonResponse({
        "draw": draw,
        "recordsTotal": records_total,
        "recordsFiltered": records_filtered,
        "data": data,
    })


# -----------------------------------------------------------------------------
# miRNA section

MIRNA_HEADERS = [
    ["mirna", "miRNA"],
    ["prediction_intersection", "Prediction - Intersection"],
    ["prediction_union", "Prediction - Union"],
    ["weak_experimental_evidence", "Weak Experimental Evidence"],
    ["strong_experimental_evidence", "Strong Experimental Evidence"],
    ["any_experimental_evidence", "Any Experimental Evidence"],
]

MIRNA_ORDERING = {
    0: "mirna",
    1: "prediction_intersection",
    2: "prediction_union",
    3: "weak_experimental_evidence",
    4: "strong_experimental_evidence",
    5: "any_experimental_evidence",
}

MIRNA_NUMERIC_COLUMNS = [
    "prediction_intersection",
    "prediction_union",
    "validated_miRTarBase_all",
    "validated_miRTarBase_strong",
]


def mirna_page(request):
    """Render the miRNA results page."""
    return render(request, "mirna_page.html", {"headers": MIRNA_HEADERS})


def normalize_mirna_df(df):
    """Normalize miRNA H5AD columns into frontend/export column names."""
    # Prefer readable names like hsa-miR-* over accession IDs like MIMAT*.
    if "name" in df.columns:
        df["mirna"] = df["name"]
    elif "mirna" not in df.columns:
        df["mirna"] = df["id"] if "id" in df.columns else ""

    if "name" not in df.columns:
        df["name"] = df["mirna"]

    ensure_columns(df, {column: 0 for column in MIRNA_NUMERIC_COLUMNS})
    to_numeric_columns(df, MIRNA_NUMERIC_COLUMNS)

    # Rename old miRTarBase-style columns into the names used by the UI.
    df["any_experimental_evidence"] = df["validated_miRTarBase_all"]
    df["strong_experimental_evidence"] = df["validated_miRTarBase_strong"]
    df["weak_experimental_evidence"] = (
        df["any_experimental_evidence"] - df["strong_experimental_evidence"]
    ).clip(lower=0)

    return df


def _filtered_ordered_queryset_mirna(request):
    """Load all miRNA species, apply search filtering, then apply sorting."""
    df = read_all_species_tables(MIRNA_H5AD_DIR, normalize_mirna_df)

    if df.empty:
        return df

    term = (request.GET.get("search[value]") or "").strip().casefold()

    if term:
        mask = (
            search_text(df["mirna"]).str.contains(term, regex=False, na=False)
            | search_text(df["name"]).str.contains(term, regex=False, na=False)
        )
        df = df[mask]

    return sort_dataframe(df, request, MIRNA_ORDERING, default_field="mirna")


def mirna_row(obj):
    """Serialize one miRNA dataframe row for DataTables and exports."""
    species = clean_value(obj["species"])

    return {
        "mirna": clean_value(obj["mirna"]),
        "name": clean_value(obj["name"]),
        "species": species,
        "species_query": f"?species={species}",
        "prediction_intersection": clean_value(obj["prediction_intersection"]),
        "prediction_union": clean_value(obj["prediction_union"]),
        "weak_experimental_evidence": clean_value(obj["weak_experimental_evidence"]),
        "strong_experimental_evidence": clean_value(obj["strong_experimental_evidence"]),
        "any_experimental_evidence": clean_value(obj["any_experimental_evidence"]),
    }


def mirna_api(request):
    """Return paginated miRNA rows for the DataTables AJAX endpoint."""
    draw, start, length = get_datatables_paging(request)

    all_df = read_all_species_tables(MIRNA_H5AD_DIR, normalize_mirna_df)
    filtered_df = _filtered_ordered_queryset_mirna(request)

    rows = filtered_df.iloc[start:start + length]
    data = [mirna_row(obj) for _, obj in rows.iterrows()]

    return datatables_response(
        draw=draw,
        records_total=len(all_df),
        records_filtered=len(filtered_df),
        data=data,
    )


def mirna_export(request):
    """Export the filtered miRNA table to CSV, Excel, or PDF."""
    df = _filtered_ordered_queryset_mirna(request)
    export_data_list = [mirna_row(obj) for _, obj in df.iterrows()]

    return export_data(request, export_data_list, MIRNA_HEADERS, filename="mirna_table")


# -----------------------------------------------------------------------------
# Pathway section

PATHWAY_HEADERS = [
    ["database", "Database"],
    ["name", "Pathway"],
    ["prediction_intersection", "Prediction - Intersection"],
    ["prediction_union", "Prediction - Union"],
    ["weak_experimental_evidence", "Weak Experimental Evidence"],
    ["strong_experimental_evidence", "Strong Experimental Evidence"],
    ["any_experimental_evidence", "Any Experimental Evidence"],
]

PATHWAY_ORDERING = {
    0: "database",
    1: "name",
    2: "prediction_intersection",
    3: "prediction_union",
    4: "weak_experimental_evidence",
    5: "strong_experimental_evidence",
    6: "any_experimental_evidence",
}

PATHWAY_NUMERIC_COLUMNS = [
    "prediction_intersection",
    "prediction_union",
    "weak_experimental_evidence",
    "strong_experimental_evidence",
    "any_experimental_evidence",
]


def pathway_page(request):
    """Render the pathway results page."""
    return render(request, "pathway_page.html", {"headers": PATHWAY_HEADERS})


def normalize_pathway_df(df):
    """Normalize pathway H5AD columns into frontend/export column names."""
    if "database" not in df.columns:
        df["database"] = df["database__name"] if "database__name" in df.columns else ""

    if "name" not in df.columns:
        df["name"] = ""

    # Support both schemas:
    # 1. pathway schema: weak/strong/any_experimental_evidence
    # 2. miRTarBase-like schema: validated_miRTarBase_all/strong
    ensure_columns(df, {
        "prediction_intersection": 0,
        "prediction_union": 0,
        "weak_experimental_evidence": None,
        "strong_experimental_evidence": None,
        "any_experimental_evidence": None,
        "validated_miRTarBase_all": None,
        "validated_miRTarBase_strong": None,
    })

    if (
        df["any_experimental_evidence"].isna().all()
        and not df["validated_miRTarBase_all"].isna().all()
    ):
        df["any_experimental_evidence"] = df["validated_miRTarBase_all"]

    if (
        df["strong_experimental_evidence"].isna().all()
        and not df["validated_miRTarBase_strong"].isna().all()
    ):
        df["strong_experimental_evidence"] = df["validated_miRTarBase_strong"]

    # If weak evidence is not stored, calculate weak = any - strong.
    if df["weak_experimental_evidence"].isna().all():
        any_evidence = pd.to_numeric(
            df["any_experimental_evidence"], errors="coerce"
        ).fillna(0)
        strong_evidence = pd.to_numeric(
            df["strong_experimental_evidence"], errors="coerce"
        ).fillna(0)
        df["weak_experimental_evidence"] = (any_evidence - strong_evidence).clip(lower=0)

    to_numeric_columns(df, PATHWAY_NUMERIC_COLUMNS)

    # Keep only valid pathway rows with a non-empty pathway name.
    return df[search_text(df["name"]) != ""]


def _filtered_ordered_queryset_pathway(request):
    """Load all pathway species, apply search filtering, then apply sorting."""
    df = read_all_species_tables(PATHWAY_H5AD_DIR, normalize_pathway_df)

    if df.empty:
        return df

    term = (request.GET.get("search[value]") or "").strip().casefold()

    if term:
        mask = search_text(df["name"]).str.contains(term, regex=False, na=False)
        df = df[mask]

    return sort_dataframe(df, request, PATHWAY_ORDERING, default_field="name")


def pathway_row(obj):
    """Serialize one pathway dataframe row for DataTables and exports."""
    species = clean_value(obj["species"])

    return {
        "database": clean_value(obj["database"]),
        "name": clean_value(obj["name"]),
        "species": species,
        "species_query": f"?species={species}",
        "prediction_intersection": clean_value(obj["prediction_intersection"]),
        "prediction_union": clean_value(obj["prediction_union"]),
        "weak_experimental_evidence": clean_value(obj["weak_experimental_evidence"]),
        "strong_experimental_evidence": clean_value(obj["strong_experimental_evidence"]),
        "any_experimental_evidence": clean_value(obj["any_experimental_evidence"]),
    }


def pathway_api(request):
    """Return paginated pathway rows for the DataTables AJAX endpoint."""
    draw, start, length = get_datatables_paging(request)

    all_df = read_all_species_tables(PATHWAY_H5AD_DIR, normalize_pathway_df)
    filtered_df = _filtered_ordered_queryset_pathway(request)

    rows = filtered_df.iloc[start:start + length]
    data = [pathway_row(obj) for _, obj in rows.iterrows()]

    return datatables_response(
        draw=draw,
        records_total=len(all_df),
        records_filtered=len(filtered_df),
        data=data,
    )


def pathway_export(request):
    """Export the filtered pathway table to CSV, Excel, or PDF."""
    df = _filtered_ordered_queryset_pathway(request)
    export_data_list = [pathway_row(obj) for _, obj in df.iterrows()]

    return export_data(request, export_data_list, PATHWAY_HEADERS, filename="pathway_table")
