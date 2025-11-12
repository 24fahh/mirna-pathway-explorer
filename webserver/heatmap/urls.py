from django.urls import path
from . import views

app_name = "heatmap"
urlpatterns = [
    path("", views.heatmap_page, name="heatmap_page"),
    path("api/", views.heatmap_api, name="heatmap_api"),
]
