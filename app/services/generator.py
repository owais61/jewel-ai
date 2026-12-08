"""Image generation.

Uses a free hosted model (FLUX.1 schnell on Cloudflare Workers AI) when
CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN are set. Without them it falls
back to a simple local placeholder so the demo still runs.
Signature to keep: generate_images(prompt, count) -> list[Path]
"""
import base64
import io
import os
import random
import uuid
from pathlib import Path

import requests
from PIL import Image, ImageDraw

from ..db import data_dir

SIZE = 512
MODEL = "@cf/black-forest-labs/flux-1-schnell"
URL = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/" + MODEL
STEPS = 4
STYLE = ", jewellery design, studio product photo, plain background"


class GenerationError(Exception):
    """Image generation failed. The message is safe to show to the user."""


def provider() -> str:
    if os.environ.get("CLOUDFLARE_ACCOUNT_ID") and os.environ.get("CLOUDFLARE_API_TOKEN"):
        return "cloudflare"
    return "mock"


def _out_dir() -> Path:
    path = data_dir() / "images"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _cloudflare_image(prompt: str) -> Path:
    account = os.environ["CLOUDFLARE_ACCOUNT_ID"]
    token = os.environ["CLOUDFLARE_API_TOKEN"]
    try:
        r = requests.post(
            URL.format(account=account),
            headers={"Authorization": f"Bearer {token}"},
            json={"prompt": prompt + STYLE, "steps": STEPS, "seed": random.randint(0, 2**31 - 1)},
            timeout=90,
        )
    except requests.RequestException:
        raise GenerationError("Could not reach the image service. Try again.")
    if r.status_code in (401, 403):
        raise GenerationError("Image service credentials are not valid.")
    if r.status_code == 429:
        raise GenerationError("Free daily image limit reached. Try again tomorrow.")
    if not r.ok:
        raise GenerationError("Image service failed. Try again.")
    try:
        raw = base64.b64decode(r.json()["result"]["image"])
        image = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception:
        raise GenerationError("Image service returned an unreadable image.")
    path = _out_dir() / f"{uuid.uuid4().hex[:12]}.png"
    image.save(path)
    return path


def _mock_image() -> Path:
    rng = random.Random(random.SystemRandom().randrange(1_000_000))
    base = tuple(rng.randrange(20, 70) for _ in range(3))
    img = Image.new("RGB", (SIZE, SIZE), base)
    draw = ImageDraw.Draw(img)
    cx = cy = SIZE // 2
    for ring in range(6, 0, -1):
        r = ring * 38
        color = tuple(min(255, c + rng.randrange(40, 200)) for c in base)
        draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)],
                     outline=color, fill=None, width=3)
    path = _out_dir() / f"{uuid.uuid4().hex[:12]}.png"
    img.save(path)
    return path


def generate_images(prompt: str, count: int = 4) -> list[Path]:
    if provider() == "cloudflare":
        return [_cloudflare_image(prompt) for _ in range(count)]
    return [_mock_image() for _ in range(count)]
