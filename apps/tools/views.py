from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Tool
from .serializers import ToolSerializer


class ToolListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        tools = Tool.objects.filter(enabled=True)
        category = request.query_params.get("category")
        if category:
            tools = tools.filter(category=category)
        return Response(ToolSerializer(tools, many=True).data)


class ToolDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        tool = get_object_or_404(Tool, slug=slug, enabled=True)
        return Response(ToolSerializer(tool).data)
