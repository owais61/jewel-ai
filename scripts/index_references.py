"""Index every image in data/reference_images/ into the similarity library.

Usage: python -m scripts.index_references [folder]
"""
import sys
from pathlib import Path

from app.db import data_dir
from app.services import similarity

EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def main(folder: Path) -> int:
    images = sorted(p for p in folder.glob("*") if p.suffix.lower() in EXTENSIONS)
    for path in images:
        similarity.add_reference(path, ref_id=path.name)
    print(f"Indexed {len(images)} images. Library size: {similarity.reference_count()}")
    return len(images)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else data_dir() / "reference_images")
