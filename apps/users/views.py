from django.contrib.auth import authenticate, login, logout
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.jobs.models import ProcessingJob
from apps.tools.models import Favorite
from apps.tools.serializers import FavoriteSerializer

from .serializers import JobHistorySerializer


class MyHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        jobs = ProcessingJob.objects.filter(user=request.user).order_by("-created_at")[:50]
        return Response(JobHistorySerializer(jobs, many=True).data)


class MyFavoritesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        favorites = Favorite.objects.filter(user=request.user).select_related("tool")
        return Response(FavoriteSerializer(favorites, many=True).data)

    def post(self, request):
        tool_slug = request.data.get("tool_slug")
        if not tool_slug:
            return Response({"detail": "tool_slug is required"}, status=status.HTTP_400_BAD_REQUEST)
        from apps.tools.models import Tool

        tool = Tool.objects.filter(slug=tool_slug, enabled=True).first()
        if not tool:
            return Response({"detail": "Tool not found"}, status=status.HTTP_404_NOT_FOUND)
        favorite, _ = Favorite.objects.get_or_create(user=request.user, tool=tool)
        return Response(FavoriteSerializer(favorite).data, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = request.data.get("username")
        password = request.data.get("password")
        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response({"detail": "Invalid credentials"}, status=status.HTTP_401_UNAUTHORIZED)
        login(request, user)
        return Response({"username": user.username, "role": user.role})


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)
