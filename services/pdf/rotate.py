from pathlib import Path

from pypdf import PdfReader, PdfWriter

from apps.jobs.registry import register_tool
from services import OutputFile


def _parse_pages(pages_option, page_count: int) -> set[int]:
    if pages_option in (None, "all", ""):
        return set(range(page_count))
    if isinstance(pages_option, str):
        indices = {int(p.strip()) - 1 for p in pages_option.split(",") if p.strip()}
    else:
        indices = {int(p) - 1 for p in pages_option}
    for i in indices:
        if i < 0 or i >= page_count:
            raise ValueError(f"Page {i + 1} is out of range for a {page_count}-page document.")
    return indices


@register_tool("pdf-rotate")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    angle = int(options.get("angle", 90))
    if angle % 90 != 0:
        raise ValueError("Rotation angle must be a multiple of 90 degrees.")

    reader = PdfReader(str(input_paths[0]))
    target_pages = _parse_pages(options.get("pages", "all"), len(reader.pages))

    writer = PdfWriter()
    for i, page in enumerate(reader.pages):
        if i in target_pages:
            page.rotate(angle)
        writer.add_page(page)

    output_path = workdir / "rotated.pdf"
    with open(output_path, "wb") as fh:
        writer.write(fh)

    return [OutputFile(path=output_path, filename="rotated.pdf", content_type="application/pdf")]
