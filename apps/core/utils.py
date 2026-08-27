import uuid
from pathlib import PurePosixPath


def random_object_key(job_public_id, original_filename: str) -> str:
    ext = PurePosixPath(original_filename).suffix.lower()
    return f"jobs/{job_public_id}/{uuid.uuid4().hex}{ext}"
