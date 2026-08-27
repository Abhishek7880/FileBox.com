# All-in-One File Utility Platform — Foundation + MVP

Django + DRF + MySQL + Celery + Redis(-compatible) file processing platform.
Scope: Phase 1 Foundation + 10 MVP tools (PDF merge/split/compress/rotate/to-image,
image-to-PDF/compress/resize/convert, OCR image-to-text).

## Environment (already installed on this machine)

| Component | Version | Notes |
|---|---|---|
| Python | 3.12 | `.venv` in repo root |
| MySQL | 8.4 (service `MySQL84`) | DB `filebox_db`, user `filebox_app` |
| Redis-compatible broker | Redis 3.0.504 (Microsoft port, service `Redis`) | Memurai's installer is broken on this machine — see below |
| Tesseract OCR | 5.4.0 | `C:\Program Files\Tesseract-OCR\tesseract.exe` |

Credentials (root MySQL password, app DB password, Django admin password) are in
`.mysql_local_credentials.txt` — gitignored, local only.

**Note on Redis:** Memurai's MSI installer fails consistently on this machine with a WiX
custom-action bug (`SFXCA: Failed to create temp directory`) unrelated to permissions —
confirmed after killing a stuck VS Code updater that was holding the Windows Installer
lock, restarting `msiserver`, and retrying. Used the old but functional
Microsoft-signed `Redis.Redis` (3.0.504) winget package instead, which is fully
Redis-protocol-compatible for our use (broker + result backend + cache). A portable
community `redis-server.exe` build was also tried and rejected by Windows Smart App
Control (unsigned/unrecognized binary) — do not reintroduce it without disabling SAC.

## Running locally

Open 3-4 terminals:

```powershell
# 1. Django dev server
.\.venv\Scripts\Activate.ps1
python manage.py runserver

# 2. Celery worker (Windows can't use the default 'prefork' pool)
.\.venv\Scripts\Activate.ps1
celery -A config worker -l info --pool=threads --concurrency=4 -Q pdf,image,ocr,office,general -n dev@%h

# 3. Celery beat (temp-file cleanup, every 15 min)
.\.venv\Scripts\Activate.ps1
celery -A config beat -l info
```

MySQL (`MySQL84`) and Redis (`Redis`) run as Windows services and start automatically.

Visit http://127.0.0.1:8000/ — admin at http://127.0.0.1:8000/admin/ (user `admin`,
password in `.mysql_local_credentials.txt`).

## Tests

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest
```

Runs against the real MySQL instance (auto-creates/drops `test_filebox_db`) with
`CELERY_TASK_ALWAYS_EAGER=True` (see `config/settings_test.py`), so no live worker is
needed for tests.

## Re-seeding tools

```powershell
python manage.py seed_tools
```

Idempotent — safe to re-run after changing `apps/tools/management/commands/seed_tools.py`.

## Adding a new tool (plugin pattern)

1. Write a pure function in `services/<category>/<name>.py`:
   `run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]`,
   decorated with `@register_tool("tool-slug")` from `apps.jobs.registry`.
2. Import it in the relevant app's `apps.py::ready()` (`apps/pdf_tools`, `apps/image_tools`,
   or `apps/ocr_tools`) so it registers on startup.
3. Add a `Tool` row (slug, category, allowed_extensions, max_file_size_mb) — via
   `seed_tools.py` or the admin.
4. Add `templates/tools/options/<slug>.html` with `<input name="..." data-type="...">`
   fields matching the service function's expected `options` keys.

No other framework code needs to change — the generic job flow (`apps/jobs/tasks.py`,
`apps/jobs/views.py`) dispatches to any registered tool by slug.

## Storage / S3

Local dev uses `FileSystemStorage` (`media/`) with signed, short-lived download tokens
(`apps/jobs/signing.py`). Setting `STORAGE_BACKEND=s3` in `.env` (plus AWS credentials
and `AWS_STORAGE_BUCKET_NAME`/`AWS_S3_REGION_NAME`) switches to real S3 presigned URLs —
no other code changes required.
