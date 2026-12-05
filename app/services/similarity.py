"""Similarity check against a reference library, using CLIP embeddings + ChromaDB.

Only designs in the reference library can be compared. A score is a warning
signal, not proof of copying or originality. Keep all vector-database code in
this file so the database can be swapped later (Qdrant or pgvector).
"""
from pathlib import Path

import chromadb

from ..db import data_dir
from .embedder import embed_image

HIGH_THRESHOLD = 70.0
MEDIUM_THRESHOLD = 40.0
COLLECTION = "reference_designs"


def _collection():
    client = chromadb.PersistentClient(path=str(data_dir() / "chroma"))
    return client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})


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
    collection = _collection()
    if collection.count() == 0:
        return 0.0
    result = collection.query(query_embeddings=[embed_image(image_path)], n_results=1)
    distance = result["distances"][0][0]  # cosine distance = 1 - cosine similarity
    return round(max(0.0, min(1.0, 1.0 - distance)) * 100, 1)


def similarity_level(score: float) -> str:
    if score >= HIGH_THRESHOLD:
        return "High"
    if score >= MEDIUM_THRESHOLD:
        return "Medium"
    return "Low"
