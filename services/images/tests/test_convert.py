from PIL import Image

from services.images.convert import run


def test_convert_png_to_webp(tmp_path, make_image):
    img = make_image("src.png")

    outputs = run([img], {"target_format": "webp"}, tmp_path)

    assert outputs[0].filename.endswith(".webp")
    with Image.open(outputs[0].path) as result:
        assert result.format == "WEBP"


def test_convert_unsupported_format_raises(tmp_path, make_image):
    import pytest

    img = make_image("src.png")
    with pytest.raises(ValueError):
        run([img], {"target_format": "not-a-format"}, tmp_path)
