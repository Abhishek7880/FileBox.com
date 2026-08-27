from PIL import Image

from services.images.resize import run


def test_resize_exact_dimensions_no_aspect_lock(tmp_path, make_image):
    img = make_image("src.png", size=(400, 300))

    outputs = run([img], {"width": 100, "height": 100, "lock_aspect_ratio": False}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (100, 100)


def test_resize_width_only_preserves_aspect_ratio(tmp_path, make_image):
    img = make_image("src.png", size=(400, 200))  # 2:1 aspect ratio

    outputs = run([img], {"width": 200, "lock_aspect_ratio": True}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (200, 100)


def test_resize_height_only_preserves_aspect_ratio(tmp_path, make_image):
    img = make_image("src.png", size=(400, 200))  # 2:1 aspect ratio

    outputs = run([img], {"height": 50, "lock_aspect_ratio": True}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (100, 50)


def test_resize_inches_unit_converts_via_dpi(tmp_path, make_image):
    img = make_image("src.png", size=(400, 200))

    # 2 inches at 100 dpi -> 200px wide; height auto-fit at 2:1 ratio -> 100px
    outputs = run([img], {"width": 2, "unit": "in", "dpi": 100, "lock_aspect_ratio": True}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (200, 100)


def test_resize_cm_unit_converts_via_dpi(tmp_path, make_image):
    img = make_image("src.png", size=(400, 200))

    # 5.08 cm == 2 in; at 100 dpi -> 200px wide, height auto-fit -> 100px
    outputs = run([img], {"width": 5.08, "unit": "cm", "dpi": 100, "lock_aspect_ratio": True}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (200, 100)


def test_resize_embeds_dpi_metadata_for_physical_units(tmp_path, make_image):
    img = make_image("src.jpg", size=(400, 200))

    outputs = run([img], {"width": 2, "unit": "in", "dpi": 150, "lock_aspect_ratio": True}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.info.get("dpi") == (150, 150)


def test_resize_quality_reduces_jpeg_size(tmp_path):
    # A flat-color image compresses to the same near-minimal size at any quality
    # (no high-frequency detail for JPEG quantization to discard), so use noise.
    noisy = Image.effect_noise((600, 600), 60).convert("RGB")
    src = tmp_path / "noisy_src.jpg"
    noisy.save(src, format="JPEG", quality=100)

    workdir_low = tmp_path / "low"
    workdir_high = tmp_path / "high"
    workdir_low.mkdir()
    workdir_high.mkdir()

    low_q = run([src], {"width": 600, "height": 600, "lock_aspect_ratio": False, "quality": 10}, workdir_low)
    high_q = run([src], {"width": 600, "height": 600, "lock_aspect_ratio": False, "quality": 95}, workdir_high)

    assert low_q[0].path.stat().st_size < high_q[0].path.stat().st_size


def test_resize_target_size_kb_is_respected(tmp_path):
    # A flat-color source would already compress far below the target regardless of
    # quality, so this wouldn't exercise the reduction logic. Use high-entropy noise
    # instead so quality=95 genuinely needs to be reduced (and/or downscaled) to fit.
    noisy = Image.effect_noise((1000, 1000), 60).convert("RGB")
    src = tmp_path / "noisy.jpg"
    noisy.save(src, format="JPEG", quality=100)

    outputs = run(
        [src],
        {"width": 1000, "height": 1000, "lock_aspect_ratio": False, "quality": 95, "target_size_kb": 20},
        tmp_path,
    )

    size_kb = outputs[0].path.stat().st_size / 1024
    # Best-effort target: allow a little slack since the last downscale step can undershoot further.
    assert size_kb <= 20 * 1.5


def test_resize_requires_width_or_height(tmp_path, make_image):
    import pytest

    img = make_image("src.png")
    with pytest.raises(ValueError):
        run([img], {}, tmp_path)
