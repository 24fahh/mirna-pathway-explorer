from django.urls import path 
from . import views
from homepage import views as homepage_views
from downloadsapp import views as downloadsapp_views
#from database import views as database_views

app_name = 'mirpathdb2'
urlpatterns = [  
    path('', homepage_views.homepage, name='homepage'),
    path('downloads/', downloadsapp_views.downloads, name='downloads'),
  #  path('database/', database_views.mirna_page, name='mirna_page'),

]
