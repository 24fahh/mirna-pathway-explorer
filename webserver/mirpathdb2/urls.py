from django.urls import path 
from . import views

from downloadsapp import views as downloadsapp_views
#from database import views as database_views

app_name = 'mirpathdb2'
urlpatterns = [  
    path('', views.homepage, name='homepage'),


]
