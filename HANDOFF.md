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
8. Similarity scores are warnings, not proof of originality or copying. Design records have no QR codes (identified by record ID and image fingerprint). The only QR is the jewellery passport for the finished physical piece.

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
- `app/services/model3d.py`: GLB 3D preview of an approved design (external TripoSR folder, `JEWELAI_3D_DIR`)
- `app/services/quality.py`: basic size and blank-image check
- `app/services/records.py`: approve rules, fingerprint (SHA-256), record IDs (`DR-<tenant>-<year>-0001`)
- `ui/streamlit_app.py`: demo UI (jeweller pages and the reviewer's review queue)
- `tests/`: tests (50 passing; a small colour-histogram stand-in replaces CLIP in tests)
- `Dockerfile`, `docker-compose.yml`, `.dockerignore`: run API (:8000) and UI (:8501) in containers, `data/` is a volume
- `.github/workflows/tests.yml`: `pytest` job runs the tests, `demo` job builds the containers and runs `scripts/demo_check.py` (pushes to main and pull requests)
- Jewellery passport routes live in `app/main.py` (`/records/{id}/passport`, `/passport/qr`, public `/p/{public_id}`), table `passports` in `app/db.py`, tests in `tests/test_passport.py`
- `data/`: local database and images (not in git)

## Done
- Phase 1: login with 3 isolated demo jewellers, mock generation, quality check, approve and download blocked unless checks pass, append-only design records and download log, Streamlit UI.
- Phase 2 (code complete): real similarity with CLIP embeddings + ChromaDB (`embedder.py`, `similarity.py`, `scripts/index_references.py`). Score = highest cosine similarity (0-100) to any reference image; empty library gives 0.

- Phase 3 (code complete): `generator.py` calls the free FLUX.1 schnell model on Cloudflare Workers AI (about 170 images a day on the free tier, no card). Clear error messages for bad credentials, daily limit reached and network failure (API returns 502). Falls back to placeholders without keys. Tested with a fake API response only; never run against the real service yet.
- Phase 5 (done; protected warning also checked with real CLIP on placeholder images): exclusive designs. Each of the 4 slots regenerates alone when similarity is High or quality fails (max 2 retries, discarded images deleted, `attempts` stored). Approved designs go into a protected index; new candidates are also compared with OTHER jewellers' protected designs (`match_source` = `protected`, nothing about the other jeweller is revealed). Approve re-checks, so the first approved design wins (409 for a later look-alike). Old database files are migrated automatically. UI shows attempts and a generic protected warning, and survives non-JSON server errors.
- GitHub Actions run for the Phase 4 commit checked: green, 21 tests passed.
- Demo UI fixes: status and Download button update right after Approve / Send for review, generate waits up to 10 minutes (first CLIP download is slow), a clear message if the API does not answer. Covered by `tests/test_ui.py`.
- Added `scripts/demo_check.py` (two-jeweller demo flow against a running API) and a `demo` job in the workflow that builds the containers and runs it with real CLIP. First run green: containers built, API and UI answered, reference indexing worked. Real CLIP: empty library scored 0; after A approved, B's 4 placeholder designs scored 95.5-98.2 (High, protected), each after 3 attempts.
- Human review (done, with UI): reviewer login `reviewer@demo.test`, review queue page, approve or reject with a note, append-only `reviews` table. A reviewer can approve a High match against the reference library but NOT one that matches another jeweller's protected design (409). Only drafts can be sent for review.
- Ownership report (done): `GET /records/{record_id}/report` returns a printable HTML page (image, fingerprint, scores, review, downloads, not-legal-proof note); Records page has a download button. Private to the owner, prompt is HTML-escaped.
- Session security (done): sessions expire after 12 h (`JEWELAI_SESSION_HOURS`), `POST /auth/logout`, the UI returns to the login page when a session expires.
- Reference library upload (done): reviewer-only page "Reference library" with the image count and a multi-file uploader. `POST /library/upload?filename=...` takes the raw image bytes (png, jpg, jpeg, webp, max 10 MB, checked with Pillow, filename cleaned, never overwrites), saves it in `data/reference_images/` and indexes it. `GET /library` gives the count. Jewellers get 403.
- Jewellery passport (done): after a record exists, the owner enters gold carat/weight, stones, maker and date once (append-only, 409 on a second try). `GET /records/{id}/passport/qr` gives a QR PNG pointing to the public page `/p/{public_id}` (no login, shows details, design image, record ID, fingerprint, a not-verified note). Records page has a form and QR download. Set `JEWELAI_PUBLIC_URL` to the real address so the QR works on phones. Details are self-declared, not verified.
- 46 tests pass. Checked end to end with the Streamlit test runner against a live API and a stand-in embedder.

- Thresholds are now env variables (`JEWELAI_HIGH_THRESHOLD`, `JEWELAI_MEDIUM_THRESHOLD`) and `python -m scripts.calibrate` suggests values from the reference images. User reported with 491 real reference images every score was 88-90+, so the 70/40 defaults are too low for real CLIP scores.
- Retries now use a random seed and add a random design direction to the prompt, so a retry is not a near copy of the rejected image. Not measured on real images yet.
- `scripts.calibrate` on the user's 491 reference images suggested HIGH 99 / MEDIUM 98.6: the folder probably has near-duplicates (nearest-other median very high), so it is not usable. The script now warns about this and also prints the score spread of generated designs from the database (one generated record scored 79.2).
- 3D preview (code complete): `POST/GET /records/{id}/model3d`, Records page button, viewer and download. Owner only; one GLB per record in `data/models/`. All tests and the demo job pass in GitHub Actions. Tested with a fake converter only; never run with real TripoSR.

## Next task
Check real image generation and tune the thresholds. Needs Cloudflare keys.
1. Set the two Cloudflare variables in `.env`, generate designs and confirm the images look right.
2. Add real jewellery images to `data/reference_images/`, run `python -m scripts.index_references`, and note scores for pairs that do and do not look alike. Tune `HIGH_THRESHOLD` / `MEDIUM_THRESHOLD` in `similarity.py` from those. If thresholds are too low, auto-regenerate burns the free image quota (up to 3 images per slot).
3. Run the demo walkthrough in README.md once in the browser, with real images.
4. Update this file.
5. Try **Generate 3D** with real TripoSR (setup in README.md).
6. Phone QR: set `JEWELAI_PUBLIC_URL` and start with `--host 0.0.0.0` (steps in README.md, section "QR on a phone"), scan a passport QR once.

## Later phases
- Later: PostgreSQL, private cloud storage, real expert-review tooling (assignment, audit views), security review before any real use (change the demo password, HTTPS, rate limits).

## Notes
- Phase 4: Docker files and the GitHub Actions workflow exist. The workflow builds and runs the containers (`demo` job).
- Thresholds: current env guess is HIGH=90, MEDIUM=85. The reference folder has near-duplicates, so calibrate is not trusted. Better: generate 10-15 real designs, then read `python -m scripts.calibrate` (generated-design score spread) and set the values from that.
- Not yet checked: the real image service, thresholds on real jewellery images, and the UI by eye in a browser.
- Placeholder images score above 95 against each other with CLIP, so `HIGH_THRESHOLD` 70 may also be too low for real jewellery. Not measured yet.
- GitHub Actions warns that `actions/checkout@v4` and `actions/setup-python@v5` target the deprecated Node.js 20 (still passes).
- Designs approved before Phase 5 are not in the protected index (only matters for old demo data).
- Exclusivity only works inside this system and its reference library. It is not a guarantee of worldwide uniqueness.
- With an empty reference library every score is 0 (all Low), so there are no High warnings until reference images are indexed or a design is approved. High (70+) similarity blocks approval until regenerated or reviewed.
- Keep search code only in `similarity.py` so the vector database can be swapped (Qdrant or pgvector at scale).
