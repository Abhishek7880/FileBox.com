from django.urls import path

from . import views

urlpatterns = [
    path("jobs", views.JobListCreateView.as_view(), name="job-list-create"),
    path("jobs/<uuid:public_id>", views.JobDetailView.as_view(), name="job-detail"),
    path("jobs/<uuid:public_id>/files", views.JobFileUploadView.as_view(), name="job-upload-file"),
    path("jobs/<uuid:public_id>/start", views.JobStartView.as_view(), name="job-start"),
    path("jobs/<uuid:public_id>/result", views.JobResultView.as_view(), name="job-result"),
    path("jobs/<uuid:public_id>/cancel", views.JobCancelView.as_view(), name="job-cancel"),
]
