import fitz  # PyMuPDF
from django.core.files.storage import default_storage
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.jobs.models import JobFile, ProcessingJob

_BOLD_FLAG = 1 << 4
_ITALIC_FLAG = 1 << 1


def _color_int_to_hex(color: int) -> str:
    r, g, b = (color >> 16) & 255, (color >> 8) & 255, color & 255
    return f"#{r:02x}{g:02x}{b:02x}"


class PdfTextSpansView(APIView):
    """Extracts every text span (text, font, size, color, position) from an already-
    uploaded PDF, so the editor's client-side click-to-edit tool can detect what the
    user clicked on and pre-fill a matching-styled inline editor — without a network
    round trip per click."""

    permission_classes = [AllowAny]

    def get(self, request, public_id):
        job = get_object_or_404(ProcessingJob, public_id=public_id)
        if not job.owned_by(request):
            raise Http404

        job_file = job.files.filter(file_role=JobFile.Role.INPUT).order_by("order_index", "id").first()
        if not job_file or not job_file.storage_key:
            raise Http404

        with default_storage.open(job_file.storage_key, "rb") as fh:
            pdf_bytes = fh.read()

        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        try:
            pages = []
            for page_index in range(doc.page_count):
                page = doc[page_index]
                spans = []
                text_dict = page.get_text("dict")
                for block in text_dict.get("blocks", []):
                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            flags = span.get("flags", 0)
                            spans.append(
                                {
                                    "text": span.get("text", ""),
                                    "font": span.get("font", ""),
                                    "size": round(span.get("size", 12), 2),
                                    "color": _color_int_to_hex(span.get("color", 0)),
                                    "bold": bool(flags & _BOLD_FLAG),
                                    "italic": bool(flags & _ITALIC_FLAG),
                                    "bbox": list(span.get("bbox", [0, 0, 0, 0])),
                                    "origin": list(span.get("origin", [0, 0])),
                                }
                            )
                pages.append(
                    {
                        "page_index": page_index,
                        "width": page.rect.width,
                        "height": page.rect.height,
                        "spans": spans,
                    }
                )
        finally:
            doc.close()

        return Response({"pages": pages})
