from datetime import timedelta

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

from apps.jobs.models import JobFile, ProcessingJob
from apps.jobs.tasks import cleanup_expired_jobs


@pytest.mark.django_db
def test_cleanup_deletes_blob_and_marks_expired(pdf_merge_tool):
    job = ProcessingJob.objects.create(
        tool=pdf_merge_tool,
        guest_session_key="sess-x",
        status=ProcessingJob.Status.COMPLETED,
        expires_at=timezone.now() - timedelta(hours=1),
    )
    storage_key = f"jobs/{job.public_id}/output.pdf"
    default_storage.save(storage_key, ContentFile(b"%PDF-1.4 fake"))
    job_file = JobFile.objects.create(
        job=job,
        file_role=JobFile.Role.OUTPUT,
        original_filename="output.pdf",
        storage_key=storage_key,
        size_bytes=13,
    )

    assert default_storage.exists(storage_key)

    count = cleanup_expired_jobs()

    assert count == 1
    job.refresh_from_db()
    job_file.refresh_from_db()
    assert job.status == ProcessingJob.Status.EXPIRED
    assert job_file.storage_key == ""
    assert not default_storage.exists(storage_key)


@pytest.mark.django_db
def test_cleanup_ignores_jobs_not_yet_expired(pdf_merge_tool):
    ProcessingJob.objects.create(
        tool=pdf_merge_tool,
        guest_session_key="sess-y",
        status=ProcessingJob.Status.COMPLETED,
        expires_at=timezone.now() + timedelta(hours=1),
    )

    count = cleanup_expired_jobs()

    assert count == 0
