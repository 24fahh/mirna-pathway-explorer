from django.shortcuts import render
from django.shortcuts import redirect
from django.http import HttpResponse
from django.db.models import Q
from django.http import JsonResponse
from django.urls import reverse
from database.models import mirna, pathway

def homepage(request):
    return render(request, "homepage.html", {})


# this is for the main homepage of the site


def global_search(request):
    query = request.GET.get("q", "").strip()

    if not query:
        return redirect("mirpathdb2:homepage")

    # 1. CHECK FOR MIRNA MATCHES
    mirna_s = mirna.objects.filter(
        Q(mirna__iexact=query)
        | Q(mirna__icontains=query)
    ).first()

    if mirna_s:
        return redirect("database:mirna_detail", name=mirna_s.mirna)

    # 2. CHECK FOR PATHWAY MATCHEs
    pathway_s = pathway.objects.filter(
        Q(Pathway__iexact=query)
        | Q(Pathway__icontains=query)
    ).first()

    if pathway_s:
        return redirect("database:pathway_detail", name=pathway_s.Pathway)

    # 3. NOTHING FOUND
    return HttpResponse("Nothing found.")


# ------------------------------------
# search suggestions for ajax calls
# ------------------------------------


def search_suggest(request):
    q = request.GET.get("q", "").strip()
    results = []

    if q:
        # --- miRNA suggestions ---
        mirna_qs = mirna.objects.filter(Q(mirna__icontains=q))[:10]
        for m in mirna_qs:
            results.append(
                {
                    "type": "miRNA",
                    "label": m.mirna,  # what you show in the dropdown
                    "url": reverse("database:mirna_detail", kwargs={"name": m.mirna}),
                }
            )

        # --- Pathway suggestions ---
        pathway_qs = pathway.objects.filter(Q(Pathway__icontains=q))[:10]
        for p in pathway_qs:
            results.append(
                {
                    "type": "Pathway",
                    "label": p.Pathway,
                    "url": reverse(
                        "database:pathway_detail", kwargs={"name": p.Pathway}
                    ),
                }
            )

    return JsonResponse({"results": results})
