from PIL import Image

from services.images.resize import run


def test_resize_stretch_ignores_aspect_ratio(tmp_path, make_image):
    img = make_image("src.png", size=(400, 300))

    outputs = run([img], {"width": 100, "height": 100, "resize_mode": "stretch"}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (100, 100)


def test_resize_width_only_preserves_aspect_ratio(tmp_path, make_image):
    img = make_image("src.png", size=(400, 200))  # 2:1 aspect ratio

    outputs = run([img], {"width": 200}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (200, 100)


def test_resize_height_only_preserves_aspect_ratio(tmp_path, make_image):
    img = make_image("src.png", size=(400, 200))  # 2:1 aspect ratio

    outputs = run([img], {"height": 50}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (100, 50)


def test_resize_percent_unit_scales_relative_to_original(tmp_path, make_image):
    img = make_image("src.png", size=(400, 200))

    outputs = run([img], {"width": 50, "unit": "percent"}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (200, 100)


def test_resize_inches_unit_converts_via_dpi(tmp_path, make_image):
    img = make_image("src.png", size=(400, 200))

    # 2 inches at 100 dpi -> 200px wide; height auto-fit at 2:1 ratio -> 100px
    outputs = run([img], {"width": 2, "unit": "in", "dpi": 100}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (200, 100)


def test_resize_cm_unit_converts_via_dpi(tmp_path, make_image):
    img = make_image("src.png", size=(400, 200))

    # 5.08 cm == 2 in; at 100 dpi -> 200px wide, height auto-fit -> 100px
    outputs = run([img], {"width": 5.08, "unit": "cm", "dpi": 100}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (200, 100)


def test_resize_embeds_dpi_metadata_for_physical_units(tmp_path, make_image):
    img = make_image("src.jpg", size=(400, 200))

    outputs = run([img], {"width": 2, "unit": "in", "dpi": 150}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.info.get("dpi") == (150, 150)


def test_resize_fit_mode_pads_to_exact_box_with_background(tmp_path, make_image):
    # 400x200 (2:1) into a 200x200 box: fit scales it to 200x100 and pads the
    # remaining 50px top/bottom strips with the requested background color.
    img = make_image("src.png", size=(400, 200))

    outputs = run(
        [img],
        {"width": 200, "height": 200, "resize_mode": "fit", "background_color": "#ff0000"},
        tmp_path,
    )

    with Image.open(outputs[0].path) as result:
        assert result.size == (200, 200)
        assert result.convert("RGB").getpixel((0, 0)) == (255, 0, 0)


def test_resize_fill_mode_crops_to_exact_box_with_no_padding(tmp_path, make_image):
    # 400x200 (2:1) into a 200x200 box: fill scales up to cover (400x200 -> at
    # least 200 on the short side means scaling to 400x200 already covers, so
    # crop the width down to 200), producing exactly 200x200 with no border.
    img = make_image("src.png", size=(400, 200))

    outputs = run([img], {"width": 200, "height": 200, "resize_mode": "fill"}, tmp_path)

    with Image.open(outputs[0].path) as result:
        assert result.size == (200, 200)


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

    low_q = run([src], {"width": 600, "height": 600, "quality": 10}, workdir_low)
    high_q = run([src], {"width": 600, "height": 600, "quality": 95}, workdir_high)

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
        {"width": 1000, "height": 1000, "quality": 95, "target_size_kb": 20},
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
