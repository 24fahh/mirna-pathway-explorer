from django.urls import path 
from . import views
from homepage import views as homepage_views
from download import views as download_views

app_name = 'mirpathdb2'
urlpatterns = [  
    path('', homepage_views.homepage, name='homepage'),
    path('downloads/', download_views.downloads, name='downloads'),

]
