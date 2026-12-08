"""Similarity check against a reference library, using CLIP embeddings + ChromaDB.

Only designs in the reference library can be compared. A score is a warning
signal, not proof of copying or originality. Keep all vector-database code in
this file so the database can be swapped later (Qdrant or pgvector).
"""
from pathlib import Path

import chromadb

import os

from ..db import data_dir
from .embedder import embed_image

# Defaults are a guess. Measure with `python -m scripts.calibrate` and set the two
# environment variables instead of editing code.
HIGH_THRESHOLD = float(os.environ.get("JEWELAI_HIGH_THRESHOLD", "70"))
MEDIUM_THRESHOLD = float(os.environ.get("JEWELAI_MEDIUM_THRESHOLD", "40"))
COLLECTION = "reference_designs"
PROTECTED = "protected_designs"


def _collection(name: str = COLLECTION):
    client = chromadb.PersistentClient(path=str(data_dir() / "chroma"))
    return client.get_or_create_collection(name, metadata={"hnsw:space": "cosine"})


def _score(collection, vector, where=None) -> float:
    """Highest similarity (0-100) to anything in the collection; 0.0 if nothing matches."""
    if collection.count() == 0:
        return 0.0
    kwargs = {"where": where} if where else {}
    try:
        result = collection.query(query_embeddings=[vector], n_results=1, **kwargs)
    except Exception:  # no entries match the filter
        return 0.0
    if not result["distances"][0]:
        return 0.0
    return round(max(0.0, min(1.0, 1.0 - result["distances"][0][0])) * 100, 1)


def add_reference(image_path: Path, ref_id: str) -> None:
    """Add (or replace) one reference image in the library."""
    _collection().upsert(
        ids=[ref_id],
        embeddings=[embed_image(image_path)],
        metadatas=[{"source": Path(image_path).name}],
    )


def reference_count() -> int:
    return _collection().count()


def check_similarity(image_path: Path, tenant_id: str) -> float:
    """Highest similarity (0-100) between the image and any reference design.
    Returns 0.0 when the library is empty."""
    return _score(_collection(), embed_image(image_path))


def add_protected(image_path: Path, design_id: str, tenant_id: str) -> None:
    """Add an approved design to the protected index (used for exclusivity)."""
    _collection(PROTECTED).upsert(
        ids=[design_id],
        embeddings=[embed_image(image_path)],
        metadatas=[{"tenant_id": tenant_id}],
    )


def check_protected(image_path: Path, tenant_id: str) -> float:
    """Highest similarity to approved designs of OTHER jewellers. Reveals nothing about them."""
    return _score(_collection(PROTECTED), embed_image(image_path),
                  where={"tenant_id": {"$ne": tenant_id}})


def check_all(image_path: Path, tenant_id: str) -> tuple[float, str]:
    """Worst (highest) score of the reference library and other tenants' protected designs.
    Returns (score, source) where source is "reference" or "protected"."""
    vector = embed_image(image_path)
    reference = _score(_collection(), vector)
    protected = _score(_collection(PROTECTED), vector, where={"tenant_id": {"$ne": tenant_id}})
    return (protected, "protected") if protected > reference else (reference, "reference")


def similarity_level(score: float) -> str:
    if score >= HIGH_THRESHOLD:
        return "High"
    if score >= MEDIUM_THRESHOLD:
        return "Medium"
    return "Low"
