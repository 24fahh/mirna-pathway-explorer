from django.urls import path
from . import views
from . import mirnadetailedview
from . import pathwaydetailedview

app_name = "database"

urlpatterns = [
    #mirna centric views and APIs
    path("mirna/", views.mirna_page, name="mirna_page"),
    path("api/mirna/", views.mirna_api, name="mirna_api"),
    path("mirna/export/", views.mirna_export, name="mirna_export"),


    #pathways centric views and APIs
    path("pathway/", views.pathway_page, name="pathway_page"),
    path("api/pathway/", views.pathway_api, name="pathway_api"),
    path("pathway/export/", views.pathway_export, name="pathway_export"),

    # miRNA detail APIs and views
    path("mirna/<str:name>/", mirnadetailedview.MirnaDetailView.as_view(), name="mirna_detail"),
    path("mirna/<str:name>/api/targets/", mirnadetailedview.mirna_targets_api, name="mirna_targets_api"),
    path("mirna/<str:name>/api/pathways/", mirnadetailedview.mirna_significant_pathways_api, name="mirna_significant_pathways_api"),
    path("mirna/<str:name>/export/targets/", mirnadetailedview.mirna_targets_export, name="mirna_targets_export"),
    path("mirna/<str:name>/export/pathways/", mirnadetailedview.mirna_pathways_export, name="mirna_pathways_export"),


    #pathway detail views and APIs
    path("pathway/resolve/", pathwaydetailedview.resolve_pathway, name="resolve_pathway"),
    path("pathway/<str:pathway>/",pathwaydetailedview.PathwayDetailView.as_view(),name="pathway_detail",),
    path("pathway/<str:pathway>/api/mirnas/",pathwaydetailedview.pathway_mirnas_api,name="pathway_mirnas_api",),
    path("pathway/<str:pathway>/export/", pathwaydetailedview.pathway_mirnas_export, name="pathway_mirnas_export"),

]
