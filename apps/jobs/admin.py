from django.contrib import admin

from .models import JobFile, ProcessingJob, ToolUsage


class JobFileInline(admin.TabularInline):
    model = JobFile
    extra = 0
    readonly_fields = ("original_filename", "file_role", "size_bytes", "storage_key", "created_at")


@admin.register(ProcessingJob)
class ProcessingJobAdmin(admin.ModelAdmin):
    list_display = ("public_id", "tool", "status", "user", "progress_percent", "created_at")
    list_filter = ("status", "tool")
    search_fields = ("public_id",)
    inlines = [JobFileInline]


@admin.register(ToolUsage)
class ToolUsageAdmin(admin.ModelAdmin):
    list_display = ("tool", "user", "success", "processing_time_ms", "used_at")
    list_filter = ("tool", "success")
