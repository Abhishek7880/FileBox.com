import io

import pytest
from pypdf import PdfWriter
from rest_framework.test import APIClient

from apps.tools.models import Tool


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def pdf_merge_tool(db):
    return Tool.objects.create(
        slug="pdf-merge",
        name="Merge PDF",
        category=Tool.Category.PDF,
        allowed_extensions=[".pdf"],
        max_file_size_mb=5,
    )


@pytest.fixture
def image_resize_tool(db):
    return Tool.objects.create(
        slug="image-resize",
        name="Resize Image",
        category=Tool.Category.IMAGE,
        allowed_extensions=[".jpg", ".jpeg", ".png", ".webp"],
        max_file_size_mb=25,
    )


def make_pdf_bytes(page_count=1) -> bytes:
    writer = PdfWriter()
    for _ in range(page_count):
        writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()
