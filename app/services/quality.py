"""Basic quality check: image must be big enough and not blank."""
from pathlib import Path

from PIL import Image, ImageStat

MIN_SIZE = 256
MIN_VARIATION = 5.0


def check_quality(image_path: Path) -> str:
    with Image.open(image_path) as img:
        if min(img.size) < MIN_SIZE:
            return "Fail"
        spread = max(ImageStat.Stat(img.convert("L")).stddev)
    return "Pass" if spread >= MIN_VARIATION else "Fail"
