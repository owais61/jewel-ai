import pytest
from PIL import Image

from app.services import embedder


def color_histogram(path):
    """Tiny stand-in for CLIP in tests: similar images give similar vectors."""
    with Image.open(path) as img:
        hist = img.convert("RGB").resize((64, 64)).histogram()
    vector = [float(sum(hist[i : i + 32])) for i in range(0, len(hist), 32)]
    norm = sum(v * v for v in vector) ** 0.5 or 1.0
    return [v / norm for v in vector]


@pytest.fixture(autouse=True)
def fake_embedder():
    embedder.set_embedder(color_histogram)
    yield
    embedder.set_embedder(None)
