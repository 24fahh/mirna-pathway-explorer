from django.db.models import Q, Value, IntegerField, Case, When, F
from django.shortcuts import render, redirect
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from database.models import mirna, pathway
from django.db.models.functions import Coalesce, Length
import json
from pathlib import Path
from functools import lru_cache
from django.conf import settings

#homepage function
def homepage(request):
    return render(request, "homepage.html", {})

#helper functions for mapping to pathway details.
@lru_cache(maxsize=1)
def _load_pathway_name_map():
    # TODO: set this to your real folder(s)
    # e.g. /app/data/significant_by_pathway or wherever you write the json
    base_dirs = [
        Path(getattr(settings, "SIGNIFICANT_PATHWAYS_DIR") / "hsa"),  
        Path(getattr(settings, "SIGNIFICANT_PATHWAYS_DIR") / "mmu"),  # adjust if needed (or remove)
    ]

    merged = {}
    for d in base_dirs:
        fp = d / "_pathway_map.json"
        if fp.exists():
            merged.update(json.loads(fp.read_text()))
    return merged

def _pathway_real_id_from_name(name: str):
    if not name:
        return None
    mp = _load_pathway_name_map()
    items = mp.get(name)
    if not items:
        return None
    return items[0].get("pathway_id")




#global search function 
def global_search(request):
    query = request.GET.get("q", "").strip()
    if not query:
        return redirect("mirpathdb2:homepage")

    # 1) miRNA (match by id OR name)
    mirna_s = mirna.objects.filter(
        Q(mirna__iexact=query) |
        Q(name__iexact=query) |
        Q(mirna__icontains=query) |
        Q(name__icontains=query)
    ).first()
    if mirna_s:
        return redirect("database:mirna_detail", name=mirna_s.mirna)

    # 2) Pathway (match by name, exclude unnamed)
    pathway_s = pathway.objects.exclude(name__isnull=True).exclude(name__exact="").filter( Q(name__iexact=query) | Q(name__icontains=query)).first()
    
    if pathway_s:
        real_id = _pathway_real_id_from_name(pathway_s.name)
        if real_id:
            return redirect("database:pathway_detail", pathway_id=real_id)

        return HttpResponse("Nothing found.")


def search_suggest(request):
    q = request.GET.get("q", "").strip()
    results = []

    if q:
        # --- miRNA suggestions (contains search + shortest first) ---
        mirna_qs = (
            mirna.objects.annotate(
                display_name=Coalesce("name", "mirna"),
            )
            .filter(
                Q(mirna__icontains=q) | Q(name__icontains=q)
            )
            .annotate(
                rank=Case(
                    When(mirna__iexact=q, then=Value(0)),
                    When(name__iexact=q, then=Value(0)),
                    When(mirna__istartswith=q, then=Value(1)),
                    When(name__istartswith=q, then=Value(1)),
                    default=Value(2),
                    output_field=IntegerField(),
                ),
                display_len=Length("display_name"),
            )
            .order_by("rank", "display_len", "display_name")[:10]
        )

        for m in mirna_qs:
            results.append({
                "type": "miRNA",
                "label": (m.display_name or "").strip(),  # shows ONLY name (fallback to id if name is null)
                "url": reverse("database:mirna_detail", kwargs={"name": m.mirna}),
            })


        # pathway suggestions (name, exclude empty)
        pathway_qs = pathway.objects.exclude(name__isnull=True).exclude(name__exact="").filter(
            Q(name__icontains=q)
        )[:10]
        for p in pathway_qs:
            real_id = _pathway_real_id_from_name(p.name)
            if not real_id:
                continue  # skip if we can't resolve to a real pathway ID 
            results.append({
                "type": "Pathway",
                "label": p.name,
                "url": reverse("database:pathway_detail", kwargs={"pathway_id": real_id}),
            })

    return JsonResponse({"results": results})
