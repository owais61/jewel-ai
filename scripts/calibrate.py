"""Suggest similarity thresholds from the reference images.

For every image, finds its closest OTHER image in the folder. These "nearest neighbour"
scores show what normal, different-but-similar jewellery looks like. A look-alike should
score clearly above them.

Usage: python -m scripts.calibrate [folder]
"""
import sys
from pathlib import Path

import numpy as np

from app.db import data_dir
from app.services.embedder import embed_image

EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def main(folder: Path) -> None:
    paths = sorted(p for p in folder.rglob("*") if p.suffix.lower() in EXTENSIONS)
    if len(paths) < 10:
        print(f"Need at least 10 images in {folder}, found {len(paths)}.")
        return
    vectors = np.array([embed_image(p) for p in paths], dtype=float)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    sims = vectors @ vectors.T * 100
    np.fill_diagonal(sims, -1)
    nearest = sims.max(axis=1)
    p50, p90, p99 = (float(np.percentile(nearest, q)) for q in (50, 90, 99))
    print(f"{len(paths)} images. Closest-other-image score: "
          f"median {p50:.1f}, 90th percentile {p90:.1f}, 99th percentile {p99:.1f}, "
          f"max {nearest.max():.1f}")
    if p50 > 97:
        print("WARNING: most images have a near-identical twin in the folder (duplicates or "
              "augmented copies). These numbers are too high to use. Remove duplicates, or "
              "use the scores of generated designs below.")
    high, medium = min(99.0, round(p99 + 1, 1)), round(p90, 1)
    print("Suggested start (then check a few real look-alike pairs by eye):")
    print(f"  JEWELAI_HIGH_THRESHOLD={high}")
    print(f"  JEWELAI_MEDIUM_THRESHOLD={medium}")
    print("Put these in .env, restart the API. Near-copies should still score above HIGH.")
    generated_scores()


def generated_scores() -> None:
    """Scores the app already gave to generated designs (what really matters)."""
    from app.db import connect

    with connect() as conn:
        scores = [r[0] for r in conn.execute("SELECT similarity FROM designs")]
    if len(scores) < 8:
        print(f"\nOnly {len(scores)} generated designs so far. Generate more, then run again.")
        return
    q = {k: float(np.percentile(scores, k)) for k in (10, 50, 75, 90)}
    print(f"\nGenerated designs ({len(scores)}): lowest {min(scores):.1f}, "
          f"10th {q[10]:.1f}, median {q[50]:.1f}, 75th {q[75]:.1f}, "
          f"90th {q[90]:.1f}, highest {max(scores):.1f}")
    print("Good start: MEDIUM near the median, HIGH near the 90th percentile "
          f"(about {q[50]:.0f} and {q[90]:.0f}). Adjust by looking at real look-alike pairs.")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else data_dir() / "reference_images")
