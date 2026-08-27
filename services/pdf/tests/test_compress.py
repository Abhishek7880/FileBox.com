from services.pdf.compress import run


def test_compress_reduces_file_size(tmp_path, make_pdf_with_image):
    pdf = make_pdf_with_image("doc.pdf")
    original_size = pdf.stat().st_size

    outputs = run([pdf], {"level": "high"}, tmp_path)

    assert len(outputs) == 1
    assert outputs[0].path.stat().st_size < original_size


def test_compress_output_is_openable(tmp_path, make_pdf_with_image):
    import fitz

    pdf = make_pdf_with_image("doc.pdf")
    outputs = run([pdf], {"level": "medium"}, tmp_path)

    doc = fitz.open(str(outputs[0].path))
    try:
        assert doc.page_count == 1
    finally:
        doc.close()
