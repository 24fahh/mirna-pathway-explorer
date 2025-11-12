from django.urls import path
from . import views


# from database import views as database_views

app_name = "downloadsapp"
urlpatterns = [

    path("", views.downloads, name="downloads"),

]
