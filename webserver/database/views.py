# views.py
from django.http import JsonResponse
from django.shortcuts import render
from .models import mirna

# Columns we expose to the table (must match your model field names)
TABLE_COLUMNS = [
    "mirna",
    "predicted_intersection",
    "predicted_union",
    "weak_experimental_evidence",
    "strong_experimental_evidence",
    "any_experimental_evidence",
]
ALLOWED_SORTS = set(TABLE_COLUMNS)


def mirna_page(request):
    # If you don't use headers in the template, you can delete this view body
    headers = [
        ["mirna", "miRNA"],
        ["predicted_intersection", "predicted - intersection"],
        ["predicted_union", "predicted - union"],
        ["weak_experimental_evidence", "weak experimental evidence"],
        ["strong_experimental_evidence", "strong experimental evidence"],
        ["any_experimental_evidence", "any experimental evidence"],
    ]
    return render(request, "mirna_page.html", {"headers": headers})


def _parse_ordering_from_datatables(request):
    """Map DT's order[0][column]/dir to a safe Django order_by field."""
    sort_field = "created_at"
    sort_dir = "desc"

    col_idx = request.GET.get("order[0][column]")
    dir_ = request.GET.get("order[0][dir]")

    if col_idx and col_idx.isdigit():
        idx = int(col_idx)
        if 0 <= idx < len(TABLE_COLUMNS):
            candidate = TABLE_COLUMNS[idx]
            if candidate in ALLOWED_SORTS:
                sort_field = candidate

    if dir_ in ("asc", "desc"):
        sort_dir = dir_

    return f"-{sort_field}" if sort_dir == "desc" else sort_field


def mirna_api(request):
    # DataTables control params
    def _int(qs_key, default):
        try:
            return int(request.GET.get(qs_key, str(default)))
        except (TypeError, ValueError):
            return default

    draw = _int("draw", 1)
    start = _int("start", 0)
    length = _int("length", 20)
    #length = max(1, min(200, length))  # safety cap

    qs = mirna.objects.all()
    records_total = qs.count()

    # --- Global search (DataTables built-in box) ---
    # Only apply to "mirna"
    term = (request.GET.get("search[value]") or "").strip()
    if term:
        qs = qs.filter(mirna__icontains=term)

    records_filtered = qs.count()

    # Ordering & paging
    ordering = _parse_ordering_from_datatables(request)
    qs = qs.order_by(ordering)
    rows = qs.values(*TABLE_COLUMNS)[start : start + length]

    # Serialize rows (format created_at)
    data = []
    for obj in rows:
        item = dict(obj)
        data.append(item)

    return JsonResponse(
        {
            "draw": draw,
            "recordsTotal": records_total,
            "recordsFiltered": records_filtered,
            "data": data,
        }
    )


### export view :
# --- add imports ---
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

# Keep your TABLE_COLUMNS and _parse_ordering_from_datatables


def _filtered_ordered_queryset(request):
    qs = mirna.objects.all()
    term = (request.GET.get("search[value]") or "").strip()
    if term:
        qs = qs.filter(mirna__icontains=term)
    ordering = _parse_ordering_from_datatables(request)
    return qs.order_by(ordering)


def mirna_export(request, fmt: str):
    qs = _filtered_ordered_queryset(request)
    rows = list(qs.values_list(*TABLE_COLUMNS))
    headers = [
        "mirna",
        "predicted intersection",
        "predicted union",
        "weak experimental evidence",
        "strong experimental evidence",
        "any experimental evidence",
    ]

    if fmt == "csv":
        sio = StringIO()
        w = csv.writer(sio)
        w.writerow(headers)
        for r in rows:
            w.writerow(r)
        resp = HttpResponse(sio.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="mirna.csv"'
        return resp

    if fmt in ("xlsx", "excel"):
        wb = Workbook()
        ws = wb.active
        ws.append(headers)
        for r in rows:
            ws.append(list(r))
        bio = BytesIO()
        wb.save(bio)
        resp = HttpResponse(
            bio.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = 'attachment; filename="mirna.xlsx"'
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
        data = [headers] + [list(r) for r in rows]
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
        resp["Content-Disposition"] = 'attachment; filename="mirna.pdf"'
        return resp

    return HttpResponse("Unsupported format", status=400)
