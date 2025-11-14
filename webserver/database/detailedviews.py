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
    Server-side DataTables API for one pathway detail page.
    Filters SourceEntry by pathway_str = <name>.
    """
    # base queryset: all entries for this pathway
    base_qs = SourceEntry.objects.filter(pathway_str=name)

    # DataTables params
    draw = int(request.GET.get("draw", "1"))
    start = int(request.GET.get("start", "0"))
    length = int(request.GET.get("length", "10"))

    search_value = request.GET.get("search[value]", "").strip()

    qs = base_qs
    if search_value:
        qs = qs.filter(
            Q(mirna_str__icontains=search_value)
            | Q(database__name__icontains=search_value)
            | Q(pathway_str__icontains=search_value)
        )

    # ordering
    order_col = request.GET.get("order[0][column]", "0")
    order_dir = request.GET.get("order[0][dir]", "asc")

    col_map = {
        "0": "mirna_str",
        "1": "database__name",
        "2": "predicted_intersection",
        "3": "predicted_union",
        "4": "weak_experimental_evidence",
        "5": "strong_experimental_evidence",
        "6": "any_experimental_evidence",
    }
    order_field = col_map.get(order_col)
    if order_field:
        if order_dir == "desc":
            order_field = "-" + order_field
        qs = qs.order_by(order_field)

    total_count = base_qs.count()
    filtered_count = qs.count()

    page_qs = qs[start : start + length]

    data = []
    for e in page_qs:
        data.append(
            {
                "mirna": e.mirna_str,
                "database": e.database.name,
                "predicted_intersection": e.predicted_intersection,
                "predicted_union": e.predicted_union,
                "weak_experimental_evidence": e.weak_experimental_evidence,
                "strong_experimental_evidence": e.strong_experimental_evidence,
                "any_experimental_evidence": e.any_experimental_evidence,
            }
        )

    return JsonResponse(
        {
            "draw": draw,
            "recordsTotal": total_count,
            "recordsFiltered": filtered_count,
            "data": data,
        }
    )
