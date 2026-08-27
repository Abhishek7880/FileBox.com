from pypdf import PdfReader

from services.pdf.rotate import run


def test_rotate_all_pages(tmp_path, make_pdf):
    pdf = make_pdf("doc.pdf", page_count=3)

    outputs = run([pdf], {"angle": 90, "pages": "all"}, tmp_path)

    reader = PdfReader(str(outputs[0].path))
    assert all(page.rotation == 90 for page in reader.pages)


def test_rotate_specific_pages_only(tmp_path, make_pdf):
    pdf = make_pdf("doc.pdf", page_count=3)

    outputs = run([pdf], {"angle": 180, "pages": "2"}, tmp_path)

    reader = PdfReader(str(outputs[0].path))
    rotations = [page.rotation for page in reader.pages]
    assert rotations == [0, 180, 0]
