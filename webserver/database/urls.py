from django.urls import path
from . import views

urlpatterns = [
    path("mirna/", views.mirna_list, name="mirna_list"),
]
