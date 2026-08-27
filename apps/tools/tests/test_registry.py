import pytest

from apps.jobs.registry import TOOL_REGISTRY
from apps.tools.models import Tool


@pytest.mark.django_db
def test_every_enabled_tool_has_a_registered_handler():
    from django.core.management import call_command

    call_command("seed_tools")

    missing = [
        slug
        for slug in Tool.objects.filter(enabled=True).values_list("slug", flat=True)
        if slug not in TOOL_REGISTRY
    ]
    assert not missing, f"Tools missing a registered handler: {missing}"
