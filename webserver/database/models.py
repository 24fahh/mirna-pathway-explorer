from django.db import models

# Create your models here.


class mirna(models.Model):
    name = models.CharField(max_length=255, db_index=True)
    organism = models.CharField(max_length=255, db_index=True)  # aka organism
    category = models.CharField(max_length=255)
    size = models.FloatField(default=0,max_length=255, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    def __str__(self):
        return self.name


class Meta:
    indexes = [
        models.Index(fields=["name"]),
        models.Index(fields=["organism"]),
        models.Index(fields=["category"]),
        models.Index(fields=["created_at"]),
        models.Index(fields=["size"]),
    ]
