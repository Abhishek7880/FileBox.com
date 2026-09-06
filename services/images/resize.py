import io
from pathlib import Path

from PIL import Image

from apps.jobs.registry import register_tool
from services import OutputFile

_CM_PER_INCH = 2.54
_MAX_SAVE_ATTEMPTS = 12
_MIN_QUALITY = 10
_MIN_DIMENSION = 32


def _to_pixels(value: float, unit: str, dpi: int, orig_px: float) -> float:
    if unit == "in":
        return value * dpi
    if unit == "cm":
        return (value / _CM_PER_INCH) * dpi
    if unit == "percent":
        return orig_px * (value / 100)
    return value  # "px"


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    hex_color = (hex_color or "#ffffff").lstrip("#")
    if len(hex_color) != 6:
        return (255, 255, 255)
    return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))


def _resolve_target_box(width, height, unit, dpi, orig_w, orig_h):
    """Returns (target_w, target_h, both_given) -- both_given is False when
    only one dimension was supplied, in which case the caller should derive
    the other proportionally regardless of resize mode (there's no box to
    stretch/fit/fill into yet, just a single constraint)."""
    target_w = _to_pixels(float(width), unit, dpi, orig_w) if width not in (None, "") else None
    target_h = _to_pixels(float(height), unit, dpi, orig_h) if height not in (None, "") else None

    if target_w and not target_h:
        target_h = orig_h * (target_w / orig_w)
        return max(1, round(target_w)), max(1, round(target_h)), False
    if target_h and not target_w:
        target_w = orig_w * (target_h / orig_h)
        return max(1, round(target_w)), max(1, round(target_h)), False
    return max(1, round(target_w)), max(1, round(target_h)), True


def _apply_resize_mode(img: Image.Image, target_w: int, target_h: int, mode: str, background_rgb) -> Image.Image:
    if mode == "stretch":
        return img.resize((target_w, target_h), Image.LANCZOS)

    if mode == "fill":
        # Cover the box (scale up to the larger ratio), then center-crop the
        # overflow so the output is exactly target_w x target_h with nothing
        # left empty -- some of the original image content gets cropped off.
        scale = max(target_w / img.width, target_h / img.height)
        scaled_w, scaled_h = max(1, round(img.width * scale)), max(1, round(img.height * scale))
        scaled = img.resize((scaled_w, scaled_h), Image.LANCZOS)
        left = (scaled_w - target_w) // 2
        top = (scaled_h - target_h) // 2
        return scaled.crop((left, top, left + target_w, top + target_h))

    # "fit" (default): scale to fit entirely within the box (nothing cropped),
    # then pad the leftover space with the background color so the output is
    # still exactly target_w x target_h.
    scale = min(target_w / img.width, target_h / img.height)
    scaled_w, scaled_h = max(1, round(img.width * scale)), max(1, round(img.height * scale))
    scaled = img.resize((scaled_w, scaled_h), Image.LANCZOS)
    if scaled_w == target_w and scaled_h == target_h:
        return scaled
    canvas_mode = "RGBA" if scaled.mode in ("RGBA", "LA") else "RGB"
    canvas = Image.new(canvas_mode, (target_w, target_h), background_rgb)
    offset = ((target_w - scaled_w) // 2, (target_h - scaled_h) // 2)
    canvas.paste(scaled, offset, scaled if scaled.mode == "RGBA" else None)
    return canvas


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
    if unit not in ("px", "in", "cm", "percent"):
        raise ValueError(f"Unsupported unit '{unit}'.")
    dpi = int(options.get("dpi") or 96)
    resize_mode = options.get("resize_mode", "fit")
    if resize_mode not in ("fit", "fill", "stretch"):
        raise ValueError(f"Unsupported resize_mode '{resize_mode}'.")
    background_rgb = _hex_to_rgb(options.get("background_color"))
    quality = int(options.get("quality") or 85)
    quality = min(100, max(1, quality))
    target_size_kb = options.get("target_size_kb")

    if width in (None, "") and height in (None, ""):
        raise ValueError("At least one of 'width' or 'height' is required.")

    src = input_paths[0]
    with Image.open(src) as img:
        fmt = img.format or "PNG"
        orig_w, orig_h = img.size

        target_w, target_h, both_given = _resolve_target_box(width, height, unit, dpi, orig_w, orig_h)
        if both_given:
            resized = _apply_resize_mode(img, target_w, target_h, resize_mode, background_rgb)
        else:
            # Only one dimension was supplied -- the other was already derived
            # proportionally, so this is just a plain aspect-preserving resize.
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
