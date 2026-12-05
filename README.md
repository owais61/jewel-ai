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
Demo logins: a@demo.test, b@demo.test, c@demo.test. Password: `jewelai123` (demo only).

Current status, rules and the next task are in [HANDOFF.md](HANDOFF.md).
