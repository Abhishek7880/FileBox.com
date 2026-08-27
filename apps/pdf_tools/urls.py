from django.urls import path

from . import views

urlpatterns = [
    path("jobs/<uuid:public_id>/pdf-text-spans", views.PdfTextSpansView.as_view(), name="pdf-text-spans"),
]
