from django.http import Http404, JsonResponse
from django.views.generic import DetailView
from django.db.models import Q
from .models import mirna
from .models import pathway
from .models import SourceEntry


class MirnaDetailView(DetailView):
    model = mirna
    template_name = "mirna_detail.html"

    slug_field = "mirna"
    slug_url_kwarg = "name"


    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
 
        context["mirna"] = self.object
        return context


def _get_datatables_paging(request):
    """Read common DataTables pagination params."""
    draw = int(request.GET.get("draw", "1"))
    start = int(request.GET.get("start", "0"))
    length = int(request.GET.get("length", "10"))
    search_value = request.GET.get("search[value]", "").strip()
    return draw, start, length, search_value


def _get_datatables_ordering(request, col_map, default):
    """Return Django ordering string based on DataTables params."""
    order_col = request.GET.get("order[0][column]", "0")
    order_dir = request.GET.get("order[0][dir]", "asc")

    order_field = col_map.get(order_col, default)
    if order_dir == "desc":
        order_field = "-" + order_field
    return order_field


# -------------------------------------------------------------------
# 1) miRNA targets table
# -------------------------------------------------------------------


def mirna_targets_api(request, name):
    """
    Server-side DataTables API for the 'Targets' table on the miRNA detail page.

    Columns (front-end):
      0: Target
      1: Evidence
    """
    # Base queryset: all target rows for this miRNA
    # Assumptions:
    #   SourceEntry has fields:
    #       - mirna (FK to Mirna) with `name`
    #       - target (CharField)
    #       - evidence (CharField)
    base_qs = SourceEntry.objects.filter(mirna__str=name)

    draw, start, length, search_value = _get_datatables_paging(request)

    qs = base_qs
    if search_value:
        qs = qs.filter(
            Q(target__icontains=search_value)
            | Q(evidence__icontains=search_value)
        )

    # Ordering
    col_map = {
        "0": "target",
        "1": "evidence",
    }
    order_field = _get_datatables_ordering(request, col_map, default="target")
    qs = qs.order_by(order_field)

    # Counts before slicing
    records_total = base_qs.count()
    records_filtered = qs.count()

    # Pagination slice
    qs = qs[start : start + length]

    data = [
        {
            "target": obj.target,
            "evidence": obj.evidence,
        }
        for obj in qs
    ]

    return JsonResponse(
        {
            "draw": draw,
            "recordsTotal": records_total,
            "recordsFiltered": records_filtered,
            "data": data,
        }
    )


# -------------------------------------------------------------------
# 2) miRNA significant pathways table
# -------------------------------------------------------------------


def mirna_pathways_api(request, name):
    """
    Server-side DataTables API for the 'Significant pathways' table
    on the miRNA detail page.

    Columns (front-end):
      0: Database
      1: Pathway
      2: Evidence
      3: Hits
      4: Expected hits
      5: P-value
      6: Targets
    """
    # Base queryset: all enrichment rows for this miRNA
    # Assumptions about SourceEntry:
    #   - mirna_str               (CharField, miRNA name)
    #   - database (FK)           with `.name`
    #   - pathway_str             (CharField)
    #   - evidence_level          (CharField)
    #   - hits                    (IntegerField)
    #   - expected_hits           (FloatField)
    #   - p_value                 (FloatField)
    #   - targets_str             (TextField, comma-separated genes)
    base_qs = SourceEntry.objects.filter(mirna_str=name)

    draw, start, length, search_value = _get_datatables_paging(request)

    qs = base_qs
    if search_value:
        qs = qs.filter(
            Q(database__name__icontains=search_value)
            | Q(pathway_str__icontains=search_value)
            | Q(evidence_level__icontains=search_value)
            | Q(targets_str__icontains=search_value)
        )

    # Ordering
    col_map = {
        "0": "database__name",
        "1": "pathway_str",
        "2": "evidence_level",
        "3": "hits",
        "4": "expected_hits",
        "5": "p_value",
        "6": "targets_str",
    }
    order_field = _get_datatables_ordering(request, col_map, default="database__name")
    qs = qs.order_by(order_field)

    records_total = base_qs.count()
    records_filtered = qs.count()

    qs = qs[start : start + length]

    data = [
        {
            "database": obj.database.name,
            "pathway": obj.pathway_str,
            "evidence": obj.evidence_level,
            "hits": obj.hits,
            "expected": obj.expected_hits,
            "pvalue": obj.p_value,
            "targets": obj.targets_str,
        }
        for obj in qs
    ]

    return JsonResponse(
        {
            "draw": draw,
            "recordsTotal": records_total,
            "recordsFiltered": records_filtered,
            "data": data,
        }
    )


# --------------------------------------------------------------------------------------------------------
# pathway detail view
"""------------------------------------------------------------------------------------------------------"""
class PathwayDetailView(DetailView):
    template_name = "pathway_detail.html"
    model = pathway

    def get_object(self):
        name = self.kwargs["name"]  # from /pathway/<str:name>/
        obj = pathway.objects.filter(Pathway=name).first()  # pick the first match
        if obj is None:
            raise Http404("Pathway not found.")
        return obj

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # use the aggregated pathway name to filter raw source entries
        pw_name = self.object.Pathway
        context["entries"] = SourceEntry.objects.filter(pathway_str=pw_name)
        return context


def pathway_detail_api(request, name):
    """
    Server-side DataTables API for the detailed pathway page.
    Returns all miRNA–evidence combinations for a given pathway.
    """

    # Base queryset: pathway name matches
    qs_base = mirna.objects.filter(pathway__Pathway=name)

    # DataTables parameters
    draw = int(request.GET.get("draw", "1"))
    start = int(request.GET.get("start", "0"))
    length = int(request.GET.get("length", "15"))
    search_value = request.GET.get("search[value]", "").strip()

    qs = qs_base

    # Searching
    if search_value:
        qs = qs.filter(
            Q(mirna__name__icontains=search_value)
            | Q(evidence_type__icontains=search_value)
            | Q(evidence_subset__icontains=search_value)
            | Q(targets_text__icontains=search_value)
        )

    # Ordering
    order_col = request.GET.get("order[0][column]", "0")
    order_dir = request.GET.get("order[0][dir]", "asc")

    # Column index → model field mapping
    col_map = {
        "0": "mirna__name",
        "1": "evidence_type",  # Evidence column (ordering by type only, fine)
        "2": "hits",
        "3": "expected_hits",
        "4": "p_value",
        "5": "targets_text",
    }

    order_field = col_map.get(order_col)
    if order_field:
        if order_dir == "desc":
            order_field = "-" + order_field
        qs = qs.order_by(order_field)

    # Total + filtered counts
    total_count = qs_base.count()
    filtered_count = qs.count()

    # Pagination
    qs_page = qs[start : start + length]

    # Build JSON rows
    data = []
    for row in qs_page:

        evidence = f"{row.evidence_type} ({row.evidence_subset})"

        data.append(
            {
                "mirna": row.mirna.name,
                "evidence": evidence,
                "hits": row.hits,
                "expected_hits": row.expected_hits,
                "p_value": row.p_value,
                "targets": row.targets_text,
            }
        )

    # Return DataTables response
    return JsonResponse(
        {
            "draw": draw,
            "recordsTotal": total_count,
            "recordsFiltered": filtered_count,
            "data": data,
        }
    )
