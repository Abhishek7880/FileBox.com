from pathlib import Path

import pytesseract
from django.conf import settings
from PIL import Image

from apps.jobs.registry import register_tool
from services import OutputFile

pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD


@register_tool("ocr-image-to-text")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    language = options.get("language", "eng")

    with Image.open(input_paths[0]) as img:
        text = pytesseract.image_to_string(img, lang=language)

    output_path = workdir / "extracted_text.txt"
    output_path.write_text(text, encoding="utf-8")

    return [OutputFile(path=output_path, filename="extracted_text.txt", content_type="text/plain")]
