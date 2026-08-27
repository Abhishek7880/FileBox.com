from pathlib import Path

from PIL import Image

from apps.jobs.registry import register_tool
from services import OutputFile

_FORMAT_MAP = {
    "png": ("PNG", "image/png"),
    "jpeg": ("JPEG", "image/jpeg"),
    "webp": ("WEBP", "image/webp"),
    "bmp": ("BMP", "image/bmp"),
    "tiff": ("TIFF", "image/tiff"),
    "gif": ("GIF", "image/gif"),
}


@register_tool("image-convert")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    target = options.get("target_format", "png").lower()
    if target not in _FORMAT_MAP:
        raise ValueError(f"Unsupported target format '{target}'.")
    pillow_format, content_type = _FORMAT_MAP[target]

    src = input_paths[0]
    with Image.open(src) as img:
        if pillow_format == "JPEG" and img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")
        output_path = workdir / f"converted.{target}"
        img.save(output_path, format=pillow_format)

    return [OutputFile(path=output_path, filename=output_path.name, content_type=content_type)]
