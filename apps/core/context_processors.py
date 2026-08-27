from django.conf import settings


def job_retention(request):
    return {"job_retention_hours": settings.JOB_RETENTION_HOURS}
