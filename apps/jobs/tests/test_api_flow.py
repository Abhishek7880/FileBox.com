import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.jobs.models import JobFile, ProcessingJob

from .conftest import make_pdf_bytes


@pytest.mark.django_db
def test_full_job_lifecycle_create_upload_start_result_download(api_client, pdf_merge_tool):
    # 1. create
    resp = api_client.post("/api/jobs", {"tool_slug": "pdf-merge"}, format="json")
    assert resp.status_code == 201
    public_id = resp.data["public_id"]
    assert resp.data["status"] == ProcessingJob.Status.CREATED

    # 2. upload two input files
    for i in range(2):
        upload = SimpleUploadedFile(f"in_{i}.pdf", make_pdf_bytes(page_count=1), content_type="application/pdf")
        resp = api_client.post(f"/api/jobs/{public_id}/files", {"file": upload}, format="multipart")
        assert resp.status_code == 201, resp.data

    # 3. start (Celery runs eagerly in tests -> job is COMPLETED synchronously)
    resp = api_client.post(f"/api/jobs/{public_id}/start")
    assert resp.status_code == 200
    assert resp.data["status"] == ProcessingJob.Status.COMPLETED

    # 4. poll status (reliable after "refresh")
    resp = api_client.get(f"/api/jobs/{public_id}")
    assert resp.status_code == 200
    assert resp.data["status"] == ProcessingJob.Status.COMPLETED
    assert resp.data["progress_percent"] == 100

    # 5. result + download
    resp = api_client.get(f"/api/jobs/{public_id}/result")
    assert resp.status_code == 200
    assert len(resp.data["files"]) == 1
    download_url = resp.data["files"][0]["download_url"]

    download_path = download_url.split("http://testserver", 1)[-1]
    resp = api_client.get(download_path)
    assert resp.status_code == 200
    assert resp["Content-Type"] == "application/pdf"

    # 6. delete cleans up DB + storage
    resp = api_client.delete(f"/api/jobs/{public_id}")
    assert resp.status_code == 204
    assert not ProcessingJob.objects.filter(public_id=public_id).exists()


@pytest.mark.django_db
def test_upload_rejects_wrong_extension(api_client, pdf_merge_tool):
    resp = api_client.post("/api/jobs", {"tool_slug": "pdf-merge"}, format="json")
    public_id = resp.data["public_id"]

    bad_file = SimpleUploadedFile("not_a_pdf.txt", b"hello world", content_type="text/plain")
    resp = api_client.post(f"/api/jobs/{public_id}/files", {"file": bad_file}, format="multipart")

    assert resp.status_code == 400
    assert not JobFile.objects.filter(job__public_id=public_id).exists()


@pytest.mark.django_db
def test_upload_rejects_oversized_file(api_client, pdf_merge_tool):
    pdf_merge_tool.max_file_size_mb = 1
    pdf_merge_tool.save(update_fields=["max_file_size_mb"])

    resp = api_client.post("/api/jobs", {"tool_slug": "pdf-merge"}, format="json")
    public_id = resp.data["public_id"]

    oversized = SimpleUploadedFile("big.pdf", b"%PDF-1.4" + b"0" * (2 * 1024 * 1024), content_type="application/pdf")
    resp = api_client.post(f"/api/jobs/{public_id}/files", {"file": oversized}, format="multipart")

    assert resp.status_code == 400


@pytest.mark.django_db
def test_start_requires_at_least_one_input_file(api_client, pdf_merge_tool):
    resp = api_client.post("/api/jobs", {"tool_slug": "pdf-merge"}, format="json")
    public_id = resp.data["public_id"]

    resp = api_client.post(f"/api/jobs/{public_id}/start")
    assert resp.status_code == 400


@pytest.mark.django_db
def test_cancel_from_created_state(api_client, pdf_merge_tool):
    resp = api_client.post("/api/jobs", {"tool_slug": "pdf-merge"}, format="json")
    public_id = resp.data["public_id"]

    resp = api_client.post(f"/api/jobs/{public_id}/cancel")
    assert resp.status_code == 200
    assert resp.data["status"] == ProcessingJob.Status.CANCELLED


@pytest.mark.django_db
def test_a_different_guest_session_cannot_access_the_job(api_client, pdf_merge_tool):
    from rest_framework.test import APIClient

    resp = api_client.post("/api/jobs", {"tool_slug": "pdf-merge"}, format="json")
    public_id = resp.data["public_id"]

    other_client = APIClient()
    resp = other_client.get(f"/api/jobs/{public_id}")
    assert resp.status_code == 404


@pytest.mark.django_db
def test_tool_validation_error_surfaces_its_own_message_not_the_generic_one(api_client, image_resize_tool):
    # A perfectly valid image, but no width/height option -- image-resize's
    # own ValueError ("At least one of 'width' or 'height' is required.")
    # should reach the user as-is, not get masked by the generic "file may
    # be corrupt" fallback meant for actual library-internal failures.
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (100, 100), "red").save(buf, format="PNG")
    buf.seek(0)

    resp = api_client.post("/api/jobs", {"tool_slug": "image-resize"}, format="json")
    public_id = resp.data["public_id"]

    upload = SimpleUploadedFile("photo.png", buf.read(), content_type="image/png")
    resp = api_client.post(f"/api/jobs/{public_id}/files", {"file": upload}, format="multipart")
    assert resp.status_code == 201, resp.data

    resp = api_client.post(f"/api/jobs/{public_id}/start")
    assert resp.data["status"] == ProcessingJob.Status.FAILED
    assert resp.data["error_message"] == "At least one of 'width' or 'height' is required."
