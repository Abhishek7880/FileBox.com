from pypdf import PdfReader

from services.images.to_pdf import run


def test_to_pdf_page_count_matches_image_count(tmp_path, make_image):
    img_a = make_image("a.png")
    img_b = make_image("b.png")

    outputs = run([img_a, img_b], {"page_size": "fit_image"}, tmp_path)

    reader = PdfReader(str(outputs[0].path))
    assert len(reader.pages) == 2


def test_to_pdf_a4_mode_produces_valid_pdf(tmp_path, make_image):
    img = make_image("a.png", size=(2000, 500))

    outputs = run([img], {"page_size": "a4", "orientation": "auto"}, tmp_path)

    reader = PdfReader(str(outputs[0].path))
    assert len(reader.pages) == 1
