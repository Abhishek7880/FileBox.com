import fitz
import pytest
from PIL import Image

from services.pdf.edit import run


@pytest.fixture
def make_text_pdf(tmp_path):
    def _make(name: str, text: str = "Hello World", font="helv", size=18, color=(0, 0, 0)):
        doc = fitz.open()
        page = doc.new_page(width=400, height=300)
        page.insert_text(fitz.Point(50, 100), text, fontsize=size, fontname=font, color=color)
        path = tmp_path / name
        doc.save(str(path))
        doc.close()
        return path

    return _make


@pytest.fixture
def make_test_image(tmp_path):
    def _make(name: str = "asset.png", size=(80, 60), color=(200, 50, 50)):
        path = tmp_path / name
        Image.new("RGB", size, color=color).save(path)
        return path

    return _make


def test_add_new_text_box(tmp_path, make_text_pdf):
    pdf = make_text_pdf("doc.pdf")

    outputs = run(
        [pdf],
        {"pages": [{"page_index": 0, "elements": [
            {"type": "text", "x": 20, "y": 20, "w": 200, "h": 30, "text": "Added caption", "font_size": 14, "color": "#ff0000"},
        ]}]},
        tmp_path,
    )

    doc = fitz.open(str(outputs[0].path))
    try:
        assert "Added caption" in doc[0].get_text()
    finally:
        doc.close()


def test_text_edit_replaces_original_text(tmp_path, make_text_pdf):
    pdf = make_text_pdf("doc.pdf", text="Original Text")

    # Locate the span first (mirrors what the inspect endpoint would report).
    doc = fitz.open(str(pdf))
    span = doc[0].get_text("dict")["blocks"][0]["lines"][0]["spans"][0]
    doc.close()
    x0, y0, x1, y1 = span["bbox"]

    outputs = run(
        [pdf],
        {"pages": [{"page_index": 0, "elements": [
            {
                "type": "text_edit", "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0,
                "text": "Replaced Text", "font_size": span["size"], "color": "#000000",
                "bold": False, "italic": False, "original_font": span["font"],
                "origin_x": span["origin"][0], "origin_y": span["origin"][1],
            },
        ]}]},
        tmp_path,
    )

    doc = fitz.open(str(outputs[0].path))
    try:
        page_text = doc[0].get_text()
        assert "Replaced Text" in page_text
        assert "Original Text" not in page_text
    finally:
        doc.close()


def test_image_element_uses_correct_uploaded_file_by_index(tmp_path, make_text_pdf, make_test_image):
    pdf = make_text_pdf("doc.pdf")
    img_a = make_test_image("a.png", color=(255, 0, 0))
    img_b = make_test_image("b.png", color=(0, 255, 0))

    outputs = run(
        [pdf, img_a, img_b],
        {"pages": [{"page_index": 0, "elements": [
            {"type": "image", "x": 10, "y": 10, "w": 50, "h": 40, "image_index": 1},
        ]}]},
        tmp_path,
    )

    doc = fitz.open(str(outputs[0].path))
    try:
        assert len(doc[0].get_images(full=True)) == 1
    finally:
        doc.close()


def test_image_element_out_of_range_raises(tmp_path, make_text_pdf):
    pdf = make_text_pdf("doc.pdf")

    with pytest.raises(ValueError):
        run(
            [pdf],
            {"pages": [{"page_index": 0, "elements": [
                {"type": "image", "x": 0, "y": 0, "w": 10, "h": 10, "image_index": 0},
            ]}]},
            tmp_path,
        )


def test_shapes_and_highlight_and_link(tmp_path, make_text_pdf):
    pdf = make_text_pdf("doc.pdf")

    outputs = run(
        [pdf],
        {"pages": [{"page_index": 0, "elements": [
            {"type": "rect", "x": 5, "y": 5, "w": 40, "h": 20, "stroke": "#000000", "fill": "#ff0000", "stroke_width": 1},
            {"type": "circle", "x": 60, "y": 5, "w": 30, "h": 30, "stroke": "#0000ff", "fill": None, "stroke_width": 2},
            {"type": "line", "x1": 0, "y1": 0, "x2": 100, "y2": 100, "stroke": "#00ff00", "stroke_width": 2},
            {"type": "draw", "points": [{"x": 10, "y": 10}, {"x": 20, "y": 20}, {"x": 30, "y": 10}], "stroke": "#000000", "stroke_width": 2},
            {"type": "highlight", "x": 50, "y": 95, "w": 60, "h": 20},
            {"type": "underline", "x": 50, "y": 95, "w": 60, "h": 20},
            {"type": "strikethrough", "x": 50, "y": 95, "w": 60, "h": 20},
            {"type": "link", "x": 0, "y": 0, "w": 50, "h": 50, "url": "https://example.com"},
        ]}]},
        tmp_path,
    )

    doc = fitz.open(str(outputs[0].path))
    try:
        page = doc[0]
        annots = list(page.annots())
        assert len(annots) == 3  # highlight, underline, strikethrough
        links = page.get_links()
        assert any(link.get("uri") == "https://example.com" for link in links)
    finally:
        doc.close()


def test_unknown_element_type_raises(tmp_path, make_text_pdf):
    pdf = make_text_pdf("doc.pdf")

    with pytest.raises(ValueError):
        run([pdf], {"pages": [{"page_index": 0, "elements": [{"type": "not-a-type"}]}]}, tmp_path)
