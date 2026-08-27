import zipfile
from pathlib import Path

import fitz  # PyMuPDF

from apps.jobs.registry import register_tool
from services import OutputFile

_CONTENT_TYPES = {"png": "image/png", "jpeg": "image/jpeg"}


def _parse_pages(pages_option, page_count: int) -> list[int]:
    if pages_option in (None, "all", ""):
        return list(range(page_count))
    indices = []
    for part in str(pages_option).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            indices.extend(range(int(start) - 1, int(end)))
        else:
            indices.append(int(part) - 1)
    return indices


@register_tool("pdf-to-image")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    img_format = options.get("format", "png")
    if img_format not in _CONTENT_TYPES:
        raise ValueError(f"Unsupported image format '{img_format}'.")
    dpi = int(options.get("dpi", 150))

    doc = fitz.open(str(input_paths[0]))
    try:
        page_indices = _parse_pages(options.get("pages", "all"), doc.page_count)
        output_paths = []
        for page_index in page_indices:
            page = doc[page_index]
            pixmap = page.get_pixmap(dpi=dpi)
            out_path = workdir / f"page_{page_index + 1}.{img_format}"
            pixmap.save(str(out_path))
            output_paths.append(out_path)
    finally:
        doc.close()

    if len(output_paths) == 1:
        p = output_paths[0]
        return [OutputFile(path=p, filename=p.name, content_type=_CONTENT_TYPES[img_format])]

    zip_path = workdir / "pages.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in output_paths:
            zf.write(p, arcname=p.name)
    return [OutputFile(path=zip_path, filename="pages.zip", content_type="application/zip")]
