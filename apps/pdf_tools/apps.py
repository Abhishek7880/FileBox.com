from django.apps import AppConfig


class PdfToolsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.pdf_tools"
    label = "pdf_tools"

    def ready(self):
        from services.pdf import compress, edit, merge, rotate, split, to_image  # noqa: F401
