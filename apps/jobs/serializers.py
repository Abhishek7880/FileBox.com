from rest_framework import serializers

from .models import JobFile, ProcessingJob


class JobFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = JobFile
        fields = [
            "id",
            "file_role",
            "original_filename",
            "content_type",
            "size_bytes",
            "order_index",
            "extra_metadata",
            "created_at",
        ]


class ProcessingJobSerializer(serializers.ModelSerializer):
    files = JobFileSerializer(many=True, read_only=True)
    tool_slug = serializers.CharField(source="tool.slug", read_only=True)

    class Meta:
        model = ProcessingJob
        fields = [
            "public_id",
            "tool_slug",
            "status",
            "options",
            "error_message",
            "progress_percent",
            "created_at",
            "started_at",
            "completed_at",
            "expires_at",
            "files",
        ]
        read_only_fields = fields


class CreateJobSerializer(serializers.Serializer):
    tool_slug = serializers.SlugField()
    options = serializers.JSONField(required=False, default=dict)
