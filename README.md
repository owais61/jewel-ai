# JewelAI

Platform where each jeweller creates, checks and protects their own jewellery designs.

## What we are building
- Each jeweller has a private account (own login, prompts, designs, history).
- Describe a design in a prompt, get 2-4 generated images.
- Every image gets a similarity check and a quality check.
- Approved or downloaded designs get an append-only design record (record ID, image fingerprint, scores, timestamp). Design records have no QR codes.
- Designs that look too similar are regenerated automatically, and designs approved by one jeweller are protected from look-alikes by another (first approved wins).
- A human reviewer can approve or reject flagged designs. Every record has a printable ownership report.
- 3D preview: an approved design can be turned into a rotatable 3D model (GLB). The back is guessed, so it is not a manufacturing file.
- Jewellery passport: for the finished piece, a QR opens a public page with gold carat and weight, stones, maker and date (entered by the jeweller, not verified).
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

## 3D preview of approved designs (optional, free)
Install [TripoSR](https://github.com/VAST-AI-Research/TripoSR) (MIT) in a separate folder with its own virtual environment, following its README (PyTorch first). Then add to `.env`:
```
JEWELAI_3D_DIR=C:/path/to/TripoSR
JEWELAI_3D_PYTHON=C:/path/to/TripoSR/.venv/Scripts/python.exe   # Linux/Mac: .venv/bin/python
```
On the Records page press **Generate 3D**, then view or download the GLB. The first run downloads the model. It runs on an NVIDIA GPU if present, else on the CPU (much slower). It is not included in the Docker setup.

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

## QR on a phone (same Wi-Fi)
The passport QR points to `JEWELAI_PUBLIC_URL`, so a phone needs the computer's address, not `localhost`. Find the computer's local IP (for example `192.168.1.20`), then add to `.env`:
```
JEWELAI_PUBLIC_URL=http://192.168.1.20:8000
```
Start the API so other devices can reach it, and allow port 8000 in the firewall:
```
uvicorn app.main:app --host 0.0.0.0 --env-file .env
```
Generate the QR again after changing the address (old QR images keep the old address). In Docker the API already listens on all addresses.

Demo logins: a@demo.test, b@demo.test, c@demo.test (jewellers) and reviewer@demo.test (reviewer). Password: `jewelai123` (demo only). Sessions expire after 12 hours (`JEWELAI_SESSION_HOURS`).

## Demo walkthrough
1. Sign in as `a@demo.test`, generate a design, approve one and download it. See it under Records.
2. Sign in as `b@demo.test` and generate the same prompt. Designs close to A's approved one show a protected warning and cannot be approved.

3. On any card press **Send for review**. Sign in as `reviewer@demo.test`, open the review queue and approve or reject with a note. The jeweller sees the result.
4. As the reviewer, open **Reference library** to see how many images are indexed and to upload more (only upload images you may use).
5. Open **Records** as a jeweller and download the ownership report for a record.

Without Cloudflare keys the placeholder images all look alike to the similarity model, so after one approval every design of another jeweller scores High. Use real images to show anything else.

To start the demo fresh, stop the app and delete the `data/` folder.

To check the whole flow automatically, start the app on a fresh `data/` folder and run `python scripts/demo_check.py`.

Current status, rules and the next task are in [HANDOFF.md](HANDOFF.md).
