from django.urls import path
from . import views, detailedviews

app_name = "database"

urlpatterns = [
    #mirna centric views and APIs
    path("mirna/", views.mirna_page, name="mirna_page"),
    path("api/mirna/", views.mirna_api, name="mirna_api"),
    path("mirna/export/", views.mirna_export, name="mirna_export"),

    # miRNA detail APIs and views
    path("mirna/<str:name>/", detailedviews.MirnaDetailView.as_view(), name="mirna_detail"),
    path("api/mirna/<str:name>/targets/", detailedviews.mirna_targets_api, name="mirna_targets_api"),
    path("api/mirna/<str:name>/pathways/", detailedviews.mirna_significant_pathways_api, name="mirna_significant_pathways_api"),

    #pathways centric views and APIs
    path("pathway/", views.pathway_page, name="pathway_page"),
    path("api/pathway/", views.pathway_api, name="pathway_api"),
    path("pathway/export/", views.pathway_export, name="pathway_export"),

    #pathway detail views and APIs
    path("pathway/resolve/", detailedviews.resolve_pathway, name="resolve_pathway"),
    path("pathway/<path:pathway_id>/", detailedviews.PathwayDetailView.as_view(), name="pathway_detail"),
    path("api/pathway/<path:pathway_id>/meta/", detailedviews.pathway_detail_api, name="pathway_detail_api"),
    path("api/pathway/<path:pathway_id>/mirnas/", detailedviews.pathway_mirnas_api, name="pathway_mirnas_api"),
    

]
