"""PDF Editor backend: applies a list of page/element edit operations to a PDF.

Element types (each dict in options["pages"][i]["elements"]):
  text          - new text box: x,y,w,h,text,font_size,color,bold,italic
  text_edit     - in-place edit of existing text: x,y,w,h,text,font_size,color,
                  bold,italic,original_font, optional origin_x/origin_y (baseline)
  image/signature - x,y,w,h,image_index (index into the uploaded image files)
  rect/circle   - x,y,w,h,stroke,fill,stroke_width
  line          - x1,y1,x2,y2,stroke,stroke_width
  draw          - points:[{x,y},...],stroke,stroke_width  (freehand polyline)
  highlight/underline/strikethrough - x,y,w,h (a native PDF markup annotation)
  link          - x,y,w,h,url
"""

from pathlib import Path

import fitz  # PyMuPDF

from apps.jobs.registry import register_tool
from services import OutputFile


def _hex_to_rgb01(hex_color):
    hex_color = (hex_color or "#000000").lstrip("#")
    if len(hex_color) != 6:
        return (0, 0, 0)
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    return (r / 255, g / 255, b / 255)


def _fallback_font(original_font: str, bold: bool, italic: bool) -> str:
    """Best-effort match to a PyMuPDF base-14 font when the original can't be
    re-embedded — picks the closest family/weight/style so replacement text still
    reads naturally in context."""
    name = (original_font or "").lower()
    if "courier" in name or "mono" in name:
        if bold and italic:
            return "cobi"
        if bold:
            return "cobo"
        if italic:
            return "coit"
        return "cour"
    if "times" in name or "georgia" in name or "garamond" in name or "serif" in name:
        if bold and italic:
            return "tibi"
        if bold:
            return "tibo"
        if italic:
            return "tiit"
        return "tiro"
    if bold and italic:
        return "hebi"
    if bold:
        return "hebo"
    if italic:
        return "heit"
    return "helv"


def _find_embedded_font(page, font_name: str):
    """Look up the real embedded font by name and return (fontbuffer, ext), so an
    edited span can be redrawn in its actual original font rather than a lookalike."""
    if not font_name:
        return None
    for xref, ext, _ftype, basefont, name, *_rest in page.get_fonts(full=True):
        if font_name in (basefont, name):
            try:
                _basename, ext2, _ftype2, content = page.parent.extract_font(xref)
            except Exception:
                return None
            if content and ext2 in ("ttf", "otf", "cff", "woff", "woff2"):
                return content, ext2
    return None


def _resolve_font(page, original_font: str, bold: bool, italic: bool) -> str:
    embedded = _find_embedded_font(page, original_font)
    if embedded:
        content, _ext = embedded
        alias = f"edit-{abs(hash(original_font)) % 1_000_000}"
        try:
            page.insert_font(fontname=alias, fontbuffer=content)
            return alias
        except Exception:
            pass
    return _fallback_font(original_font, bold, italic)


def _apply_element(page, el: dict, image_paths: list[Path]):
    el_type = el.get("type")

    if el_type in ("text", "text_edit"):
        size = float(el.get("font_size") or 12)
        color = _hex_to_rgb01(el.get("color"))
        bold = bool(el.get("bold"))
        italic = bool(el.get("italic"))
        text = el.get("text", "")
        fontname = _resolve_font(page, el.get("original_font", ""), bold, italic)

        if el_type == "text_edit":
            if "origin_x" in el and "origin_y" in el:
                point = fitz.Point(el["origin_x"], el["origin_y"])
            else:
                point = fitz.Point(el["x"], el["y"] + el.get("h", size))
            page.insert_text(point, text, fontsize=size, fontname=fontname, color=color)
        else:
            rect = fitz.Rect(el["x"], el["y"], el["x"] + el["w"], el["y"] + el["h"])
            page.insert_textbox(rect, text, fontsize=size, fontname=fontname, color=color)
        return

    if el_type in ("image", "signature"):
        image_index = el.get("image_index")
        if image_index is None or image_index >= len(image_paths):
            raise ValueError(
                f"Element references image_index={image_index}, but only "
                f"{len(image_paths)} image file(s) were uploaded."
            )
        rect = fitz.Rect(el["x"], el["y"], el["x"] + el["w"], el["y"] + el["h"])
        page.insert_image(rect, filename=str(image_paths[image_index]))
        return

    if el_type in ("rect", "circle"):
        rect = fitz.Rect(el["x"], el["y"], el["x"] + el["w"], el["y"] + el["h"])
        shape = page.new_shape()
        if el_type == "rect":
            shape.draw_rect(rect)
        else:
            shape.draw_oval(rect)
        fill = _hex_to_rgb01(el["fill"]) if el.get("fill") else None
        shape.finish(color=_hex_to_rgb01(el.get("stroke")), fill=fill, width=float(el.get("stroke_width") or 1.5))
        shape.commit()
        return

    if el_type == "line":
        shape = page.new_shape()
        shape.draw_line(fitz.Point(el["x1"], el["y1"]), fitz.Point(el["x2"], el["y2"]))
        shape.finish(color=_hex_to_rgb01(el.get("stroke")), width=float(el.get("stroke_width") or 2))
        shape.commit()
        return

    if el_type == "draw":
        points = el.get("points") or []
        if len(points) >= 2:
            shape = page.new_shape()
            for a, b in zip(points, points[1:]):
                shape.draw_line(fitz.Point(a["x"], a["y"]), fitz.Point(b["x"], b["y"]))
            shape.finish(color=_hex_to_rgb01(el.get("stroke")), width=float(el.get("stroke_width") or 2))
            shape.commit()
        return

    if el_type in ("highlight", "underline", "strikethrough"):
        rect = fitz.Rect(el["x"], el["y"], el["x"] + el["w"], el["y"] + el["h"])
        if el_type == "highlight":
            page.add_highlight_annot(quads=rect)
        elif el_type == "underline":
            page.add_underline_annot(quads=rect)
        else:
            page.add_strikeout_annot(quads=rect)
        return

    if el_type == "link":
        rect = fitz.Rect(el["x"], el["y"], el["x"] + el["w"], el["y"] + el["h"])
        page.insert_link({"kind": fitz.LINK_URI, "from": rect, "uri": el.get("url", "")})
        return

    raise ValueError(f"Unknown edit element type '{el_type}'.")


@register_tool("pdf-editor")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    if not input_paths:
        raise ValueError("A PDF file is required.")
    pdf_path = input_paths[0]
    image_paths = input_paths[1:]

    doc = fitz.open(str(pdf_path))
    try:
        for page_spec in options.get("pages", []):
            page = doc[page_spec["page_index"]]
            elements = page_spec.get("elements", [])

            # Redact-then-reinsert for in-place text edits: all redactions for a page
            # must be applied together before any replacement text is drawn, otherwise
            # a later redaction could wipe out an earlier element's freshly-drawn text.
            text_edits = [el for el in elements if el.get("type") == "text_edit"]
            for el in text_edits:
                rect = fitz.Rect(el["x"], el["y"], el["x"] + el["w"], el["y"] + el["h"])
                page.add_redact_annot(rect, fill=(1, 1, 1))
            if text_edits:
                page.apply_redactions()

            for el in elements:
                _apply_element(page, el, image_paths)

        output_path = workdir / "edited.pdf"
        doc.save(str(output_path))
    finally:
        doc.close()

    return [OutputFile(path=output_path, filename="edited.pdf", content_type="application/pdf")]
