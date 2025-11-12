from django.shortcuts import render




def homepage(request):
    return render(request, "base.html", {})


# this is for the main homepage of the site
