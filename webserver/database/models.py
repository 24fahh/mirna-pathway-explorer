from django.db import models

# Create your models here.

class mirna(models.Model):
    name = models.CharField(max_length=100)
    size = models.IntegerField()
    category = models.CharField(max_length=50) 
    sequence = models.TextField()
    organism = models.CharField(max_length=100)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name