from rest_framework import serializers

from apps.jobs.models import ProcessingJob


class JobHistorySerializer(serializers.ModelSerializer):
    tool_slug = serializers.CharField(source="tool.slug", read_only=True)
    tool_name = serializers.CharField(source="tool.name", read_only=True)

    class Meta:
        model = ProcessingJob
        fields = ["public_id", "tool_slug", "tool_name", "status", "created_at", "completed_at"]
