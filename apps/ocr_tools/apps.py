from django.apps import AppConfig


class OcrToolsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.ocr_tools"
    label = "ocr_tools"

    def ready(self):
        from services.ocr import image_to_text  # noqa: F401
