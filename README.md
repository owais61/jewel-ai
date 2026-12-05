# JewelAI

Platform where each jeweller creates, checks and protects their own jewellery designs.

## What we are building
- Each jeweller has a private account (own login, prompts, designs, history).
- Describe a design in a prompt, get 2-4 generated images.
- Every image gets a similarity check and a quality check.
- Approved or downloaded designs get an append-only design record (record ID, image fingerprint, scores, timestamp). No QR codes.
- A similarity score is a warning, not proof of originality or copying.

## Tech stack
- Python
- FastAPI + Pydantic (backend)
- SQLite now, PostgreSQL later (database)
- Streamlit (UI)
- Sentence-Transformers (CLIP) + ChromaDB (similarity, Phase 2)
- FLUX.1 schnell on Cloudflare Workers AI, free tier (image generation)
- pytest, Docker, GitHub Actions (Phase 4)

## Free image generation (optional)
Without keys the app draws simple placeholder images. For real images, create a free Cloudflare account, open Workers AI, use the REST API option, create a Workers AI API token, and copy your Account ID. Put them in a `.env` file (never commit it):
```
CLOUDFLARE_ACCOUNT_ID=your_account_id
CLOUDFLARE_API_TOKEN=your_token
```

## Run
```
pip install -r requirements.txt
uvicorn app.main:app --reload --env-file .env   # API on :8000
streamlit run ui/streamlit_app.py    # UI on :8501
python -m pytest -q                  # tests
```
Or run both in containers (the `.env` file is optional):
```
docker compose up --build    # UI on http://localhost:8501
```
The first generation downloads the similarity model, so it can take a few minutes.

Demo logins: a@demo.test, b@demo.test, c@demo.test. Password: `jewelai123` (demo only).

## Demo walkthrough
1. Sign in as `a@demo.test`, generate a design, approve one and download it. See it under Records.
2. Sign in as `b@demo.test` and generate the same prompt. Designs close to A's approved one show a protected warning and cannot be approved.

Without Cloudflare keys the placeholder images all look alike to the similarity model, so after one approval every design of another jeweller scores High. Use real images to show anything else.

To start the demo fresh, stop the app and delete the `data/` folder.

To check the whole flow automatically, start the app on a fresh `data/` folder and run `python scripts/demo_check.py`.

Current status, rules and the next task are in [HANDOFF.md](HANDOFF.md).
