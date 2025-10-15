from django.urls import path
from . import views
from homepage import views as homepage_views

app_name = 'mirpathdb2'
urlpatterns = [
    path('index', views.index, name='index'),
    path('homepage', homepage_views.homepage, name='homepage'),
    path('sidebar', views.sidebar, name='sidebar'),
    path('base', views.base, name='base'),
    path('', views.base2, name='base2'),
]
