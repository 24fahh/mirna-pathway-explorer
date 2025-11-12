from django.db import models

# Create your models here.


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
    Database = models.CharField(max_length=255, db_index=True)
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
