"""Similarity check.

MOCK: derives a repeatable score from the image bytes. Phase 2 replaces
`check_similarity` with CLIP embeddings + ChromaDB nearest search, filtered by
tenant rules. Keep the same signature so only this file changes.
A score is a warning signal, not proof of copying or originality.
"""
import hashlib
from pathlib import Path

HIGH_THRESHOLD = 70.0
MEDIUM_THRESHOLD = 40.0


def check_similarity(image_path: Path, tenant_id: str) -> float:
    digest = hashlib.sha256(Path(image_path).read_bytes()).digest()
    return round(5 + (int.from_bytes(digest[:4], "big") % 9100) / 100, 1)


def similarity_level(score: float) -> str:
    if score >= HIGH_THRESHOLD:
        return "High"
    if score >= MEDIUM_THRESHOLD:
        return "Medium"
    return "Low"
