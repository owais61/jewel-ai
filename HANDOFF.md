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
- `app/services/generator.py`: image generation: FLUX.1 schnell on Cloudflare Workers AI (free tier) when `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` are set, else a local placeholder
- `app/services/embedder.py`: image to CLIP embedding (model `clip-ViT-B-32`, loaded on first use)
- `app/services/similarity.py`: similarity (ChromaDB, cosine) against the reference library and other jewellers' protected (approved) designs. All vector-database code stays here
- `scripts/index_references.py`: adds images from `data/reference_images/` to the library
- `app/services/quality.py`: basic size and blank-image check
- `app/services/records.py`: approve rules, fingerprint (SHA-256), record IDs (`DR-<tenant>-<year>-0001`)
- `ui/streamlit_app.py`: demo UI
- `tests/`: tests (21 passing; a small colour-histogram stand-in replaces CLIP in tests)
- `data/`: local database and images (not in git)

## Done
- Phase 1: login with 3 isolated demo jewellers, mock generation, quality check, approve and download blocked unless checks pass, append-only design records and download log, Streamlit UI.
- Phase 2 (code complete): real similarity with CLIP embeddings + ChromaDB (`embedder.py`, `similarity.py`, `scripts/index_references.py`). Score = highest cosine similarity (0-100) to any reference image; empty library gives 0.

- Phase 3 (code complete): `generator.py` calls the free FLUX.1 schnell model on Cloudflare Workers AI (about 170 images a day on the free tier, no card). Clear error messages for bad credentials, daily limit reached and network failure (API returns 502). Falls back to placeholders without keys. Tested with a fake API response only; never run against the real service yet.

## Next task
Phase 5 (BACKEND DONE, UI and checks left): make designs exclusive, not just scored.
DONE in backend: points 1-4 below (auto-regenerate with max 2 retries per slot, protected index, first-approved-wins check on approve, DB migration), 21 tests passing. LEFT: point 5 (UI) and the notes.
1. Auto-regenerate: in `POST /designs/generate`, for each of the 4 slots regenerate only that slot (max 2 retries, so at most 3 images per slot) when similarity is High or quality fails. Delete discarded image files. Keep the last attempt and warn if still High. Store `attempts` on the design.
2. Protected index: on approve, add the image embedding to a second ChromaDB collection (`protected_designs`, metadata `tenant_id`). New candidates are also compared with OTHER tenants' protected designs only. Never reveal the other jeweller's image, prompt or identity. Store `match_source` (`reference` or `protected`).
3. On approve, re-check against other tenants' protected designs; if High, refuse (first approved wins).
4. DB: add columns `attempts`, `match_source` to `designs` with a small migration in `init_db` (existing `data/jewelai.db` files must keep working).
5. UI: show "Regenerated N times" and a generic warning for protected matches. Tests for each point. Update this file after each step.
Then: check both real services (Cloudflare keys, real CLIP) and tune thresholds; Phase 4 (Docker, GitHub Actions).

## Later phases
- Phase 4: Docker, GitHub Actions running pytest.
- Later: PostgreSQL.
- Also later: human review workflow, exclusivity rules, ownership report, security review.

## Notes
- With an empty reference library every score is 0 (all Low), so the demo shows no High warnings until reference images are indexed. High (70+) similarity blocks approval until regenerated or reviewed.
- Keep search code only in `similarity.py` so the vector database can be swapped (Qdrant or pgvector at scale).
