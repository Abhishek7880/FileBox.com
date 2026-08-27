from pathlib import Path

import pytest
from django.conf import settings
from PIL import Image, ImageDraw

from services.ocr.image_to_text import run

tesseract_available = Path(settings.TESSERACT_CMD).exists()


@pytest.mark.skipif(not tesseract_available, reason="Tesseract OCR engine not installed on this machine")
def test_ocr_extracts_known_text(tmp_path):
    img_path = tmp_path / "text.png"
    img = Image.new("RGB", (600, 150), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((20, 50), "HELLO WORLD", fill="black")
    img.save(img_path)

    outputs = run([img_path], {"language": "eng"}, tmp_path)

    assert len(outputs) == 1
    extracted = outputs[0].path.read_text(encoding="utf-8")
    assert "hello" in extracted.lower()
