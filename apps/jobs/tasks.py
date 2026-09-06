import logging
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path

from celery import shared_task
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone

from apps.core.utils import random_object_key
from apps.jobs.models import JobFile, ProcessingJob
from apps.jobs.registry import get_handler

logger = logging.getLogger(__name__)


@shared_task(bind=True)
def process_job(self, job_id):
    try:
        job = ProcessingJob.objects.select_related("tool").get(id=job_id)
    except ProcessingJob.DoesNotExist:
        logger.error("process_job: job %s not found", job_id)
        return

    if job.status != ProcessingJob.Status.QUEUED:
        logger.warning("process_job: job %s not in QUEUED state (was %s), skipping", job_id, job.status)
        return

    job.status = ProcessingJob.Status.PROCESSING
    job.started_at = timezone.now()
    job.save(update_fields=["status", "started_at"])

    workdir = Path(tempfile.mkdtemp(prefix=f"job-{job.public_id}-"))
    start_time = timezone.now()
    try:
        input_paths = []
        for job_file in job.files.filter(file_role=JobFile.Role.INPUT).order_by("order_index", "id"):
            local_path = workdir / f"in_{job_file.id}_{job_file.original_filename}"
            with default_storage.open(job_file.storage_key, "rb") as src, open(local_path, "wb") as dst:
                shutil.copyfileobj(src, dst)
            input_paths.append(local_path)

        handler = get_handler(job.tool.slug)
        outputs = handler(input_paths, job.options, workdir)

        for index, output in enumerate(outputs):
            storage_key = random_object_key(job.public_id, output.filename)
            with open(output.path, "rb") as fh:
                default_storage.save(storage_key, ContentFile(fh.read()))
            JobFile.objects.create(
                job=job,
                file_role=JobFile.Role.OUTPUT,
                original_filename=output.filename,
                storage_key=storage_key,
                content_type=output.content_type,
                size_bytes=output.path.stat().st_size,
                order_index=index,
            )

        job.refresh_from_db()
        # A concurrent cancel() may have flipped status while we were processing.
        if job.status == ProcessingJob.Status.CANCELLED:
            return

        job.status = ProcessingJob.Status.COMPLETED
        job.progress_percent = 100
        job.completed_at = timezone.now()
        job.expires_at = timezone.now() + timedelta(hours=settings.JOB_RETENTION_HOURS)
        job.save(update_fields=["status", "progress_percent", "completed_at", "expires_at"])

        duration_ms = int((timezone.now() - start_time).total_seconds() * 1000)
        _record_usage(job, success=True, duration_ms=duration_ms)

    except Exception as exc:  # noqa: BLE001 - a tool can fail in many library-specific ways
        logger.exception("process_job: job %s failed", job_id)
        job.refresh_from_db()
        if job.status != ProcessingJob.Status.CANCELLED:
            job.status = ProcessingJob.Status.FAILED
            job.error_message = _sanitize_error(exc)
            job.completed_at = timezone.now()
            job.expires_at = timezone.now() + timedelta(hours=settings.JOB_RETENTION_HOURS)
            job.save(update_fields=["status", "error_message", "completed_at", "expires_at"])
        duration_ms = int((timezone.now() - start_time).total_seconds() * 1000)
        _record_usage(job, success=False, duration_ms=duration_ms)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def _record_usage(job, success, duration_ms):
    from apps.jobs.models import ToolUsage

    ToolUsage.objects.create(
        user=job.user,
        tool=job.tool,
        job=job,
        success=success,
        processing_time_ms=duration_ms,
    )


def _sanitize_error(exc: Exception) -> str:
    # ValueError is how tool code reports its own validation problems (bad
    # options, out-of-range pages, missing required fields) in plain,
    # self-authored text with no file paths or internals -- safe to show
    # as-is, and far more useful than the generic fallback below. Anything
    # else is a library-internal failure (corrupt file, unsupported codec,
    # etc.) that could contain paths/content, so it stays masked.
    if isinstance(exc, ValueError) and str(exc):
        return str(exc)
    return "Processing failed. The file may be corrupt, password-protected, or in an unsupported format."


@shared_task
def cleanup_expired_jobs():
    now = timezone.now()
    expired_jobs = ProcessingJob.objects.filter(
        expires_at__lte=now,
        status__in=[
            ProcessingJob.Status.COMPLETED,
            ProcessingJob.Status.FAILED,
            ProcessingJob.Status.CANCELLED,
        ],
    )
    count = 0
    for job in expired_jobs:
        for job_file in job.files.exclude(storage_key=""):
            default_storage.delete(job_file.storage_key)
            job_file.storage_key = ""
            job_file.save(update_fields=["storage_key"])
        job.status = ProcessingJob.Status.EXPIRED
        job.save(update_fields=["status"])
        count += 1
    logger.info("cleanup_expired_jobs: expired %s job(s)", count)
    return count
