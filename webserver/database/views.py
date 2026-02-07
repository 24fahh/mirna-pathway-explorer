# views.py
from django.http import JsonResponse
from django.shortcuts import render, redirect
from .models import mirna, pathway 
from django.db.models import Q, F, Value
from django.db.models.functions import Greatest

import csv
from io import BytesIO, StringIO
from django.http import HttpResponse
from openpyxl import Workbook  # pip install openpyxl
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
)  # pip install reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4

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
            3: "weak_calculated", # Matches the annotation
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
            "name" :obj["name"],  # Assuming 'name' field exists for human-readable name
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
            "mirna": obj["mirna"],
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


# ________________________________________________________________________________________________________________
# export data


def export_data(request, data_source, headers, filename):
    """
    Export data to CSV, Excel, or PDF.
    
    Args:
        data_source: Either a QuerySet or a list of dictionaries
        headers: List of [field_name, display_label] pairs
        filename: Base filename for the export
    """
    fmt = request.GET.get("format", "csv").lower()
    col_names = [h[0] for h in headers]
    col_labels = [h[1] for h in headers]
    
    # Handle both QuerySet and list of dicts
    if hasattr(data_source, 'values_list'):
        # It's a QuerySet
        rows = list(data_source.values_list(*col_names))
    else:
        # It's a list of dictionaries
        rows = []
        for item in data_source:
            row = [item.get(col, '') for col in col_names]
            rows.append(row)
    
    if fmt == "csv":
        sio = StringIO()
        w = csv.writer(sio)
        w.writerow(col_labels)
        for r in rows:
            w.writerow(r)
        resp = HttpResponse(sio.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
        return resp
    
    if fmt in ("xlsx", "excel"):
        wb = Workbook()
        ws = wb.active
        ws.append(col_labels)
        for r in rows:
            ws.append(list(r))
        bio = BytesIO()
        wb.save(bio)
        resp = HttpResponse(
            bio.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = f'attachment; filename="{filename}.xlsx"'
        return resp
    
    if fmt == "pdf":
        bio = BytesIO()
        doc = SimpleDocTemplate(
            bio,
            pagesize=A4,
            leftMargin=24,
            rightMargin=24,
            topMargin=24,
            bottomMargin=24,
        )
        data = [col_labels] + [list(r) for r in rows]
        tbl = Table(data, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6eaf2")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0c1420")),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c8d0e0")),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#f8f9fb")],
                    ),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        doc.build([tbl])
        resp = HttpResponse(bio.getvalue(), content_type="application/pdf")
        resp["Content-Disposition"] = f'attachment; filename="{filename}.pdf"'
        return resp
    
    return HttpResponse("Unsupported format", status=400)