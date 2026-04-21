# views.py
from django.http import JsonResponse
from django.shortcuts import render, redirect
from .models import mirna, pathway 
from django.db.models import Q, F, Value
from django.db.models.functions import Greatest

from .export import export_data


# __________________________________________________________________________________________________________________
# miRNA Section: 

mirna_TABLE_COLUMNS = [
    "mirna",
    "name",
    "prediction_intersection",
    "prediction_union",
    "validated_miRTarBase_all",
    "validated_miRTarBase_strong",
]

def mirna_page(request):
    headers = [
        ["mirna", "miRNA"],
        ["prediction_intersection", "Prediction - Intersection"],
        ["prediction_union", "Prediction - Union"],
        ["weak_experimental_evidence", "Weak Experimental Evidence"],
        ["strong_experimental_evidence", "Strong Experimental Evidence"],
        ["any_experimental_evidence", "Any Experimental Evidence"],
    ]
    return render(request, "mirna_page.html", {"headers": headers})

def _parse_ordering_from_datatables_mirna(request):
    sort_field = "mirna"
    sort_dir = "desc"
    col_idx = request.GET.get("order[0][column]")
    dir_ = request.GET.get("order[0][dir]")
    
    if col_idx and col_idx.isdigit():
        idx = int(col_idx)
        mapping = {
            0: "mirna",
            1: "prediction_intersection",
            2: "prediction_union",
            3: "weak_calculated", 
            4: "validated_miRTarBase_strong",
            5: "validated_miRTarBase_all",
        }
        sort_field = mapping.get(idx, "mirna")
    
    if dir_ in ("asc", "desc"): sort_dir = dir_
    return f"-{sort_field}" if sort_dir == "desc" else sort_field

#searching and weak evidence calculation, also putting 0 instead of negative values for weak evidence to avoid confusion in the UI and exports.
def _filtered_ordered_queryset_mirna(request):
    qs = mirna.objects.annotate(
        weak_calculated=Greatest(F('validated_miRTarBase_all') - F('validated_miRTarBase_strong'), Value(0))
    )
    term = (request.GET.get("search[value]") or "").strip()
    if term:
        qs = qs.filter(
        Q(mirna__icontains=term) |
        Q(name__icontains=term)
    )
    ordering = _parse_ordering_from_datatables_mirna(request)
    return qs.order_by(ordering)


def mirna_api(request):
    draw = int(request.GET.get("draw", 1))
    start = int(request.GET.get("start", 0))
    length = int(request.GET.get("length", 20))
    
    
    qs = _filtered_ordered_queryset_mirna(request)
    records_total = mirna.objects.count()
    records_filtered = qs.count()
    
    rows = qs.values(*mirna_TABLE_COLUMNS, "weak_calculated")[start : start + length]

    data = []
    for obj in rows:
        data.append({
            "mirna": obj["mirna"],
            "name" :obj["name"], 
            "prediction_intersection": obj["prediction_intersection"],
            "prediction_union": obj["prediction_union"],
            "weak_experimental_evidence": obj["weak_calculated"],
            "strong_experimental_evidence": obj["validated_miRTarBase_strong"],
            "any_experimental_evidence": obj["validated_miRTarBase_all"],
        })
    
    return JsonResponse({"draw": draw, "recordsTotal": records_total, "recordsFiltered": records_filtered, "data": data})

def mirna_export(request):
    qs = _filtered_ordered_queryset_mirna(request)
    all_data = qs.values(*mirna_TABLE_COLUMNS, "weak_calculated")
    
    export_data_list = []
    for obj in all_data:
        export_data_list.append({
            "mirna": obj["name"],
            "prediction_intersection": obj["prediction_intersection"],
            "prediction_union": obj["prediction_union"],
            "weak_experimental_evidence": obj["weak_calculated"],
            "strong_experimental_evidence": obj["validated_miRTarBase_strong"],
            "any_experimental_evidence": obj["validated_miRTarBase_all"],
        })
    
    headers = [["mirna", "miRNA"], ["prediction_intersection", "Prediction Intersection"], ["prediction_union", "Prediction Union"], ["weak_experimental_evidence", "Weak Experimental Evidence"], ["strong_experimental_evidence", "Strong Experimental Evidence"], ["any_experimental_evidence", "Any Experimental Evidence"]]
    return export_data(request, export_data_list, headers, filename="mirna_table")

# __________________________________________________________________________________________________________________
# Pathways Section: (Updated to match the MiRNA style)

pathway_TABLE_COLUMNS = [
    "database__name",
    "name",
    "prediction_intersection",
    "prediction_union",
    "validated_miRTarBase_all",
    "validated_miRTarBase_strong",
]

def pathway_page(request):
    headers = [
        ["database", "Database"],
        ["name", "Pathway"],
        ["prediction_intersection", "Prediction - Intersection"],
        ["prediction_union", "Prediction - Union"],        
        ["weak_experimental_evidence", "Weak Experimental Evidence"],
        ["strong_experimental_evidence", "Strong Experimental Evidence"],
        ["any_experimental_evidence", "Any Experimental Evidence"],
    ]
    return render(request, "pathway_page.html", {"headers": headers})

def _parse_ordering_from_datatables_pathway(request):
    sort_field = "name"
    sort_dir = "desc"
    col_idx = request.GET.get("order[0][column]")
    dir_ = request.GET.get("order[0][dir]")
    
    if col_idx and col_idx.isdigit():
        idx = int(col_idx)
        mapping = {
            0: "database__name",
            1: "name",
            2: "prediction_intersection",
            3: "prediction_union",
            4: "weak_calculated", 
            5: "validated_miRTarBase_strong",
            6: "validated_miRTarBase_all",
        }
        sort_field = mapping.get(idx, "name")
    
    if dir_ in ("asc", "desc"): sort_dir = dir_
    return f"-{sort_field}" if sort_dir == "desc" else sort_field
def _filtered_ordered_queryset_pathway(request):

    qs = pathway.objects.select_related("database").annotate(
        weak_calculated=Greatest(
            F('validated_miRTarBase_all') - F('validated_miRTarBase_strong'),
            Value(0)
        )
    ).exclude(name__isnull=True).exclude(name__exact="")

    term = (request.GET.get("search[value]") or "").strip()
    if term:
        qs = qs.filter(
            Q(name__icontains=term) |
            Q(database__name__icontains=term)
        )

    ordering = _parse_ordering_from_datatables_pathway(request)
    return qs.order_by(ordering)

#------------------------------------------------------------
# Pathway API
#------------------------------------------------------------
def pathway_api(request):


    draw = int(request.GET.get("draw", 1))
    start = int(request.GET.get("start", 0))
    length = int(request.GET.get("length", 20))
    qs = _filtered_ordered_queryset_pathway(request)
    records_total = qs.count()
    records_filtered = qs.count()
    rows = qs.values(*pathway_TABLE_COLUMNS, "weak_calculated")[start : start + length]
    data = []
    for obj in rows:
        data.append({
            "database": obj["database__name"],
            "name": obj["name"],
            "prediction_intersection": obj["prediction_intersection"],
            "prediction_union": obj["prediction_union"],
            "weak_experimental_evidence": obj["weak_calculated"],
            "strong_experimental_evidence": obj["validated_miRTarBase_strong"],
            "any_experimental_evidence": obj["validated_miRTarBase_all"],
        })

    return JsonResponse({
        "draw": draw,
        "recordsTotal": records_total,
        "recordsFiltered": records_filtered,
        "data": data
    })

#------------------------------------------------------------
# Pathway export (Updated to match the MiRNA style)
#------------------------------------------------------------
def pathway_export(request):
    qs = _filtered_ordered_queryset_pathway(request)
    all_data = qs.values(*pathway_TABLE_COLUMNS, "weak_calculated")
    
    export_data_list = []
    for obj in all_data:
        export_data_list.append({
            "database": obj["database__name"],
            "name": obj["name"],
            "prediction_intersection": obj["prediction_intersection"],
            "prediction_union": obj["prediction_union"],
            "weak_experimental_evidence": obj["weak_calculated"],
            "strong_experimental_evidence": obj["validated_miRTarBase_strong"],
            "any_experimental_evidence": obj["validated_miRTarBase_all"],
        })
    
    headers = [["database", "Database"], ["name", "Pathway"], ["prediction_intersection", "Prediction Intersection"], ["prediction_union", "Prediction Union"], ["weak_experimental_evidence", "Weak Experimental Evidence"], ["strong_experimental_evidence", "Strong Experimental Evidence"], ["any_experimental_evidence", "Any Experimental Evidence"]]
    return export_data(request, export_data_list, headers, filename="pathway_table")


