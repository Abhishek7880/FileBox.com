from PIL import Image

from services.images.compress import run


def test_compress_reduces_size_and_stays_openable(tmp_path, make_image):
    img = make_image("photo.jpg", size=(1200, 1200))
    original_size = img.stat().st_size

    outputs = run([img], {"level": "high"}, tmp_path)

    assert outputs[0].path.stat().st_size <= original_size
    with Image.open(outputs[0].path) as result:
        result.verify()
