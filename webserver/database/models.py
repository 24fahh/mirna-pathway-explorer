from django.db import models

# Create your models here.


class SourceDatabase(models.Model):
    name = models.CharField(max_length=255, unique=True, db_index=True)

    def __str__(self):
        return self.name


class SourceEntry(models.Model):
    """Raw rows coming from the source DBs (fact table)."""

    database = models.ForeignKey(
        SourceDatabase, on_delete=models.CASCADE, related_name="entries"
    )
    mirna_str = models.CharField(max_length=255, db_index=True)  # raw name as in source
    pathway_str = models.CharField(
        max_length=500, db_index=True
    )  # raw name as in source
    # metrics from source:
    predicted_intersection = models.IntegerField(default=0)
    predicted_union = models.IntegerField(default=0)
    weak_experimental_evidence = models.IntegerField(default=0)
    strong_experimental_evidence = models.IntegerField(default=0)
    any_experimental_evidence = models.IntegerField(default=0)
    #pvalue = models.FloatField(null=True, blank=True)
    #score = models.FloatField(null=True, blank=True)
    #confidence = models.CharField(max_length=10, blank=True, default="")

    class Meta:
        indexes = [
            models.Index(fields=["database"]),
            models.Index(fields=["mirna_str"]),
            models.Index(fields=["pathway_str"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["database", "mirna_str", "pathway_str"],
                name="uniq_db_mirna_pathway_raw",
            )
        ]


class mirna(models.Model):
    mirna = models.CharField(max_length=255, db_index=True)
    predicted_intersection = models.IntegerField(default=0, db_index=True)
    predicted_union = models.IntegerField(default=0, db_index=True)
    weak_experimental_evidence = models.IntegerField(default=0, db_index=True)
    strong_experimental_evidence = models.IntegerField(default=0, db_index=True)
    any_experimental_evidence = models.IntegerField(default=0, db_index=True)
    def __str__(self):
        return self.mirna
    class Meta:
        indexes = [
            models.Index(fields=["mirna"]),
            models.Index(fields=["predicted_intersection"]),
            models.Index(fields=["predicted_union"]),
            models.Index(fields=["weak_experimental_evidence"]),
            models.Index(fields=["strong_experimental_evidence"]),
            models.Index(fields=["any_experimental_evidence"]),
        ]


class pathway(models.Model):
    Database = models.ForeignKey(
        SourceDatabase, on_delete=models.CASCADE, related_name="pathways"
    )
    Pathway= models.CharField(max_length=500, db_index=True)
    predicted_intersection = models.IntegerField(default=0, db_index=True)
    predicted_union = models.IntegerField(default=0, db_index=True)
    weak_experimental_evidence = models.IntegerField(default=0, db_index=True)
    strong_experimental_evidence = models.IntegerField(default=0, db_index=True)
    any_experimental_evidence = models.IntegerField(default=0, db_index=True)
    def __str__(self):
        return self.Pathway
    class Meta:
        indexes = [
            models.Index(fields=["Database"]),
            models.Index(fields=["Pathway"]),
            models.Index(fields=["predicted_intersection"]),
            models.Index(fields=["predicted_union"]),
            models.Index(fields=["weak_experimental_evidence"]),
            models.Index(fields=["strong_experimental_evidence"]),
            models.Index(fields=["any_experimental_evidence"]),
        ]
