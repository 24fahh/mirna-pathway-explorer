from django.shortcuts import render
from django.http import JsonResponse
import pandas as pd
import numpy as np

# Create your views here.

def heatmap_page(request):
    return render(request, "heatmap_page.html")


def heatmap_api(request):
    # Example dummy data
    mirnas = ["miR-21", "miR-34a", "miR-155"]
    pathways = ["Apoptosis", "Cell cycle", "MAPK signaling"]
    data = np.random.rand(len(pathways), len(mirnas)) * 5  # enrichment scores

    df = pd.DataFrame(data, index=pathways, columns=mirnas)
    heatmap_data = df.reset_index().melt(
        id_vars="index", var_name="miRNA", value_name="score"
    )
    heatmap_data.rename(columns={"index": "pathway"}, inplace=True)

    return JsonResponse({"data": heatmap_data.to_dict(orient="records")})
