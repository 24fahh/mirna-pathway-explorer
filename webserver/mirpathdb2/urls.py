from django.urls import path 
from . import views

# from database import views as database_views

app_name = 'mirpathdb2'
urlpatterns = [
    path("", views.homepage, name="homepage"),
    path("search/", views.global_search, name="global_search"),
    path("search/suggest/", views.search_suggest, name="search_suggest"),
]
