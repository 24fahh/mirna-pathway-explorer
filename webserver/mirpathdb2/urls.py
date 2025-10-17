from django.urls import path 
from . import views
from homepage import views as homepage_views
from downloads import views as downloads_views

app_name = 'mirpathdb2'
urlpatterns = [  
    path('', homepage_views.homepage, name='homepage'),
    path('downloads/', downloads_views.downloads, name='downloads'),

]
