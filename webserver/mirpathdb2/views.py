from django.shortcuts import render




def homepage(request):
    return render(request, "homepage.html", {})


# this is for the main homepage of the site
