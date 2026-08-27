from pathlib import PurePosixPath

import puremagic
from django.core.exceptions import ValidationError

# Maps our allowed extensions to acceptable MIME type prefixes reported by puremagic's
# magic-byte sniffing. Content sniffing catches a renamed .exe posing as a .pdf; the
# extension allow-list catches an unsupported-but-genuine file type early.
_MIME_PREFIXES_BY_EXT = {
    ".pdf": ("application/pdf",),
    ".jpg": ("image/jpeg",),
    ".jpeg": ("image/jpeg",),
    ".png": ("image/png",),
    ".webp": ("image/webp",),
    ".bmp": ("image/bmp", "image/x-ms-bmp"),
    ".tiff": ("image/tiff",),
    ".gif": ("image/gif",),
}


def validate_extension(filename: str, allowed_extensions: list[str]) -> str:
    ext = PurePosixPath(filename).suffix.lower()
    if ext not in allowed_extensions:
        raise ValidationError(
            f"File type '{ext or 'unknown'}' is not supported by this tool. "
            f"Allowed: {', '.join(allowed_extensions)}"
        )
    return ext


def validate_magic_bytes(file_bytes: bytes, ext: str) -> None:
    expected_prefixes = _MIME_PREFIXES_BY_EXT.get(ext)
    if not expected_prefixes:
        # No known signature mapping for this extension — extension check already passed.
        return
    try:
        matches = puremagic.magic_string(file_bytes)
    except puremagic.PureError:
        raise ValidationError("Could not verify file contents — the file may be corrupt.")
    detected_mimes = {m.mime_type for m in matches if m.mime_type}
    if not detected_mimes & set(expected_prefixes):
        raise ValidationError(
            "The file's contents do not match its extension. The file may be corrupt "
            "or mislabeled."
        )


def validate_size(size_bytes: int, max_file_size_mb: int) -> None:
    max_bytes = max_file_size_mb * 1024 * 1024
    if size_bytes > max_bytes:
        raise ValidationError(
            f"File is too large ({size_bytes / 1024 / 1024:.1f} MB). "
            f"Maximum allowed is {max_file_size_mb} MB."
        )
    if size_bytes == 0:
        raise ValidationError("Uploaded file is empty.")
