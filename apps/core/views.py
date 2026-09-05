from django.shortcuts import get_object_or_404, render

from apps.tools.models import Tool


def home(request):
    tools = Tool.objects.filter(enabled=True)
    categories = {}
    for tool in tools:
        categories.setdefault(tool.category, []).append(tool)
    return render(request, "home.html", {"categories": categories, "tool_count": len(tools)})


def tool_page(request, slug):
    tool = get_object_or_404(Tool, slug=slug, enabled=True)

    if tool.slug == "pdf-editor":
        return render(request, "tools/pdf_editor.html", {"tool": tool})

    if tool.slug == "pdf-merge":
        return render(request, "tools/pdf_merge.html", {"tool": tool})

    context = {
        "tool": tool,
        "options_partial": f"tools/options/{tool.slug}.html",
        "scene_partial": f"tools/scenes/{tool.category}.html",
        "accept": ",".join(tool.allowed_extensions),
        "multiple": tool.slug in ("pdf-merge", "image-to-pdf"),
    }
    return render(request, "tools/generic_tool.html", context)
