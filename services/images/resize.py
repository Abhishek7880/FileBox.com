import io
from pathlib import Path

from PIL import Image

from apps.jobs.registry import register_tool
from services import OutputFile

_CM_PER_INCH = 2.54
_MAX_SAVE_ATTEMPTS = 12
_MIN_QUALITY = 10
_MIN_DIMENSION = 32


def _to_pixels(value: float, unit: str, dpi: int) -> float:
    if unit == "in":
        return value * dpi
    if unit == "cm":
        return (value / _CM_PER_INCH) * dpi
    return value  # "px"


def _resolve_dimensions(width, height, unit, dpi, lock_aspect_ratio, orig_w, orig_h):
    target_w = _to_pixels(float(width), unit, dpi) if width not in (None, "") else None
    target_h = _to_pixels(float(height), unit, dpi) if height not in (None, "") else None

    if lock_aspect_ratio:
        if target_w and not target_h:
            target_h = orig_h * (target_w / orig_w)
        elif target_h and not target_w:
            target_w = orig_w * (target_h / orig_h)
        elif target_w and target_h:
            # requested box, preserving aspect ratio (fit within, like image-to-pdf's a4 mode)
            scale = min(target_w / orig_w, target_h / orig_h)
            target_w, target_h = orig_w * scale, orig_h * scale
    else:
        target_w = target_w or orig_w
        target_h = target_h or orig_h

    return max(1, round(target_w)), max(1, round(target_h))


def _save_bytes(img: Image.Image, fmt: str, quality: int | None, save_kwargs: dict) -> bytes:
    buf = io.BytesIO()
    kwargs = dict(save_kwargs)
    kwargs["optimize"] = True
    if quality is not None:
        kwargs["quality"] = quality
    img.save(buf, format=fmt, **kwargs)
    return buf.getvalue()


def _save_within_target_size(
    img: Image.Image, fmt: str, start_quality: int, target_kb: int, save_kwargs: dict
) -> bytes:
    """Best-effort: reduce quality first (lossy formats), then downscale resolution,
    until the encoded size fits under target_kb — or give up after a bounded number
    of attempts and return the smallest result found."""
    target_bytes = target_kb * 1024
    supports_quality = fmt in ("JPEG", "WEBP")
    best = _save_bytes(img, fmt, start_quality if supports_quality else None, save_kwargs)
    if len(best) <= target_bytes:
        return best

    if supports_quality:
        quality = start_quality
        for _ in range(6):
            quality = max(_MIN_QUALITY, quality - 15)
            candidate = _save_bytes(img, fmt, quality, save_kwargs)
            if len(candidate) < len(best):
                best = candidate
            if len(candidate) <= target_bytes:
                return candidate
            if quality <= _MIN_QUALITY:
                break

    # Quality alone wasn't enough (or the format is lossless like PNG) — downscale instead.
    scale = 1.0
    working = img
    quality_floor = _MIN_QUALITY if supports_quality else None
    for _ in range(_MAX_SAVE_ATTEMPTS):
        scale *= 0.85
        w = max(_MIN_DIMENSION, round(img.width * scale))
        h = max(_MIN_DIMENSION, round(img.height * scale))
        if w == working.width and h == working.height:
            break
        working = img.resize((w, h), Image.LANCZOS)
        candidate = _save_bytes(working, fmt, quality_floor, save_kwargs)
        if len(candidate) < len(best):
            best = candidate
        if len(candidate) <= target_bytes or w <= _MIN_DIMENSION or h <= _MIN_DIMENSION:
            return candidate
    return best


@register_tool("image-resize")
def run(input_paths: list[Path], options: dict, workdir: Path) -> list[OutputFile]:
    width = options.get("width")
    height = options.get("height")
    unit = options.get("unit", "px")
    if unit not in ("px", "in", "cm"):
        raise ValueError(f"Unsupported unit '{unit}'.")
    dpi = int(options.get("dpi") or 96)
    lock_aspect_ratio = options.get("lock_aspect_ratio", True)
    quality = int(options.get("quality") or 85)
    quality = min(100, max(1, quality))
    target_size_kb = options.get("target_size_kb")

    if width in (None, "") and height in (None, ""):
        raise ValueError("At least one of 'width' or 'height' is required.")

    src = input_paths[0]
    with Image.open(src) as img:
        fmt = img.format or "PNG"
        orig_w, orig_h = img.size

        target_w, target_h = _resolve_dimensions(
            width, height, unit, dpi, lock_aspect_ratio, orig_w, orig_h
        )
        resized = img.resize((target_w, target_h), Image.LANCZOS)

        save_kwargs = {}
        if unit in ("in", "cm"):
            # Embed physical DPI so the output prints/displays at the requested size.
            save_kwargs["dpi"] = (dpi, dpi)

        if target_size_kb:
            data = _save_within_target_size(resized, fmt, quality, int(target_size_kb), save_kwargs)
        else:
            data = _save_bytes(resized, fmt, quality if fmt in ("JPEG", "WEBP") else None, save_kwargs)

        output_path = workdir / f"resized{src.suffix}"
        output_path.write_bytes(data)

    return [OutputFile(path=output_path, filename=output_path.name, content_type=Image.MIME.get(fmt, ""))]
