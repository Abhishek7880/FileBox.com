import pytest
from pypdf import PdfWriter
from PIL import Image
from reportlab.pdfgen import canvas


@pytest.fixture
def make_pdf(tmp_path):
    def _make(name: str, page_count: int = 1, size=(200, 200)):
        writer = PdfWriter()
        for _ in range(page_count):
            writer.add_blank_page(width=size[0], height=size[1])
        path = tmp_path / name
        with open(path, "wb") as fh:
            writer.write(fh)
        return path

    return _make


@pytest.fixture
def make_pdf_with_image(tmp_path):
    def _make(name: str):
        img_path = tmp_path / f"_src_{name}.png"
        # A large, low-entropy image compresses dramatically under JPEG re-encoding.
        Image.new("RGB", (1600, 1600), color=(120, 180, 220)).save(img_path)

        pdf_path = tmp_path / name
        c = canvas.Canvas(str(pdf_path), pagesize=(1600, 1600))
        c.drawImage(str(img_path), 0, 0, width=1600, height=1600)
        c.save()
        return pdf_path

    return _make
