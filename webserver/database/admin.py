from django.contrib import admin
from .models import mirna, pathway, SourceDatabase

@admin.register(SourceDatabase)
class SourceDatabaseAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)

@admin.register(mirna)
class MirnaAdmin(admin.ModelAdmin):
    # Added name and database to the list
    list_display = (
        "name",
        "mirna",
        "database",
        "prediction_intersection",
        "prediction_union",
        "get_weak_evidence",
        "get_strong_evidence",
        "get_any_evidence",
    )
    # Added filters for easier navigation of bioinformatics data
    list_filter = ("database",)
    search_fields = ("name", "mirna")
    
    @admin.display(description="Weak Experimental (Calc)")
    def get_weak_evidence(self, obj):
        # Calculation: All - Strong
        return obj.validated_miRTarBase_all - obj.validated_miRTarBase_strong
    
    @admin.display(description="Strong Experimental")
    def get_strong_evidence(self, obj):
        return obj.validated_miRTarBase_strong
    
    @admin.display(description="Any Experimental")
    def get_any_evidence(self, obj):
        return obj.validated_miRTarBase_all

@admin.register(pathway)
class PathwayAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "database",
        "prediction_intersection",
        "prediction_union",
        "get_weak_evidence",
        "get_strong_evidence",
        "get_any_evidence",
    )
    list_filter = ("database",)
    search_fields = ("name",)

    @admin.display(description="Weak Experimental (Calc)")
    def get_weak_evidence(self, obj):
        return obj.validated_miRTarBase_all - obj.validated_miRTarBase_strong
    
    @admin.display(description="Strong Experimental")
    def get_strong_evidence(self, obj):
        return obj.validated_miRTarBase_strong
    
    @admin.display(description="Any Experimental")
    def get_any_evidence(self, obj):
        return obj.validated_miRTarBase_all