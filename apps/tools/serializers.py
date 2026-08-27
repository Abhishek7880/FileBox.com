from rest_framework import serializers

from .models import Favorite, Tool


class ToolSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tool
        fields = [
            "slug",
            "name",
            "category",
            "description",
            "premium_only",
            "max_file_size_mb",
            "allowed_extensions",
        ]


class FavoriteSerializer(serializers.ModelSerializer):
    tool = ToolSerializer(read_only=True)

    class Meta:
        model = Favorite
        fields = ["id", "tool", "created_at"]
