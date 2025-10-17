from django.shortcuts import render

# Create your views here.

def downloads(request):
    return render(request, 'base_downloads.html')