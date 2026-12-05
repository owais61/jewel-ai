# HANDOFF

Read this file first, follow the rules, then continue from "Next task". What we build and the tech stack are in README.md.

## Rules
1. Do not redo finished work. Continue from "Next task".
2. After EVERY completed task, before starting another: update this file (Done, Next task, Notes), commit, and push to GitHub. Never leave this for the end, credits can run out at any time.
3. Do NOT add any tool, AI or company branding: no names, watermarks, "built with" lines, author or meta tags, badges, tool-named folders or config files. Commit messages must not name the tool either.
4. Do not add folders or files that are not needed. Keep the structure below.
5. Do not rewrite or force-push git history.
6. Keep changes small and run `python -m pytest -q` before committing.
7. The tenant (jeweller) is always taken from the login token, never from the request body.
8. Similarity scores are warnings, not proof of originality or copying. No QR codes: designs are identified by record ID and image fingerprint.

## Folder map
- `app/main.py`: all API routes (login, generate, list, review, approve, download, records)
- `app/db.py`: SQLite schema, demo users, append-only triggers
- `app/security.py`: password hashing, tokens
- `app/schemas.py`: Pydantic models
- `app/services/generator.py`: MOCK image generation (Phase 3 swaps in a real API)
- `app/services/embedder.py`: image to CLIP embedding (model `clip-ViT-B-32`, loaded on first use)
- `app/services/similarity.py`: similarity against the reference library (ChromaDB, cosine). All vector-database code stays here
- `scripts/index_references.py`: adds images from `data/reference_images/` to the library
- `app/services/quality.py`: basic size and blank-image check
- `app/services/records.py`: approve rules, fingerprint (SHA-256), record IDs (`DR-<tenant>-<year>-0001`)
- `ui/streamlit_app.py`: demo UI
- `tests/`: tests (10 passing; a small colour-histogram stand-in replaces CLIP in tests)
- `data/`: local database and images (not in git)

## Done
- Phase 1: login with 3 isolated demo jewellers, mock generation, quality check, approve and download blocked unless checks pass, append-only design records and download log, Streamlit UI.
- Phase 2 (code complete): real similarity with CLIP embeddings + ChromaDB (`embedder.py`, `similarity.py`, `scripts/index_references.py`). Score = highest cosine similarity (0-100) to any reference image; empty library gives 0.

## Next task
Phase 2 check, then Phase 3.
1. Run the real CLIP model once (it needs internet access to download `clip-ViT-B-32`; it could NOT be downloaded in the environment where Phase 2 was written, so only the test stand-in has been run). Put a few jewellery images in `data/reference_images/`, run `python -m scripts.index_references`, generate designs and confirm scores look sensible. Tune `HIGH_THRESHOLD` / `MEDIUM_THRESHOLD` in `similarity.py` on real examples.
2. Phase 3: replace `generator.py` with a hosted image-generation API call (same signature `generate_images(prompt, count) -> list[Path]`). Read the API key from an environment variable, never commit it. Add a test using a fake response.
3. Update this file.

## Later phases
- Phase 4: Docker, GitHub Actions running pytest, PostgreSQL.
- Also later: human review workflow, exclusivity rules, ownership report, security review.

## Notes
- With an empty reference library every score is 0 (all Low), so the demo shows no High warnings until reference images are indexed. High (70+) similarity blocks approval until regenerated or reviewed.
- Keep search code only in `similarity.py` so the vector database can be swapped (Qdrant or pgvector at scale).
