from django.core import signing

_SALT = "apps.jobs.download"
_MAX_AGE_SECONDS = 300  # short-lived, matches the S3 presigned URL expiry used in prod


def make_download_token(job_file_id: int) -> str:
    return signing.dumps({"job_file_id": job_file_id}, salt=_SALT)


def read_download_token(token: str) -> int:
    """Returns the JobFile id if the token is valid and unexpired, else raises."""
    data = signing.loads(token, salt=_SALT, max_age=_MAX_AGE_SECONDS)
    return data["job_file_id"]
