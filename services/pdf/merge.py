from pathlib import Path

from pypdf import PdfReader, PdfWriter

from apps.jobs.registry import register_tool
from services import OutputFile


@register_tool("pdf-merge")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    writer = PdfWriter()
    page_order = options.get("page_order")

    if page_order:
        # Explicit page-by-page order from the drag-to-reorder UI: each entry
        # picks one page out of one of the uploaded files, in the exact order
        # the user arranged them (pages can be reordered or dropped entirely).
        readers = [PdfReader(str(path)) for path in input_paths]
        for entry in page_order:
            reader = readers[entry["file_index"]]
            writer.add_page(reader.pages[entry["page_index"]])
    else:
        # No explicit order given: fall back to concatenating whole files in
        # upload order, same as before this option existed.
        for path in input_paths:
            writer.append(str(path))

    output_path = workdir / "merged.pdf"
    with open(output_path, "wb") as fh:
        writer.write(fh)

    return [OutputFile(path=output_path, filename="merged.pdf", content_type="application/pdf")]
