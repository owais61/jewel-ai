"""Image -> embedding (a list of numbers) using a CLIP model.

The model is loaded once, on first use. Tests replace it with `set_embedder`.
"""
from pathlib import Path
from typing import Callable

from PIL import Image

MODEL_NAME = "clip-ViT-B-32"

_model = None
_override: Callable[[Path], list[float]] | None = None


def set_embedder(fn: Callable[[Path], list[float]] | None) -> None:
    """Use a custom embedding function (for tests). Pass None to restore CLIP."""
    global _override
    _override = fn


def embed_image(image_path: Path) -> list[float]:
    if _override is not None:
        return _override(Path(image_path))
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(MODEL_NAME)
    with Image.open(image_path) as img:
        vector = _model.encode(img.convert("RGB"), normalize_embeddings=True)
    return vector.tolist()
