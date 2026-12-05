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
- `scripts/demo_check.py`: end-to-end demo check against a running API
- `scripts/index_references.py`: adds images from `data/reference_images/` to the library
- `app/services/quality.py`: basic size and blank-image check
- `app/services/records.py`: approve rules, fingerprint (SHA-256), record IDs (`DR-<tenant>-<year>-0001`)
- `ui/streamlit_app.py`: demo UI
- `tests/`: tests (22 passing; a small colour-histogram stand-in replaces CLIP in tests)
- `Dockerfile`, `docker-compose.yml`, `.dockerignore`: run API (:8000) and UI (:8501) in containers, `data/` is a volume
- `.github/workflows/tests.yml`: runs `python -m pytest -q` on every push
- `data/`: local database and images (not in git)

## Done
- Phase 1: login with 3 isolated demo jewellers, mock generation, quality check, approve and download blocked unless checks pass, append-only design records and download log, Streamlit UI.
- Phase 2 (code complete): real similarity with CLIP embeddings + ChromaDB (`embedder.py`, `similarity.py`, `scripts/index_references.py`). Score = highest cosine similarity (0-100) to any reference image; empty library gives 0.

- Phase 3 (code complete): `generator.py` calls the free FLUX.1 schnell model on Cloudflare Workers AI (about 170 images a day on the free tier, no card). Clear error messages for bad credentials, daily limit reached and network failure (API returns 502). Falls back to placeholders without keys. Tested with a fake API response only; never run against the real service yet.
- Phase 5 (done, tested with a stand-in embedder only): exclusive designs. Each of the 4 slots regenerates alone when similarity is High or quality fails (max 2 retries, discarded images deleted, `attempts` stored). Approved designs go into a protected index; new candidates are also compared with OTHER jewellers' protected designs (`match_source` = `protected`, nothing about the other jeweller is revealed). Approve re-checks, so the first approved design wins (409 for a later look-alike). Old database files are migrated automatically. UI shows attempts and a generic protected warning, and survives non-JSON server errors.
- GitHub Actions run for the Phase 4 commit checked: green, 21 tests passed.
- Demo UI fixes: status and Download button update right after Approve / Send for review, generate waits up to 10 minutes (first CLIP download is slow), a clear message if the API does not answer. Covered by `tests/test_ui.py`.
- Added `scripts/demo_check.py` (two-jeweller demo flow against a running API) and a `demo` job in the workflow that builds the containers and runs it with real CLIP. Result of the first run not yet recorded.

## Next task
Check both real services and the Docker build. These need a machine with open internet, Cloudflare keys and a running Docker daemon.
1. With real internet and keys: set the two Cloudflare variables in `.env`, generate designs and confirm images look right (image comes back as base64 in `result.image`). Run real CLIP once, check the reference library (`python -m scripts.index_references`), and tune `HIGH_THRESHOLD` / `MEDIUM_THRESHOLD` in `similarity.py` on real examples. If every design scores High, thresholds are too low: the auto-regenerate would then burn the free image quota (up to 3 images per slot), so tune before heavy use.
2. Two-jeweller test by hand: approve a design as `a@demo.test`, then generate the same prompt as `b@demo.test` and look for the "protected" warning.
3. Try `docker compose up --build` once (written but not run: the build needs internet to download torch).
4. Update this file.

## Later phases
- Phase 4: Docker, GitHub Actions running pytest.
- Later: PostgreSQL.
- Also later: human review workflow, exclusivity rules, ownership report, security review.

## Notes
- Phase 4: Docker files and the GitHub Actions workflow exist. The workflow is green; the Docker build has not been run.
- Items 1-3 of "Next task" were not attempted in the last session: no keys, no access to Cloudflare or the CLIP model host, no Docker daemon.
- GitHub Actions warns that `actions/checkout@v4` and `actions/setup-python@v5` target the deprecated Node.js 20 (still passes).
- Designs approved before Phase 5 are not in the protected index (only matters for old demo data).
- Exclusivity only works inside this system and its reference library. It is not a guarantee of worldwide uniqueness.
- With an empty reference library every score is 0 (all Low), so the demo shows no High warnings until reference images are indexed. High (70+) similarity blocks approval until regenerated or reviewed.
- Keep search code only in `similarity.py` so the vector database can be swapped (Qdrant or pgvector at scale).
