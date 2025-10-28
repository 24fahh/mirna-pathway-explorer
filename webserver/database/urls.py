from django.urls import path
from . import views

app_name = "database"

urlpatterns = [
    path("mirna/", views.mirna_page, name="mirna_page"),
    path("api/mirna/", views.mirna_api, name="mirna_api"),
    path("mirna/export/<str:fmt>/", views.mirna_export, name="mirna_export"),
]
