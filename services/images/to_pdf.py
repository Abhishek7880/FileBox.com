from pathlib import Path

from PIL import Image

from apps.jobs.registry import register_tool
from services import OutputFile

_A4_PORTRAIT_PX = (1240, 1754)  # ~150 DPI


def _prepare_page(img: Image.Image, page_size: str, orientation: str) -> Image.Image:
    if img.mode != "RGB":
        img = img.convert("RGB")

    if page_size == "fit_image":
        # Force the pixel data to load now — the source file is closed once the
        # caller's `with Image.open(...)` block exits, and lazy decoders (PNG, JPEG)
        # would otherwise fail on first use (e.g. during PDF save) with a closed file.
        return img.copy()

    canvas_size = _A4_PORTRAIT_PX
    is_landscape = orientation == "landscape" or (orientation == "auto" and img.width > img.height)
    if is_landscape:
        canvas_size = (canvas_size[1], canvas_size[0])

    canvas = Image.new("RGB", canvas_size, "white")
    scale = min(canvas_size[0] / img.width, canvas_size[1] / img.height)
    new_size = (max(1, int(img.width * scale)), max(1, int(img.height * scale)))
    resized = img.resize(new_size, Image.LANCZOS)
    offset = ((canvas_size[0] - new_size[0]) // 2, (canvas_size[1] - new_size[1]) // 2)
    canvas.paste(resized, offset)
    return canvas


@register_tool("image-to-pdf")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    page_size = options.get("page_size", "fit_image")
    orientation = options.get("orientation", "auto")

    pages = []
    for path in input_paths:
        with Image.open(path) as img:
            pages.append(_prepare_page(img, page_size, orientation))

    output_path = workdir / "images.pdf"
    pages[0].save(output_path, format="PDF", save_all=True, append_images=pages[1:])

    return [OutputFile(path=output_path, filename="images.pdf", content_type="application/pdf")]
