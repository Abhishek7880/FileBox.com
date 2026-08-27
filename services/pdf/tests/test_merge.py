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
