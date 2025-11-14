from django.urls import path
from . import views, detailedviews

app_name = "database"

urlpatterns = [
    path("mirna/", views.mirna_page, name="mirna_page"),
    path("api/mirna/", views.mirna_api, name="mirna_api"),
    path("mirna/export/", views.mirna_export, name="mirna_export"),
    path(
        "mirna/<str:name>/",
        detailedviews.MirnaDetailView.as_view(),
        name="mirna_detail",
    ),
    path("pathway/", views.pathway_page, name="pathway_page"),
    path("api/pathway/", views.pathway_api, name="pathway_api"),
    path("pathway/export/", views.pathway_export, name="pathway_export"),
    path(
        "pathway/<str:name>/",
        detailedviews.PathwayDetailView.as_view(),
        name="pathway_detail",
    ),
    path("api/pathway/<str:name>/",detailedviews.pathway_detail_api,name="pathway_detail_api",),
]
