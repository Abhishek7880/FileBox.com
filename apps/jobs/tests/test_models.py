import pytest

from apps.jobs.models import ProcessingJob


@pytest.mark.django_db
def test_public_id_is_unique_and_auto_generated(pdf_merge_tool):
    job_a = ProcessingJob.objects.create(tool=pdf_merge_tool, guest_session_key="sess-a")
    job_b = ProcessingJob.objects.create(tool=pdf_merge_tool, guest_session_key="sess-b")

    assert job_a.public_id != job_b.public_id


@pytest.mark.django_db
def test_default_status_is_created(pdf_merge_tool):
    job = ProcessingJob.objects.create(tool=pdf_merge_tool, guest_session_key="sess-a")
    assert job.status == ProcessingJob.Status.CREATED


@pytest.mark.django_db
def test_owned_by_matches_guest_session(pdf_merge_tool, rf):
    job = ProcessingJob.objects.create(tool=pdf_merge_tool, guest_session_key="abc123")

    request = rf.get("/")
    request.session = type("S", (), {"session_key": "abc123"})()
    request.user = type("U", (), {"is_authenticated": False})()

    assert job.owned_by(request)

    request.session.session_key = "different"
    assert not job.owned_by(request)
