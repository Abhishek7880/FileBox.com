from django.urls import path

from . import views

urlpatterns = [
    path("me/history", views.MyHistoryView.as_view(), name="me-history"),
    path("me/favorites", views.MyFavoritesView.as_view(), name="me-favorites"),
    path("auth/login", views.LoginView.as_view(), name="auth-login"),
    path("auth/logout", views.LogoutView.as_view(), name="auth-logout"),
]
