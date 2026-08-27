import zipfile

import pytest
from pypdf import PdfReader

from services.pdf.split import run


def test_split_by_range_produces_zip_with_expected_page_counts(tmp_path, make_pdf):
    pdf = make_pdf("doc.pdf", page_count=9)

    outputs = run([pdf], {"mode": "by_range", "ranges": "1-3,5,7-9"}, tmp_path)

    assert len(outputs) == 1
    assert outputs[0].filename == "split_pages.zip"
    with zipfile.ZipFile(outputs[0].path) as zf:
        names = sorted(zf.namelist())
        assert names == ["split_1.pdf", "split_2.pdf", "split_3.pdf"]
        zf.extractall(tmp_path)

    assert len(PdfReader(str(tmp_path / "split_1.pdf")).pages) == 3
    assert len(PdfReader(str(tmp_path / "split_2.pdf")).pages) == 1
    assert len(PdfReader(str(tmp_path / "split_3.pdf")).pages) == 3


def test_split_single_range_returns_single_pdf(tmp_path, make_pdf):
    pdf = make_pdf("doc.pdf", page_count=5)

    outputs = run([pdf], {"mode": "by_range", "ranges": "1-5"}, tmp_path)

    assert len(outputs) == 1
    assert outputs[0].filename == "split.pdf"


def test_split_invalid_range_raises(tmp_path, make_pdf):
    pdf = make_pdf("doc.pdf", page_count=3)

    with pytest.raises(ValueError):
        run([pdf], {"mode": "by_range", "ranges": "1-10"}, tmp_path)
