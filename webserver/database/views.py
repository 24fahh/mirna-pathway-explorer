# views.py
from django.http import JsonResponse
from django.shortcuts import render
from django.db.models import Q
from django.utils.dateparse import parse_date
from .models import mirna

ALLOWED_SORTS = {"name", "organism", "category", "size", "created_at"}
TABLE_COLUMNS = ["name", "organism", "category", "size", "created_at"]


def mirna_page(request):
    headers = [
        ["name", "Name"],
        ["organism", "organism"],
        ["category", "Category"],
        ["size", "size"],
        ["created_at", "Created"],
    ]
    return render(request, "mirna_page.html", {"headers": headers})


def _base_filtered_queryset(request):
    q = mirna.objects.all()

    # Column filters (optional custom filters from your UI)
    name = request.GET.get("name") or ""
    organism = request.GET.get("organism") or ""
    category = request.GET.get("category") or ""
    min_size = request.GET.get("min_size")
    max_size = request.GET.get("max_size")
    created_at = request.GET.get("created_at") or ""

    if name:
        q = q.filter(name__icontains=name)
    if organism:
        q = q.filter(organism__icontains=organism)
    if category:
        q = q.filter(category__icontains=category)
    if min_size:
        try:
            q = q.filter(size_mb__gte=float(min_size))
        except ValueError:
            pass
    if max_size:
        try:
            q = q.filter(size_mb__lte=float(max_size))
        except ValueError:
            pass
    if created_at:
        d = parse_date(created_at)
        if d:
            q = q.filter(created_at__date=d)

    # Global search (DataTables search box)
    s = (request.GET.get("search[value]") or "").strip()
    if s:
        q = q.filter(
            Q(name__icontains=s) | Q(species__icontains=s) | Q(category__icontains=s)
        )

    return q


def _parse_ordering_from_datatables(request):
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
    try:
        draw = int(request.GET.get("draw", "1"))
    except ValueError:
        draw = 1
    try:
        start = int(request.GET.get("start", "0"))
    except ValueError:
        start = 0
    try:
        length = int(request.GET.get("length", "20"))
    except ValueError:
        length = 20

    if length < 1:
        length = 1
    if length > 200:
        length = 200  # safety cap

    records_total = mirna.objects.count()

    q = _base_filtered_queryset(request)
    records_filtered = q.count()

    ordering = _parse_ordering_from_datatables(request)
    q = q.order_by(ordering)

    end = start + length
    rows_qs = q.values(*TABLE_COLUMNS)[start:end]

    data = []
    for obj in rows_qs:
        item = dict(obj)
        ca = item.get("created_at")
        item["created_at"] = ca.isoformat() if ca else ""
        data.append(item)

    return JsonResponse(
        {
            "draw": draw,
            "recordsTotal": records_total,
            "recordsFiltered": records_filtered,
            "data": data,
        }
    )
