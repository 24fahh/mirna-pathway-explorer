from django.db import models

class SourceDatabase(models.Model):
    """Stores sources like miRCarta, GO_MF, GO_BP, etc."""
    name = models.CharField(max_length=255, unique=True, db_index=True)
    
    def __str__(self):
        return self.name


# =====================================================================
# MAIN VIEW MODELS (Sections 2.2 and 4.1)
# =====================================================================

class mirna(models.Model):
    """
    Data for Section 2.2: miRNA-centric view.
    Maps to mirnas/hsa.json and mirnas/mmu.json
    """
    mirna = models.CharField(max_length=255, db_index=True) # Identifier (e.g., m-19911)
    name = models.CharField(max_length=255, db_index=True)  # Display Name
    database = models.ForeignKey(SourceDatabase, on_delete=models.CASCADE, related_name="mirnas")
    
    # Aggregated statistics provided directly in the JSON
    prediction_intersection = models.IntegerField(default=0)
    prediction_union = models.IntegerField(default=0)
    validated_miRTarBase_all = models.IntegerField(default=0)
    validated_miRTarBase_strong = models.IntegerField(default=0)

    class Meta:
        # Prevents duplicate entries if you run the import twice
        unique_together = ('mirna', 'database')

    def __str__(self):
        return f"{self.name} ({self.database.name})"


class pathway(models.Model):
    """
    Data for Section 4.1: Pathway-centric view.
    Maps to pathways/hsa.json and pathways/mmu.json
    """
    name = models.CharField(max_length=500, db_index=True)
    database = models.ForeignKey(SourceDatabase, on_delete=models.CASCADE, related_name="pathways")

    # Aggregated statistics (number of significant miRNAs per category)
    prediction_intersection = models.IntegerField(default=0)
    prediction_union = models.IntegerField(default=0)
    validated_miRTarBase_all = models.IntegerField(default=0)
    validated_miRTarBase_strong = models.IntegerField(default=0)

    class Meta:
        unique_together = ('name', 'database')

    def __str__(self):
        return f"{self.name} ({self.database.name})"


# =====================================================================
# DETAILED VIEW MODELS (Sections 3 and 5)
# =====================================================================

class mirna_target(models.Model):
    """
    Data for Section 3.1: Targets Table for miRNA.
    Maps to JSON files in /targets/
    """
    mirna_str = models.CharField(max_length=255, db_index=True) # The miRNA this target belongs to
    target = models.CharField(max_length=255, db_index=True)    # Gene name
    evidence = models.CharField(max_length=255)                # Confidence level

    def __str__(self):
        return f"{self.target} (target of {self.mirna_str})"


class mirna_significant_interaction(models.Model):
    """
    Combined model for Sections 3.3 and 5.1.
    Stores the specific relationship statistics between a miRNA and a Pathway.
    Maps to JSON files in /significant_mirnas/
    """
    mirna_str = models.CharField(max_length=255, db_index=True)
    pathway_str = models.CharField(max_length=500, db_index=True)
    database_str = models.CharField(max_length=255) # Originating database name
    evidence = models.CharField(max_length=255)
    hits = models.IntegerField()
    expected_hits = models.FloatField()
    p_value = models.FloatField(db_index=True)
    targets = models.TextField() # Comma-separated or text list of targets involved in this interaction

    class Meta:
        verbose_name = "miRNA Pathway Interaction"
        # Indexing for both Detailed views: miRNA detail (3.3) and Pathway detail (5.1)
        indexes = [
            models.Index(fields=["mirna_str", "p_value"]),
            models.Index(fields=["pathway_str", "p_value"]),
        ]

    def __str__(self):
        return f"{self.mirna_str} - {self.pathway_str}"