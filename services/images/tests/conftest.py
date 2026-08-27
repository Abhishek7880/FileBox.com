import pytest
from PIL import Image


@pytest.fixture
def make_image(tmp_path):
    def _make(name: str = "src.png", size=(400, 300), color=(200, 100, 50)):
        path = tmp_path / name
        Image.new("RGB", size, color=color).save(path)
        return path

    return _make
