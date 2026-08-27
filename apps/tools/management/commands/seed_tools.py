from django.core.management.base import BaseCommand

from apps.tools.models import Tool

MVP_TOOLS = [
    dict(
        slug="pdf-editor",
        name="PDF Editor",
        category=Tool.Category.PDF,
        description="Add text, images, shapes, drawings, highlights, links and signatures — or edit existing text in place, matching its detected font, size and color.",
        allowed_extensions=[".pdf", ".jpg", ".jpeg", ".png", ".webp"],
        max_file_size_mb=50,
        sort_order=0,
    ),
    dict(
        slug="pdf-merge",
        name="Merge PDF",
        category=Tool.Category.PDF,
        description="Combine multiple PDFs into one file.",
        allowed_extensions=[".pdf"],
        max_file_size_mb=50,
        sort_order=1,
    ),
    dict(
        slug="pdf-split",
        name="Split PDF",
        category=Tool.Category.PDF,
        description="Split a PDF by page ranges or extract individual pages.",
        allowed_extensions=[".pdf"],
        max_file_size_mb=50,
        sort_order=2,
    ),
    dict(
        slug="pdf-compress",
        name="Compress PDF",
        category=Tool.Category.PDF,
        description="Reduce PDF file size with low/medium/high compression.",
        allowed_extensions=[".pdf"],
        max_file_size_mb=100,
        sort_order=3,
    ),
    dict(
        slug="pdf-rotate",
        name="Rotate PDF",
        category=Tool.Category.PDF,
        description="Rotate individual pages or the whole document.",
        allowed_extensions=[".pdf"],
        max_file_size_mb=50,
        sort_order=4,
    ),
    dict(
        slug="pdf-to-image",
        name="PDF to Image",
        category=Tool.Category.PDF,
        description="Convert PDF pages to JPG or PNG images.",
        allowed_extensions=[".pdf"],
        max_file_size_mb=50,
        sort_order=5,
    ),
    dict(
        slug="image-to-pdf",
        name="Image to PDF",
        category=Tool.Category.IMAGE,
        description="Combine one or more images into a single PDF.",
        allowed_extensions=[".jpg", ".jpeg", ".png", ".webp"],
        max_file_size_mb=25,
        sort_order=6,
    ),
    dict(
        slug="image-compress",
        name="Compress Image",
        category=Tool.Category.IMAGE,
        description="Reduce image file size with a quality slider.",
        allowed_extensions=[".jpg", ".jpeg", ".png", ".webp"],
        max_file_size_mb=25,
        sort_order=7,
    ),
    dict(
        slug="image-resize",
        name="Resize Image",
        category=Tool.Category.IMAGE,
        description="Resize an image by exact dimensions or percentage.",
        allowed_extensions=[".jpg", ".jpeg", ".png", ".webp"],
        max_file_size_mb=25,
        sort_order=8,
    ),
    dict(
        slug="image-convert",
        name="Convert Image",
        category=Tool.Category.IMAGE,
        description="Convert between JPG, PNG, WebP and more.",
        allowed_extensions=[".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".gif"],
        max_file_size_mb=25,
        sort_order=9,
    ),
    dict(
        slug="ocr-image-to-text",
        name="OCR: Image to Text",
        category=Tool.Category.OCR,
        description="Extract editable, copyable text from an image.",
        allowed_extensions=[".jpg", ".jpeg", ".png", ".bmp", ".tiff"],
        max_file_size_mb=25,
        sort_order=10,
    ),
]


class Command(BaseCommand):
    help = "Seed the database with the MVP tool registry rows (idempotent)."

    def handle(self, *args, **options):
        created, updated = 0, 0
        for spec in MVP_TOOLS:
            _, was_created = Tool.objects.update_or_create(slug=spec["slug"], defaults=spec)
            created += was_created
            updated += not was_created
        self.stdout.write(self.style.SUCCESS(f"Seeded tools: {created} created, {updated} updated."))
