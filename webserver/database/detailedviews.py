from django.http import Http404, JsonResponse
from django.views.generic import DetailView
from django.db.models import Q
from .models import mirna, pathway, mirna_target, mirna_significant_interaction

# -------------------------------------------------------------------
# CLASS-BASED VIEWS (For rendering the HTML pages)
# -------------------------------------------------------------------

class MirnaDetailView(DetailView):
    model = mirna
    template_name = "mirna_detail.html"
    slug_field = "mirna"  # Looks up based on the 'mirna' field (e.g., m-19911)
    slug_url_kwarg = "name"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["mirna"] = self.object
        return context

class PathwayDetailView(DetailView):
    model = pathway
    template_name = "pathway_detail.html"
    slug_field = "name"   # Looks up based on the pathway name
    slug_url_kwarg = "name"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["pathway"] = self.object
        return context


# -------------------------------------------------------------------
# HELPER FUNCTIONS (For DataTables)
# -------------------------------------------------------------------

def _get_datatables_paging(request):
    draw = int(request.GET.get("draw", "1"))
    start = int(request.GET.get("start", "0"))
    length = int(request.GET.get("length", "10"))
    search_value = request.GET.get("search[value]", "").strip()
    return draw, start, length, search_value

def _get_datatables_ordering(request, col_map, default):
    order_col = request.GET.get("order[0][column]", "0")
    order_dir = request.GET.get("order[0][dir]", "asc")
    order_field = col_map.get(order_col, default)
    if order_dir == "desc":
        order_field = "-" + order_field
    return order_field


# -------------------------------------------------------------------
# API VIEWS (For populating the tables in Section 3 and 5)
# -------------------------------------------------------------------

def mirna_targets_api(request, name):
    """Section 3.1: Targets Table for miRNA."""
    base_qs = mirna_target.objects.filter(mirna_str=name)
    draw, start, length, search_value = _get_datatables_paging(request)
    
    qs = base_qs
    if search_value:
        qs = qs.filter(Q(target__icontains=search_value) | Q(evidence__icontains=search_value))
    
    col_map = {"0": "target", "1": "evidence"}
    qs = qs.order_by(_get_datatables_ordering(request, col_map, default="target"))
    
    records_total, records_filtered = base_qs.count(), qs.count()
    rows = qs[start : start + length]
    data = [{"target": obj.target, "evidence": obj.evidence} for obj in rows]

    return JsonResponse({"draw": draw, "recordsTotal": records_total, "recordsFiltered": records_filtered, "data": data})


def mirna_significant_pathways_api(request, name):
    """Section 3.3: Significant Pathways for a specific miRNA."""
    base_qs = mirna_significant_interaction.objects.filter(mirna_str=name)
    draw, start, length, search_value = _get_datatables_paging(request)
    
    qs = base_qs
    if search_value:
        qs = qs.filter(Q(pathway_str__icontains=search_value))
    
    col_map = {"0": "database_str", "1": "pathway_str", "2": "evidence", "3": "hits", "4": "expected_hits", "5": "p_value"}
    qs = qs.order_by(_get_datatables_ordering(request, col_map, default="p_value"))

    records_total, records_filtered = base_qs.count(), qs.count()
    rows = qs[start : start + length]
    data = [{
        "database": obj.database_str, "pathway": obj.pathway_str, "evidence": obj.evidence,
        "hits": obj.hits, "expected_hits": obj.expected_hits, "p_value": obj.p_value, "targets": obj.targets
    } for obj in rows]

    return JsonResponse({"draw": draw, "recordsTotal": records_total, "recordsFiltered": records_filtered, "data": data})


def pathway_detail_api(request, name):
    """Section 5.1: miRNAs for a specific Pathway."""
    base_qs = mirna_significant_interaction.objects.filter(pathway_str=name)
    draw, start, length, search_value = _get_datatables_paging(request)
    
    qs = base_qs
    if search_value:
        qs = qs.filter(Q(mirna_str__icontains=search_value))
    
    col_map = {"0": "mirna_str", "1": "evidence", "2": "hits", "3": "expected_hits", "4": "p_value"}
    qs = qs.order_by(_get_datatables_ordering(request, col_map, default="p_value"))

    records_total, records_filtered = base_qs.count(), qs.count()
    rows = qs[start : start + length]
    data = [{
        "mirna": obj.mirna_str, "evidence": obj.evidence, "hits": obj.hits,
        "expected_hits": obj.expected_hits, "p_value": obj.p_value, "targets": obj.targets
    } for obj in rows]

    return JsonResponse({"draw": draw, "recordsTotal": records_total, "recordsFiltered": records_filtered, "data": data})