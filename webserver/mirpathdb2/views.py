from django.shortcuts import render

def index(request):
    return render(request, 'index.html', {})
def base(request):
    return render(request, 'base.html', {})

def sidebar(request):
    return render(request, 'sidebar.html', {})

def base2(request):
    return render(request, 'base2.html', {})    