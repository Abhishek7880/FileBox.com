import zipfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from apps.jobs.registry import register_tool
from services import OutputFile


def _parse_ranges(ranges: str, page_count: int) -> list[list[int]]:
    """'1-3,5,7-9' -> [[0,1,2],[4],[6,7,8]] (0-indexed page groups)."""
    groups = []
    for part in ranges.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            start, end = int(start), int(end)
        else:
            start = end = int(part)
        if start < 1 or end > page_count or start > end:
            raise ValueError(f"Invalid page range '{part}' for a {page_count}-page document.")
        groups.append(list(range(start - 1, end)))
    if not groups:
        raise ValueError("No valid page ranges provided.")
    return groups


@register_tool("pdf-split")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    reader = PdfReader(str(input_paths[0]))
    page_count = len(reader.pages)
    mode = options.get("mode", "by_range")

    if mode == "all_pages":
        groups = [[i] for i in range(page_count)]
    elif mode == "every_n_pages":
        n = int(options.get("n", 1))
        if n < 1:
            raise ValueError("'n' must be at least 1.")
        groups = [list(range(i, min(i + n, page_count))) for i in range(0, page_count, n)]
    else:
        groups = _parse_ranges(options.get("ranges", ""), page_count)

    output_paths = []
    for idx, group in enumerate(groups, start=1):
        writer = PdfWriter()
        for page_index in group:
            writer.add_page(reader.pages[page_index])
        out_path = workdir / f"split_{idx}.pdf"
        with open(out_path, "wb") as fh:
            writer.write(fh)
        output_paths.append(out_path)

    if len(output_paths) == 1:
        return [OutputFile(path=output_paths[0], filename="split.pdf", content_type="application/pdf")]

    zip_path = workdir / "split_pages.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in output_paths:
            zf.write(p, arcname=p.name)
    return [OutputFile(path=zip_path, filename="split_pages.zip", content_type="application/zip")]
