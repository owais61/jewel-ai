"""Image generation.

MOCK: draws a simple gem-like placeholder. Phase 3 replaces `generate_images`
with a call to a hosted image API. Keep the same signature.
"""
import random
import uuid
from pathlib import Path

from PIL import Image, ImageDraw

from ..db import data_dir

SIZE = 512


def generate_images(prompt: str, count: int = 4) -> list[Path]:
    out_dir = data_dir() / "images"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for _ in range(count):
        seed = random.SystemRandom().randrange(1_000_000)
        rng = random.Random(seed)
        base = tuple(rng.randrange(20, 70) for _ in range(3))
        img = Image.new("RGB", (SIZE, SIZE), base)
        draw = ImageDraw.Draw(img)
        cx = cy = SIZE // 2
        for ring in range(6, 0, -1):
            r = ring * 38
            color = tuple(min(255, c + rng.randrange(40, 200)) for c in base)
            points = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
            draw.polygon(points, outline=color, fill=None, width=3)
        path = out_dir / f"{uuid.uuid4().hex[:12]}.png"
        img.save(path)
        paths.append(path)
    return paths
