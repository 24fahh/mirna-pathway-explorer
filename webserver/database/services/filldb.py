from typing import Optional, Iterable
import pandas as pd
from django.db.models import Q, QuerySet
from database.models import mirna


def build_queryset(
    search: Optional[str] = None,
    name: Optional[str] = None,
    organism: Optional[str] = None,
    category: Optional[str] = None,
    size: Optional[int] = None,
    created_date: Optional[str] = None,  # "YYYY-MM-DD"
    ordering: str = "-created_at",
) -> QuerySet:
    qs = mirna.objects.all()

    # tokenized substring search across fields (AND over tokens)
    if search:
        tokens = [t.strip() for t in search.split() if t.strip()]
        for t in tokens:
            qs = qs.filter(
                Q(name__icontains=t)
                | Q(organism__icontains=t)
                | Q(category__icontains=t)
                | Q(description__icontains=t)
            )

    if name:
        qs = qs.filter(name__icontains=name)
    if organism:
        qs = qs.filter(organism__icontains=organism)
    if category:
        qs = qs.filter(category__icontains=category)
    if size is not None:
        qs = qs.filter(size=size)
    if created_date:
        qs = qs.filter(created_at__date=created_date)

    # safe ordering
    allowed = {
        "name",
        "-name",
        "organism",
        "-organism",
        "category",
        "-category",
        "size",
        "-size",
        "created_at",
        "-created_at",
    }
    if ordering not in allowed:
        ordering = "-created_at"
    return qs.order_by(ordering)


def load_dataframe(**filters) -> pd.DataFrame:
    """
    Load rows matching filters into a pandas DataFrame.
    Supports substring search through 'search' plus field filters.
    """
    qs = build_queryset(**filters)
    rows = list(
        qs.values(
            "id",
            "name",
            "organism",
            "category",
            "size",
            "sequence",
            "description",
            "created_at",
        )
    )
    df = pd.DataFrame(rows)
    if not df.empty:
        df["created_at"] = pd.to_datetime(df["created_at"])
    return df


def filldb() -> pd.DataFrame:
    """
    The function your supervisor asked for:
    - ensures data exists (assumes you've seeded or synced already)
    - loads into a DataFrame
    - demonstrates substring / tokenized filtering
    Returns a DataFrame so you can inspect/print or export.
    """
    # Example: prove substring filtering "miR-14"
    df_all = load_dataframe(search="miR-14")
    # Optional: extra sub-filter in pandas (e.g. show only Homo sapiens)
    df_hsa = (
        df_all[df_all["organism"].str.contains("homo sapiens", case=False, na=False)]
        if not df_all.empty
        else df_all
    )
    return (df_hsa)
