from pypdf import PdfReader

from services.pdf.merge import run


def test_merge_combines_page_counts(tmp_path, make_pdf):
    pdf_a = make_pdf("a.pdf", page_count=2)
    pdf_b = make_pdf("b.pdf", page_count=3)

    outputs = run([pdf_a, pdf_b], {}, tmp_path)

    assert len(outputs) == 1
    reader = PdfReader(str(outputs[0].path))
    assert len(reader.pages) == 5
    assert outputs[0].content_type == "application/pdf"


def test_merge_honors_explicit_page_order(tmp_path, make_pdf):
    # Distinct page sizes per file make it possible to tell which source page
    # ended up where in the output, independent of upload order.
    pdf_a = make_pdf("a.pdf", page_count=2, size=(100, 100))
    pdf_b = make_pdf("b.pdf", page_count=2, size=(300, 300))

    page_order = [
        {"file_index": 1, "page_index": 1},  # b, page 2
        {"file_index": 0, "page_index": 0},  # a, page 1
        # a's page 2 (file_index 0, page_index 1) and b's page 1 are dropped.
    ]
    outputs = run([pdf_a, pdf_b], {"page_order": page_order}, tmp_path)

    reader = PdfReader(str(outputs[0].path))
    assert len(reader.pages) == 2
    assert float(reader.pages[0].mediabox.width) == 300
    assert float(reader.pages[1].mediabox.width) == 100
