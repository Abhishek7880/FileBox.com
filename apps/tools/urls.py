from django.urls import path

from . import views

urlpatterns = [
    path("tools", views.ToolListView.as_view(), name="tool-list"),
    path("tools/<slug:slug>", views.ToolDetailView.as_view(), name="tool-detail"),
]
