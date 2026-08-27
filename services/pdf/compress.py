import io
from pathlib import Path

import fitz  # PyMuPDF
from PIL import Image

from apps.jobs.registry import register_tool
from services import OutputFile

_LEVELS = {
    "low": {"jpeg_quality": 85, "max_dim": None},
    "medium": {"jpeg_quality": 60, "max_dim": 2000},
    "high": {"jpeg_quality": 35, "max_dim": 1200},
}


def _recompress_image(image_bytes: bytes, jpeg_quality: int, max_dim: int | None) -> bytes | None:
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.load()
    except Exception:
        return None

    if img.mode in ("RGBA", "P", "LA"):
        img = img.convert("RGB")

    if max_dim and max(img.size) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=jpeg_quality, optimize=True)
    return buf.getvalue()


@register_tool("pdf-compress")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    level = options.get("level", "medium")
    config = _LEVELS.get(level, _LEVELS["medium"])

    doc = fitz.open(str(input_paths[0]))
    try:
        for page in doc:
            for img_info in page.get_images(full=True):
                xref = img_info[0]
                try:
                    extracted = doc.extract_image(xref)
                except Exception:
                    continue
                new_bytes = _recompress_image(
                    extracted["image"], config["jpeg_quality"], config["max_dim"]
                )
                if new_bytes and len(new_bytes) < len(extracted["image"]):
                    try:
                        page.replace_image(xref, stream=new_bytes)
                    except Exception:
                        continue

        output_path = workdir / "compressed.pdf"
        doc.save(str(output_path), garbage=4, deflate=True)
    finally:
        doc.close()

    return [OutputFile(path=output_path, filename="compressed.pdf", content_type="application/pdf")]
