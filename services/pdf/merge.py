from pathlib import Path

from pypdf import PdfWriter

from apps.jobs.registry import register_tool
from services import OutputFile


@register_tool("pdf-merge")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    writer = PdfWriter()
    for path in input_paths:
        writer.append(str(path))

    output_path = workdir / "merged.pdf"
    with open(output_path, "wb") as fh:
        writer.write(fh)

    return [OutputFile(path=output_path, filename="merged.pdf", content_type="application/pdf")]
