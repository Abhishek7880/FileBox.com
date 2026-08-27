from pathlib import Path

from PIL import Image

from apps.jobs.registry import register_tool
from services import OutputFile

_LEVELS = {"low": 85, "medium": 65, "high": 40}
_CONTENT_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


@register_tool("image-compress")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    level = options.get("level", "medium")
    quality = _LEVELS.get(level, _LEVELS["medium"])

    src = input_paths[0]
    with Image.open(src) as img:
        fmt = img.format or "JPEG"
        if fmt == "JPEG" and img.mode != "RGB":
            img = img.convert("RGB")

        output_path = workdir / f"compressed{src.suffix}"
        save_kwargs = {"optimize": True}
        if fmt in ("JPEG", "WEBP"):
            save_kwargs["quality"] = quality
        img.save(output_path, format=fmt, **save_kwargs)

    return [
        OutputFile(
            path=output_path,
            filename=output_path.name,
            content_type=_CONTENT_TYPES.get(fmt, "application/octet-stream"),
        )
    ]
