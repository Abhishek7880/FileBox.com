import uuid

from django.conf import settings
from django.db import models

from apps.tools.models import Tool


class ProcessingJob(models.Model):
    class Status(models.TextChoices):
        CREATED = "created", "Created"
        UPLOADING = "uploading", "Uploading"
        QUEUED = "queued", "Queued"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
        EXPIRED = "expired", "Expired"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, db_index=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, db_index=True
    )
    guest_session_key = models.CharField(max_length=40, null=True, blank=True, db_index=True)
    tool = models.ForeignKey(Tool, on_delete=models.PROTECT, db_index=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.CREATED, db_index=True
    )
    options = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(null=True, blank=True)
    celery_task_id = models.CharField(max_length=155, null=True, blank=True, db_index=True)
    progress_percent = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["tool", "status"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return f"{self.tool.slug} job {self.public_id} ({self.status})"

    def owned_by(self, request) -> bool:
        if self.user_id:
            return request.user.is_authenticated and request.user.id == self.user_id
        return bool(self.guest_session_key) and self.guest_session_key == request.session.session_key


class JobFile(models.Model):
    class Role(models.TextChoices):
        INPUT = "input", "Input"
        OUTPUT = "output", "Output"

    job = models.ForeignKey(ProcessingJob, related_name="files", on_delete=models.CASCADE, db_index=True)
    file_role = models.CharField(max_length=10, choices=Role.choices, db_index=True)
    original_filename = models.CharField(max_length=255)
    storage_key = models.CharField(max_length=500)
    content_type = models.CharField(max_length=120, blank=True)
    size_bytes = models.BigIntegerField()
    checksum_sha256 = models.CharField(max_length=64, null=True, blank=True)
    order_index = models.PositiveIntegerField(default=0)
    extra_metadata = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order_index", "id"]
        indexes = [
            models.Index(fields=["job", "file_role"]),
        ]

    def __str__(self):
        return f"{self.file_role}:{self.original_filename}"


class ToolUsage(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, db_index=True
    )
    tool = models.ForeignKey(Tool, on_delete=models.CASCADE, db_index=True)
    job = models.ForeignKey(ProcessingJob, null=True, blank=True, on_delete=models.SET_NULL)
    used_at = models.DateTimeField(auto_now_add=True, db_index=True)
    success = models.BooleanField()
    processing_time_ms = models.PositiveIntegerField(null=True, blank=True)

    def __str__(self):
        return f"{self.tool.slug} @ {self.used_at}"
