from django.shortcuts import render
from django.core.paginator import Paginator
from django.utils.dateparse import parse_date
from .models import mirna

ALLOWED_SORTS = {"name", "size", "category", "organism", "created_at"}


def mirna_list(request):
    q = mirna.objects.all()

    # Filters
    name = request.GET.get("name", "")
    size = request.GET.get("size", "")
    category = request.GET.get("category", "")
    organism = request.GET.get("organism", "")
    created_at = request.GET.get("created_at", "")

    if name:
        q = q.filter(name__icontains=name)
    if size:
        q = q.filter(size=size)
    if category:
        q = q.filter(category__icontains=category)
    if organism:
        q = q.filter(organism__icontains=organism)
    if created_at:
        d = parse_date(created_at)
        if d:
            q = q.filter(created_at__date=d)

    # Sorting
    sort = request.GET.get("sort", "created_at")
    order = request.GET.get("order", "desc")

    if sort not in ALLOWED_SORTS:
        sort = "created_at"

    if order == "desc":
        sort = "-" + sort

    q = q.order_by(sort)

    # Pagination
    paginator = Paginator(q, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    # Prepare headers (this is where your `.split()` idea belongs)
    header_string = (
        "name:Name,organism:Organism,category:Category,size:Size,created_at:Created"
    )
    headers = [h.split(":") for h in header_string.split(",")]

    # Example result:
    # headers = [["name", "Name"], ["organism", "Organism"], ...]

    return render(
        request,
        "base_database.html",
        {
            "page_obj": page_obj,
            "headers": headers,  # pass split headers to template
            "params": request.GET,
            "current_sort": request.GET.get("sort", "created_at"),
            "current_order": request.GET.get("order", "desc"),
        },
    )
