from django.apps import AppConfig


class ImageToolsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.image_tools"
    label = "image_tools"

    def ready(self):
        from services.images import compress, convert, resize, to_pdf  # noqa: F401
