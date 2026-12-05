# HANDOFF

Read this first. Update it after every task (see CLAUDE.md / AGENTS.md).

## Project
JewelAI: platform where each jeweller creates, checks and protects their own jewellery designs.
Goal now: a working demo to show a senior, then replace mocks with real parts phase by phase.

## Stack
Python, FastAPI + Pydantic (backend), SQLite (database), Streamlit (UI), pytest.
Later: Sentence-Transformers (CLIP) + ChromaDB, hosted image API, PostgreSQL, Docker, GitHub Actions.

## Run
```
pip install -r requirements.txt
uvicorn app.main:app --reload        # API on :8000
streamlit run ui/streamlit_app.py    # UI on :8501
python -m pytest -q                  # tests
```
Demo logins: a@demo.test, b@demo.test, c@demo.test. Password: `jewelai123` (demo only).

## Folder map
- `app/main.py`: all API routes (login, generate, list, review, approve, download, records)
- `app/db.py`: SQLite schema, demo users, append-only triggers
- `app/security.py`: password hashing, tokens
- `app/schemas.py`: Pydantic models
- `app/services/generator.py`: MOCK image generation (Phase 3 swaps in a real API)
- `app/services/similarity.py`: MOCK similarity (Phase 2 swaps in CLIP + ChromaDB)
- `app/services/quality.py`: basic size and blank-image check
- `app/services/records.py`: approve rules, fingerprint (SHA-256), record IDs (`DR-<tenant>-<year>-0001`)
- `ui/streamlit_app.py`: demo UI
- `tests/test_api.py`: tests (7 passing)
- `data/`: local database and images (not in git)

## Done
- Phase 1 complete: login with 3 isolated demo jewellers, mock generation of 4 images, mock similarity and quality check, approve and download blocked unless checks pass, append-only design records and download log, Streamlit UI, 7 passing tests.

## Next task
Phase 2: replace `similarity.py` mock with real similarity.
1. Add `app/services/embedder.py` (sentence-transformers CLIP model `clip-ViT-B-32`) that turns an image into an embedding.
2. Store reference images' embeddings in ChromaDB under `data/chroma/`, with `tenant_id` in metadata.
3. `check_similarity(image_path, tenant_id)` returns the highest similarity score (0-100) against the reference collection. Keep the same signature and thresholds.
4. Add a small `scripts/` loader to index images from `data/reference_images/`.
5. Add tests, update this file.

## Later phases
- Phase 3: real image-generation API in `generator.py` (same signature).
- Phase 4: Docker, GitHub Actions running pytest, PostgreSQL.
- Also later: human review workflow, exclusivity rules, ownership report, security review.

## Notes
- Mock similarity is a repeatable score from the image bytes. High (70+) similarity blocks approval until regenerated or reviewed.
- Keep search code only in `similarity.py` so the vector database can be swapped (Qdrant or pgvector at scale).
- A similarity score is a warning, not proof of originality.
