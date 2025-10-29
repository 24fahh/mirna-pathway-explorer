from django.contrib import admin
from .models import mirna


@admin.register(mirna)
class MirnaAdmin(admin.ModelAdmin):
    list_display = (
        "mirna",
        "predicted_intersection",
        "predicted_union",
        "weak_experimental_evidence",
        "strong_experimental_evidence",
        "any_experimental_evidence",
    )
    search_field = ("mirna",)

