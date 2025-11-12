from django.urls import path
from . import views

app_name = "database"

urlpatterns = [
    path("mirna/", views.mirna_page, name="mirna_page"),
    path("api/mirna/", views.mirna_api, name="mirna_api"),
    path("mirna/export/", views.mirna_export, name="mirna_export"),
    path("pathway/", views.pathway_page, name="pathway_page"),
    path("api/pathway/", views.pathway_api, name="pathway_api"),
    path("pathway/export/", views.pathway_export, name="pathway_export"),
]
