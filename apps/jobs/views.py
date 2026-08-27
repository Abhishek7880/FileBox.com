import io

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.storage import validate_extension, validate_magic_bytes, validate_size
from apps.core.utils import random_object_key
from apps.tools.models import Tool

from .models import JobFile, ProcessingJob
from .permissions import IsJobOwnerOrGuestSession
from .serializers import CreateJobSerializer, ProcessingJobSerializer
from .signing import make_download_token, read_download_token
from .tasks import process_job


def _ensure_session(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


class JobOwnedMixin:
    permission_classes = [AllowAny]

    def get_job(self, request, public_id):
        job = get_object_or_404(ProcessingJob, public_id=public_id)
        if not job.owned_by(request):
            raise Http404
        return job


class JobListCreateView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = CreateJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tool = get_object_or_404(Tool, slug=serializer.validated_data["tool_slug"], enabled=True)

        job = ProcessingJob.objects.create(
            user=request.user if request.user.is_authenticated else None,
            guest_session_key=None if request.user.is_authenticated else _ensure_session(request),
            tool=tool,
            options=serializer.validated_data.get("options") or {},
            ip_address=request.META.get("REMOTE_ADDR"),
        )
        return Response(ProcessingJobSerializer(job).data, status=status.HTTP_201_CREATED)


class JobDetailView(JobOwnedMixin, APIView):
    def get(self, request, public_id):
        job = self.get_job(request, public_id)
        return Response(ProcessingJobSerializer(job).data)

    def delete(self, request, public_id):
        job = self.get_job(request, public_id)
        for job_file in job.files.exclude(storage_key=""):
            default_storage.delete(job_file.storage_key)
        job.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class JobFileUploadView(JobOwnedMixin, APIView):
    def post(self, request, public_id):
        job = self.get_job(request, public_id)
        if job.status != ProcessingJob.Status.CREATED:
            raise DRFValidationError("Files can only be attached before the job is started.")

        upload = request.FILES.get("file")
        if not upload:
            raise DRFValidationError("No file provided (expected multipart field 'file').")

        try:
            ext = validate_extension(upload.name, job.tool.allowed_extensions)
            validate_size(upload.size, job.tool.max_file_size_mb)
            head = upload.read(4096)
            upload.seek(0)
            validate_magic_bytes(head, ext)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.messages[0] if exc.messages else str(exc))

        storage_key = random_object_key(job.public_id, upload.name)
        default_storage.save(storage_key, ContentFile(upload.read()))

        order_index = job.files.filter(file_role=JobFile.Role.INPUT).count()
        job_file = JobFile.objects.create(
            job=job,
            file_role=JobFile.Role.INPUT,
            original_filename=upload.name,
            storage_key=storage_key,
            content_type=upload.content_type or "",
            size_bytes=upload.size,
            order_index=order_index,
        )
        return Response(
            {
                "id": job_file.id,
                "original_filename": job_file.original_filename,
                "size_bytes": job_file.size_bytes,
            },
            status=status.HTTP_201_CREATED,
        )


class JobStartView(JobOwnedMixin, APIView):
    def post(self, request, public_id):
        job = self.get_job(request, public_id)
        if job.status != ProcessingJob.Status.CREATED:
            raise DRFValidationError(f"Job cannot be started from status '{job.status}'.")
        if not job.files.filter(file_role=JobFile.Role.INPUT).exists():
            raise DRFValidationError("At least one input file is required before starting.")

        # Some tools (e.g. the PDF editor) only know their final options — the actual
        # edit operations — once the user finishes interacting client-side, well after
        # the job was created. Allow /start to supply (or extend) options at this point.
        if isinstance(request.data, dict) and "options" in request.data:
            if not isinstance(request.data["options"], dict):
                raise DRFValidationError("'options' must be an object.")
            job.options = {**job.options, **request.data["options"]}

        job.status = ProcessingJob.Status.QUEUED
        job.save(update_fields=["status", "options"])

        async_result = process_job.apply_async(args=[job.id], queue=job.tool.category)
        job.celery_task_id = async_result.id
        job.save(update_fields=["celery_task_id"])

        # In eager mode (tests, or CELERY_TASK_ALWAYS_EAGER=True) the task above has
        # already run synchronously against a separate ProcessingJob instance — reload
        # ours so the response reflects the real, current status.
        job.refresh_from_db()

        return Response(ProcessingJobSerializer(job).data)


class JobResultView(JobOwnedMixin, APIView):
    def get(self, request, public_id):
        job = self.get_job(request, public_id)
        if job.status != ProcessingJob.Status.COMPLETED:
            raise DRFValidationError(f"Job is not completed yet (status: {job.status}).")

        outputs = []
        for job_file in job.files.filter(file_role=JobFile.Role.OUTPUT):
            if settings.STORAGE_BACKEND == "s3":
                url = default_storage.url(job_file.storage_key)
            else:
                token = make_download_token(job_file.id)
                url = request.build_absolute_uri(f"/files/{token}/download")
            outputs.append(
                {
                    "filename": job_file.original_filename,
                    "content_type": job_file.content_type,
                    "size_bytes": job_file.size_bytes,
                    "download_url": url,
                }
            )
        return Response({"public_id": str(job.public_id), "files": outputs})


class JobCancelView(JobOwnedMixin, APIView):
    def post(self, request, public_id):
        job = self.get_job(request, public_id)
        if job.status not in (ProcessingJob.Status.CREATED, ProcessingJob.Status.QUEUED, ProcessingJob.Status.PROCESSING):
            raise DRFValidationError(f"Job cannot be cancelled from status '{job.status}'.")

        if job.celery_task_id:
            from config.celery import app as celery_app

            celery_app.control.revoke(job.celery_task_id, terminate=False)

        job.status = ProcessingJob.Status.CANCELLED
        job.completed_at = timezone.now()
        job.save(update_fields=["status", "completed_at"])
        return Response(ProcessingJobSerializer(job).data)


class FileDownloadView(APIView):
    """Local-storage equivalent of a short-lived signed S3 URL."""

    permission_classes = [AllowAny]

    def get(self, request, token):
        try:
            job_file_id = read_download_token(token)
        except Exception:
            raise Http404
        job_file = get_object_or_404(JobFile, id=job_file_id)
        if not job_file.storage_key or not default_storage.exists(job_file.storage_key):
            raise Http404
        # Read fully and close the on-disk handle before responding, rather than
        # streaming straight from storage — on Windows, a file with an open read
        # handle can't be deleted (e.g. by an immediately-following DELETE /jobs/{id}
        # or the cleanup task), which a lazily-closed FileResponse would leave open.
        with default_storage.open(job_file.storage_key, "rb") as fh:
            data = fh.read()
        return FileResponse(
            io.BytesIO(data),
            as_attachment=True,
            filename=job_file.original_filename,
            content_type=job_file.content_type or "application/octet-stream",
        )
