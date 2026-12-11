"""JewelAI API. The tenant is always derived from the login token, never from the request."""
import base64
import html
import io
import os
import random
import re
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from PIL import Image

from . import db
import json

from .schemas import (DecisionIn, DesignOut, GenerateIn, LoginIn, LoginOut, PassportIn,
                      PassportOut, RecordOut, ReviewItem)
from .security import new_token, verify_password
from .services import generator, model3d, quality, records, similarity


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="JewelAI", lifespan=lifespan)


SESSION_HOURS = float(os.environ.get("JEWELAI_SESSION_HOURS", "12"))


def bearer_token(authorization: str) -> str:
    return authorization.removeprefix("Bearer ").strip()


def current_user(authorization: str = Header(default="")) -> dict:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT u.*, s.created_at AS session_started FROM users u"
            " JOIN sessions s ON s.user_id = u.id WHERE s.token = ?",
            (bearer_token(authorization),),
        ).fetchone()
    if not row:
        raise HTTPException(401, "Not signed in")
    started = row["session_started"]
    expired = not started or (
        records.utc_now() - datetime.fromisoformat(started) > timedelta(hours=SESSION_HOURS)
    )
    if expired:
        raise HTTPException(401, "Session expired. Sign in again.")
    return dict(row)


def design_out(row) -> DesignOut:
    ok, _ = records.can_approve(row)
    return DesignOut(
        id=row["id"], prompt=row["prompt"], similarity=row["similarity"],
        similarity_level=row["similarity_level"], quality=row["quality"],
        status=row["status"], created_at=row["created_at"], can_approve=ok,
        attempts=row["attempts"], match_source=row["match_source"],
        review_note=row["review_note"],
    )


def own_design(conn, design_id: str, user: dict):
    row = conn.execute(
        "SELECT * FROM designs WHERE id = ? AND tenant_id = ?", (design_id, user["tenant_id"])
    ).fetchone()
    if not row:
        raise HTTPException(404, "Design not found")
    return row


@app.get("/status")
def status():
    """Which image source is active: 'cloudflare' (real FLUX images) or 'mock' (placeholders)."""
    return {"image_provider": generator.provider()}


def current_reviewer(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "reviewer":
        raise HTTPException(403, "Reviewers only")
    return user


def create_record(conn, design, reviewed_by: str = ""):
    """Approve a design: write the append-only record and protect the design.
    Blocks designs too close to another jeweller's protected design (first approved wins)."""
    tenant_id = design["tenant_id"]
    conflict = similarity.check_protected(design["image_path"], tenant_id)
    if similarity.similarity_level(conflict) == "High":
        raise HTTPException(409, "Too similar to an already protected design. Regenerate.")
    now = records.utc_now()
    record_id = records.next_record_id(conn, tenant_id, now)
    conn.execute(
        "INSERT INTO records (record_id, tenant_id, user_id, design_id, prompt, fingerprint,"
        " similarity, quality, created_at, reviewed_by) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (record_id, tenant_id, design["user_id"], design["id"], design["prompt"],
         records.fingerprint(design["image_path"]), design["similarity"], design["quality"],
         now.isoformat(), reviewed_by),
    )
    conn.execute("UPDATE designs SET status = 'Approved' WHERE id = ?", (design["id"],))
    similarity.add_protected(design["image_path"], design["id"], tenant_id)
    return conn.execute(
        "SELECT *, 0 AS downloads FROM records WHERE record_id = ?", (record_id,)
    ).fetchone()


@app.post("/auth/login", response_model=LoginOut)
def login(body: LoginIn):
    with db.connect() as conn:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (body.email,)).fetchone()
        if not user or not verify_password(body.password, user["password_hash"]):
            raise HTTPException(401, "Wrong email or password")
        token = new_token()
        conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)",
                     (token, user["id"], records.utc_now().isoformat()))
    return LoginOut(token=token, name=user["name"], role=user["role"])


@app.post("/auth/logout")
def logout(authorization: str = Header(default="")):
    with db.connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (bearer_token(authorization),))
    return {"ok": True}


MAX_RETRIES = 2  # extra tries per slot, so at most 3 images are made per slot


VARIATIONS = [
    "different overall shape", "asymmetric layout", "floral motif", "geometric pattern",
    "minimalist and thin", "bold and chunky", "vintage filigree", "modern abstract",
    "nature inspired leaves", "tiered layers", "unusual stone setting", "twisted rope detail",
]


def make_candidate(prompt: str, tenant_id: str) -> dict:
    """Make one design. Regenerate (only this slot) while it is too similar or fails quality."""
    attempts = 0
    while True:
        # A retry with the same prompt tends to give a similar image, so change the
        # design direction on every retry (the seed also changes on every call).
        try_prompt = prompt if attempts == 0 else f"{prompt}, {random.choice(VARIATIONS)}"
        path = generator.generate_images(try_prompt, 1)[0]
        attempts += 1
        score, source = similarity.check_all(path, tenant_id)
        quality_result = quality.check_quality(path)
        too_similar = similarity.similarity_level(score) == "High"
        if (not too_similar and quality_result == "Pass") or attempts > MAX_RETRIES:
            return {"path": path, "score": score, "source": source,
                    "quality": quality_result, "attempts": attempts}
        path.unlink(missing_ok=True)  # discard this try and make a new one


@app.post("/designs/generate", response_model=list[DesignOut])
def generate(body: GenerateIn, user: dict = Depends(current_user)):
    now = records.utc_now().isoformat()
    candidates = []
    try:
        for _ in range(body.count):
            candidates.append(make_candidate(body.prompt, user["tenant_id"]))
    except generator.GenerationError as exc:
        if not candidates:
            raise HTTPException(502, str(exc))  # nothing made: report the problem
        # otherwise keep what was made (for example the free daily limit ran out)
    with db.connect() as conn:
        for c in candidates:
            conn.execute(
                "INSERT INTO designs (id, tenant_id, user_id, prompt, image_path, similarity,"
                " similarity_level, quality, status, created_at, attempts, match_source)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (uuid.uuid4().hex[:12], user["tenant_id"], user["id"], body.prompt,
                 str(c["path"]), c["score"], similarity.similarity_level(c["score"]),
                 c["quality"], "Draft", now, c["attempts"], c["source"]),
            )
        rows = conn.execute(
            "SELECT * FROM designs WHERE tenant_id = ? AND created_at = ? ORDER BY rowid",
            (user["tenant_id"], now),
        ).fetchall()
    return [design_out(r) for r in rows]


@app.get("/designs", response_model=list[DesignOut])
def list_designs(user: dict = Depends(current_user)):
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM designs WHERE tenant_id = ? ORDER BY rowid DESC", (user["tenant_id"],)
        ).fetchall()
    return [design_out(r) for r in rows]


@app.get("/designs/{design_id}/image")
def design_image(design_id: str, user: dict = Depends(current_user)):
    with db.connect() as conn:
        row = own_design(conn, design_id, user)
    return FileResponse(row["image_path"], media_type="image/png")


@app.post("/designs/{design_id}/review", response_model=DesignOut)
def send_for_review(design_id: str, user: dict = Depends(current_user)):
    with db.connect() as conn:
        row = own_design(conn, design_id, user)
        if row["status"] != "Draft":
            raise HTTPException(400, "Only a draft can be sent for review")
        conn.execute("UPDATE designs SET status = 'Under review' WHERE id = ?", (design_id,))
        row = own_design(conn, design_id, user)
    return design_out(row)


@app.post("/designs/{design_id}/approve", response_model=RecordOut)
def approve(design_id: str, user: dict = Depends(current_user)):
    with db.connect() as conn:
        row = own_design(conn, design_id, user)
        ok, reason = records.can_approve(row)
        if not ok:
            raise HTTPException(400, reason)
        rec = create_record(conn, row)
    return RecordOut(**dict(rec))


# ---- human review (reviewer role only) ----

def review_row(conn, design_id: str):
    row = conn.execute("SELECT * FROM designs WHERE id = ?", (design_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Design not found")
    return row


@app.get("/review/queue", response_model=list[ReviewItem])
def review_queue(reviewer: dict = Depends(current_reviewer)):
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT * FROM designs WHERE status = 'Under review' ORDER BY rowid"
        ).fetchall()
    return [ReviewItem(design_id=r["id"], tenant_id=r["tenant_id"], prompt=r["prompt"],
                       similarity=r["similarity"], similarity_level=r["similarity_level"],
                       quality=r["quality"], match_source=r["match_source"],
                       attempts=r["attempts"], created_at=r["created_at"]) for r in rows]


@app.get("/review/{design_id}/image")
def review_image(design_id: str, reviewer: dict = Depends(current_reviewer)):
    with db.connect() as conn:
        row = review_row(conn, design_id)
    if row["status"] != "Under review":
        raise HTTPException(404, "Design is not under review")
    return FileResponse(row["image_path"], media_type="image/png")


@app.post("/review/{design_id}/decision")
def review_decision(design_id: str, body: DecisionIn,
                    reviewer: dict = Depends(current_reviewer)):
    with db.connect() as conn:
        row = review_row(conn, design_id)
        if row["status"] != "Under review":
            raise HTTPException(400, "Design is not waiting for review")
        result = {"design_id": design_id, "decision": body.decision, "record_id": None}
        if body.decision == "approve":
            if row["quality"] != "Pass" or not row["scan_complete"]:
                raise HTTPException(400, "Quality check failed or scan not completed")
            result["record_id"] = create_record(conn, row, reviewed_by=reviewer["name"])["record_id"]
        else:
            conn.execute("UPDATE designs SET status = 'Rejected', review_note = ? WHERE id = ?",
                         (body.note, design_id))
        conn.execute(
            "INSERT INTO reviews (design_id, tenant_id, reviewer_id, decision, note, created_at)"
            " VALUES (?,?,?,?,?,?)",
            (design_id, row["tenant_id"], reviewer["id"], body.decision, body.note,
             records.utc_now().isoformat()),
        )
    return result


@app.post("/designs/{design_id}/download")
def download(design_id: str, user: dict = Depends(current_user)):
    with db.connect() as conn:
        row = own_design(conn, design_id, user)
        rec = conn.execute(
            "SELECT record_id FROM records WHERE design_id = ? AND tenant_id = ?",
            (design_id, user["tenant_id"]),
        ).fetchone()
        if row["status"] != "Approved" or not rec:
            raise HTTPException(400, "Only approved designs can be downloaded")
        conn.execute(
            "INSERT INTO downloads (record_id, tenant_id, user_id, created_at) VALUES (?,?,?,?)",
            (rec["record_id"], user["tenant_id"], user["id"], records.utc_now().isoformat()),
        )
    return FileResponse(row["image_path"], media_type="image/png",
                        filename=f"{rec['record_id']}.png")


@app.get("/records", response_model=list[RecordOut])
def list_records(user: dict = Depends(current_user)):
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT r.*, (SELECT COUNT(*) FROM downloads d WHERE d.record_id = r.record_id)"
            " AS downloads FROM records r WHERE r.tenant_id = ? ORDER BY r.rowid DESC",
            (user["tenant_id"],),
        ).fetchall()
    return [RecordOut(**dict(r)) for r in rows]


def thumbnail_data_uri(image_path: str, size: int = 420) -> str:
    with Image.open(image_path) as img:
        img = img.convert("RGB")
        img.thumbnail((size, size))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


@app.get("/records/{record_id}/report", response_class=HTMLResponse)
def ownership_report(record_id: str, user: dict = Depends(current_user)):
    """Printable record of when a design was approved in this system. Not legal proof."""
    with db.connect() as conn:
        rec = conn.execute("SELECT * FROM records WHERE record_id = ? AND tenant_id = ?",
                           (record_id, user["tenant_id"])).fetchone()
        if not rec:
            raise HTTPException(404, "Record not found")
        design = conn.execute("SELECT * FROM designs WHERE id = ?", (rec["design_id"],)).fetchone()
        owner = conn.execute("SELECT name FROM users WHERE id = ?", (rec["user_id"],)).fetchone()
        downloads = conn.execute("SELECT created_at FROM downloads WHERE record_id = ?"
                                 " ORDER BY id", (record_id,)).fetchall()
    esc = html.escape
    level = similarity.similarity_level(rec["similarity"])
    review = esc(rec["reviewed_by"]) if rec["reviewed_by"] else "Not needed (automatic checks passed)"
    log = "".join(f"<li>{esc(d['created_at'])}</li>" for d in downloads) or "<li>No downloads yet</li>"
    page = f"""<!doctype html><html><head><meta charset="utf-8">
<title>Design record {esc(record_id)}</title>
<style>body{{font-family:Arial,sans-serif;max-width:780px;margin:32px auto;color:#1b1a2e}}
h1{{font-size:24px}}table{{border-collapse:collapse;width:100%}}
td{{border-bottom:1px solid #ddd;padding:8px;vertical-align:top}}td:first-child{{width:200px;font-weight:bold}}
.note{{margin-top:24px;padding:12px;background:#f4efe3;font-size:14px}}code{{word-break:break-all}}</style>
</head><body>
<h1>Design record {esc(record_id)}</h1>
<p><img src="{thumbnail_data_uri(design['image_path'])}" alt="Approved design" width="300"></p>
<table>
<tr><td>Jeweller</td><td>{esc(owner['name'])}</td></tr>
<tr><td>Design ID</td><td>{esc(rec['design_id'])}</td></tr>
<tr><td>Prompt</td><td>{esc(rec['prompt'])}</td></tr>
<tr><td>Approved at (UTC)</td><td>{esc(rec['created_at'])}</td></tr>
<tr><td>Image fingerprint (SHA-256)</td><td><code>{esc(rec['fingerprint'])}</code></td></tr>
<tr><td>Similarity at approval</td><td>{rec['similarity']}% ({level})</td></tr>
<tr><td>Quality check</td><td>{esc(rec['quality'])}</td></tr>
<tr><td>Human review</td><td>{review}</td></tr>
<tr><td>Downloads</td><td><ul>{log}</ul></td></tr>
</table>
<div class="note">This record shows that the design was created and approved in this system at the
time above. The similarity score only compares against the reference library and protected designs
of this system. It is not legal proof of ownership, originality or registrability. Ask a legal
professional about design registration.</div>
</body></html>"""
    return HTMLResponse(page)


# ---- 3D preview (approved designs only: only they have a record) ----

@app.post("/records/{record_id}/model3d")
def create_model3d(record_id: str, user: dict = Depends(current_user)):
    with db.connect() as conn:
        rec = own_record(conn, record_id, user)
        design = own_design(conn, rec["design_id"], user)
    try:
        model3d.make_model(design["image_path"], rec["record_id"])
    except model3d.NotConfigured as exc:
        raise HTTPException(503, str(exc))
    except model3d.ModelError as exc:
        raise HTTPException(502, str(exc))
    return {"ready": True}


@app.get("/records/{record_id}/model3d")
def get_model3d(record_id: str, user: dict = Depends(current_user)):
    with db.connect() as conn:
        rec = own_record(conn, record_id, user)
    path = model3d.model_path(rec["record_id"])
    if not path.exists():
        raise HTTPException(404, "No 3D model yet")
    return FileResponse(path, media_type="model/gltf-binary", filename=f"{rec['record_id']}.glb")


# ---- jewellery passport (QR on the finished piece) ----

def public_base() -> str:
    return os.environ.get("JEWELAI_PUBLIC_URL", "http://localhost:8000").rstrip("/")


def own_record(conn, record_id: str, user: dict):
    rec = conn.execute("SELECT * FROM records WHERE record_id = ? AND tenant_id = ?",
                       (record_id, user["tenant_id"])).fetchone()
    if not rec:
        raise HTTPException(404, "Record not found")
    return rec


@app.post("/records/{record_id}/passport", response_model=PassportOut)
def create_passport(record_id: str, body: PassportIn, user: dict = Depends(current_user)):
    """One passport per record. Details cannot be edited afterwards (append-only)."""
    with db.connect() as conn:
        own_record(conn, record_id, user)
        if conn.execute("SELECT 1 FROM passports WHERE record_id = ?", (record_id,)).fetchone():
            raise HTTPException(409, "This record already has a passport")
        public_id = uuid.uuid4().hex[:16]
        conn.execute(
            "INSERT INTO passports (public_id, record_id, tenant_id, gold_carat, gold_weight_g,"
            " stones, maker, made_on, notes, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (public_id, record_id, user["tenant_id"], body.gold_carat, body.gold_weight_g,
             json.dumps([s.model_dump() for s in body.stones]), body.maker.strip(),
             body.made_on, body.notes.strip(), datetime.utcnow().isoformat(timespec="seconds")))
    return PassportOut(record_id=record_id, public_id=public_id,
                       url=f"{public_base()}/p/{public_id}")


@app.get("/records/{record_id}/passport", response_model=PassportOut)
def get_passport(record_id: str, user: dict = Depends(current_user)):
    with db.connect() as conn:
        own_record(conn, record_id, user)
        row = conn.execute("SELECT public_id FROM passports WHERE record_id = ?",
                           (record_id,)).fetchone()
    if not row:
        raise HTTPException(404, "No passport yet")
    return PassportOut(record_id=record_id, public_id=row["public_id"],
                       url=f"{public_base()}/p/{row['public_id']}")


@app.get("/records/{record_id}/passport/qr")
def passport_qr(record_id: str, user: dict = Depends(current_user)):
    import qrcode
    passport = get_passport(record_id, user)
    buf = io.BytesIO()
    qrcode.make(passport.url, box_size=10, border=2).save(buf, format="PNG")
    return Response(buf.getvalue(), media_type="image/png")


@app.get("/p/{public_id}", response_class=HTMLResponse)
def public_passport(public_id: str):
    """Public page opened by scanning the QR. Shows only the piece details, no account data."""
    with db.connect() as conn:
        p = conn.execute("SELECT * FROM passports WHERE public_id = ?", (public_id,)).fetchone()
        if not p:
            raise HTTPException(404, "Passport not found")
        rec = conn.execute("SELECT * FROM records WHERE record_id = ?", (p["record_id"],)).fetchone()
        design = conn.execute("SELECT image_path FROM designs WHERE id = ?",
                              (rec["design_id"],)).fetchone()
        owner = conn.execute("SELECT name FROM users WHERE id = ?", (rec["user_id"],)).fetchone()
    esc = html.escape
    stones = json.loads(p["stones"])
    stone_rows = "".join(
        f"<li>{esc(s['kind'])} x {s['count']}" + (f" ({s['carat']} ct total)" if s["carat"] else "")
        + "</li>" for s in stones) or "<li>No stones</li>"
    notes = f"<tr><td>Notes</td><td>{esc(p['notes'])}</td></tr>" if p["notes"] else ""
    page = f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Jewellery passport</title>
<style>body{{font-family:Arial,sans-serif;max-width:560px;margin:16px auto;padding:0 16px;color:#1b1a2e}}
img{{max-width:100%;border-radius:8px}}table{{border-collapse:collapse;width:100%}}
td{{border-bottom:1px solid #ddd;padding:8px;vertical-align:top}}td:first-child{{width:150px;font-weight:bold}}
.note{{margin-top:20px;padding:12px;background:#f4efe3;font-size:13px}}code{{word-break:break-all}}</style>
</head><body>
<h1>Jewellery passport</h1>
<p><img src="{thumbnail_data_uri(design['image_path'])}" alt="Design"></p>
<table>
<tr><td>Jeweller</td><td>{esc(owner['name'])}</td></tr>
<tr><td>Maker</td><td>{esc(p['maker'])}</td></tr>
<tr><td>Made on</td><td>{esc(p['made_on'])}</td></tr>
<tr><td>Gold</td><td>{p['gold_carat']} carat, {p['gold_weight_g']} g</td></tr>
<tr><td>Stones</td><td><ul>{stone_rows}</ul></td></tr>
{notes}
<tr><td>Design record</td><td>{esc(rec['record_id'])}</td></tr>
<tr><td>Design fingerprint</td><td><code>{esc(rec['fingerprint'])}</code></td></tr>
</table>
<div class="note">These details were entered by the jeweller and are not independently verified.
This page is not a hallmark, certificate or legal proof of ownership.</div>
</body></html>"""
    return HTMLResponse(page)


# ---- reference library (reviewer only) ----

LIBRARY_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


@app.get("/library")
def library_info(reviewer: dict = Depends(current_reviewer)):
    return {"count": similarity.reference_count()}


@app.post("/library/upload")
async def library_upload(request: Request, filename: str,
                         reviewer: dict = Depends(current_reviewer)):
    """Add one image (sent as the raw request body) to the reference library."""
    suffix = Path(filename).suffix.lower()
    if suffix not in LIBRARY_EXTENSIONS:
        raise HTTPException(400, "Only png, jpg, jpeg or webp images are allowed")
    data = await request.body()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Image is larger than 10 MB")
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
    except Exception:
        raise HTTPException(400, "This file is not a valid image")
    folder = db.data_dir() / "reference_images"
    folder.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9_-]", "_", Path(filename).stem)[:60] or "image"
    name, n = f"{stem}{suffix}", 1
    while (folder / name).exists():  # never overwrite an earlier reference image
        n += 1
        name = f"{stem}-{n}{suffix}"
    (folder / name).write_bytes(data)
    similarity.add_reference(folder / name, ref_id=name)
    return {"name": name, "count": similarity.reference_count()}
