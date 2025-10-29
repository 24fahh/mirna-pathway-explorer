from typing import Optional
import pandas as pd
from django.db.models import Q, QuerySet
from database.models import mirna


def build_queryset(
    search: Optional[str] = None,
    mirna_name: Optional[str] = None,
    ordering: str = "mirna",
) -> QuerySet:
    qs = mirna.objects.all()

    # substring search on mirna name
    if search:
        tokens = [t.strip() for t in search.split() if t.strip()]
        for t in tokens:
            qs = qs.filter(Q(mirna__icontains=t))

    if mirna_name:
        qs = qs.filter(mirna__icontains=mirna_name)

    # safe ordering
    allowed = {
        "mirna",
        "-mirna",
        "predicted_intersection",
        "-predicted_intersection",
        "predicted_union",
        "-predicted_union",
        "weak_experimental_evidence",
        "-weak_experimental_evidence",
        "strong_experimental_evidence",
        "-strong_experimental_evidence",
        "any_experimental_evidence",
        "-any_experimental_evidence",
    }
    if ordering not in allowed:
        ordering = "mirna"

    return qs.order_by(ordering)


def load_dataframe(**filters) -> pd.DataFrame:
    """
    Load rows matching filters into a pandas DataFrame.
    """
    qs = build_queryset(**filters)
    rows = list(
        qs.values(
            "id",
            "mirna",
            "predicted_intersection",
            "predicted_union",
            "weak_experimental_evidence",
            "strong_experimental_evidence",
            "any_experimental_evidence",
        )
    )
    df = pd.DataFrame(rows)
    return df


def filldb() -> pd.DataFrame:
    """
    Example function to query and return a sample filtered DataFrame.
    """
    # Example: find all miRNAs containing "miR"
    df_all = load_dataframe(search="miR")
    return df_all
