from django.contrib import admin

from .models import Favorite, Tool


@admin.register(Tool)
class ToolAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "category", "enabled", "premium_only", "max_file_size_mb")
    list_filter = ("category", "enabled", "premium_only")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "tool", "created_at")
