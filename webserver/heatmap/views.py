from django.shortcuts import render
from django.http import JsonResponse
from django.db.models import Sum

from database.models import mirna, pathway, SourceDatabase, SourceEntry


# Which numeric field do we want to show in the heatmap?
# You can map short keys to actual model fields if you like.
METRIC_FIELDS = {
    "weak": "weak_experimental_evidence",
    "strong": "strong_experimental_evidence",
    "any": "any_experimental_evidence",
    "pred_intersection": "predicted_intersection",
    "pred_union": "predicted_union",
}


def heatmap_page(request):
    databases = SourceDatabase.objects.all().order_by("name")

    # For a <select> in the template (optional, but useful)
    metric_options = [
        ("weak", "Weak experimental evidence"),
        ("strong", "Strong experimental evidence"),
        ("any", "Any experimental evidence"),
        ("pred_intersection", "Predicted intersection"),
        ("pred_union", "Predicted union"),
    ]

    return render(
        request,
        "heatmap_page.html",
        {
            "databases": databases,
            "metrics": metric_options,
        },
    )


def heatmap_api(request):
    # GET params from frontend
    db_id = request.GET.get("database_id")  # e.g. "1"
    metric_key = request.GET.get("metric", "weak")  # e.g. "weak"

    # Fallback if unknown metric key
    metric_field = METRIC_FIELDS.get(metric_key, METRIC_FIELDS["weak"])

    # Base queryset
    qs = SourceEntry.objects.all()

    # Filter by database if provided
    if db_id:
        qs = qs.filter(database_id=db_id)

    # Group by mirna_str & pathway_str and aggregate selected metric
    agg_qs = (
        qs.values("mirna_str", "pathway_str")
        .annotate(score=Sum(metric_field))
        .order_by("pathway_str", "mirna_str")
    )

    # Build list in the format your JS already expects
    data = [
        {
            "miRNA": row["mirna_str"],
            "pathway": row["pathway_str"],
            "score": row["score"],
        }
        for row in agg_qs
    ]

    return JsonResponse({"data": data})
