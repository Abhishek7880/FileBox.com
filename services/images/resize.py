from pathlib import Path

from PIL import Image

from apps.jobs.registry import register_tool
from services import OutputFile


@register_tool("image-resize")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    width = options.get("width")
    height = options.get("height")
    lock_aspect_ratio = options.get("lock_aspect_ratio", True)

    if not width and not height:
        raise ValueError("At least one of 'width' or 'height' is required.")

    src = input_paths[0]
    with Image.open(src) as img:
        fmt = img.format or "PNG"
        orig_w, orig_h = img.size

        if lock_aspect_ratio:
            if width and not height:
                height = round(orig_h * (int(width) / orig_w))
            elif height and not width:
                width = round(orig_w * (int(height) / orig_h))
            elif width and height:
                # fit within the requested box, preserving aspect ratio
                scale = min(int(width) / orig_w, int(height) / orig_h)
                width, height = round(orig_w * scale), round(orig_h * scale)
        else:
            width = int(width) if width else orig_w
            height = int(height) if height else orig_h

        width, height = max(1, int(width)), max(1, int(height))
        resized = img.resize((width, height), Image.LANCZOS)

        output_path = workdir / f"resized{src.suffix}"
        resized.save(output_path, format=fmt)

    return [OutputFile(path=output_path, filename=output_path.name, content_type=Image.MIME.get(fmt, ""))]
