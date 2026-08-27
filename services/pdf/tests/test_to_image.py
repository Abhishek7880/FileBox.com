import zipfile

from PIL import Image

from services.pdf.to_image import run


def test_to_image_single_page(tmp_path, make_pdf):
    pdf = make_pdf("doc.pdf", page_count=1)

    outputs = run([pdf], {"format": "png"}, tmp_path)

    assert len(outputs) == 1
    with Image.open(outputs[0].path) as img:
        img.verify()


def test_to_image_multi_page_returns_zip(tmp_path, make_pdf):
    pdf = make_pdf("doc.pdf", page_count=3)

    outputs = run([pdf], {"format": "png", "dpi": 72}, tmp_path)

    assert len(outputs) == 1
    assert outputs[0].filename == "pages.zip"
    with zipfile.ZipFile(outputs[0].path) as zf:
        assert len(zf.namelist()) == 3
