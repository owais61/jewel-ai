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
- Hosted image-generation API (Phase 3)
- pytest, Docker, GitHub Actions (Phase 4)

## Run
```
pip install -r requirements.txt
uvicorn app.main:app --reload        # API on :8000
streamlit run ui/streamlit_app.py    # UI on :8501
python -m pytest -q                  # tests
```
Demo logins: a@demo.test, b@demo.test, c@demo.test. Password: `jewelai123` (demo only).

Current status, rules and the next task are in [HANDOFF.md](HANDOFF.md).
