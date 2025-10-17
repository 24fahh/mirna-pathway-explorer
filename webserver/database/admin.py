from django.contrib import admin
from .models import mirna


@admin.register(mirna)
class MirnaAdmin(admin.ModelAdmin):
    list_display = ("name", "organism", "category", "size", "created_at")
    search_fields = ("name", "organism", "category")
    list_filter = ("organism", "category")
