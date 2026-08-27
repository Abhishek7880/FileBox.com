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
