from django.conf import settings
from django.db import models


class Tool(models.Model):
    class Category(models.TextChoices):
        PDF = "pdf", "PDF"
        IMAGE = "image", "Image"
        OCR = "ocr", "OCR"
        OFFICE = "office", "Office"
        GENERAL = "general", "General"

    slug = models.SlugField(unique=True, db_index=True)
    name = models.CharField(max_length=120)
    category = models.CharField(max_length=20, choices=Category.choices, db_index=True)
    description = models.TextField(blank=True)
    enabled = models.BooleanField(default=True, db_index=True)
    premium_only = models.BooleanField(default=False)
    max_file_size_mb = models.PositiveIntegerField(default=25)
    allowed_extensions = models.JSONField(default=list)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "name"]

    def __str__(self):
        return self.name


class Favorite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_index=True)
    tool = models.ForeignKey(Tool, on_delete=models.CASCADE, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "tool")

    def __str__(self):
        return f"{self.user} -> {self.tool}"
