"""Plugin registry mapping a Tool.slug to its processing service function.

Each service function has the signature:
    run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]
"""

TOOL_REGISTRY = {}


def register_tool(slug):
    def decorator(fn):
        TOOL_REGISTRY[slug] = fn
        return fn

    return decorator


def get_handler(slug):
    try:
        return TOOL_REGISTRY[slug]
    except KeyError:
        raise LookupError(f"No processing handler registered for tool '{slug}'")
