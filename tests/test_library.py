import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import db
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path))
    db.init_db()
    return TestClient(app)


def login(client, who):
    r = client.post("/auth/login", json={"email": f"{who}@demo.test", "password": "jewelai123"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def png_bytes(color=(200, 30, 30)):
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, format="PNG")
    return buf.getvalue()


def upload(client, headers, filename, content):
    return client.post("/library/upload", params={"filename": filename}, content=content,
                       headers=headers)


def test_reviewer_adds_images_to_the_library(client, tmp_path):
    reviewer = login(client, "reviewer")
    assert client.get("/library", headers=reviewer).json() == {"count": 0}
    r = upload(client, reviewer, "ring.png", png_bytes())
    assert r.status_code == 200 and r.json() == {"name": "ring.png", "count": 1}
    assert (tmp_path / "reference_images" / "ring.png").exists()
    assert client.get("/library", headers=reviewer).json() == {"count": 1}


def test_same_name_never_overwrites(client, tmp_path):
    reviewer = login(client, "reviewer")
    upload(client, reviewer, "ring.png", png_bytes((10, 10, 10)))
    r = upload(client, reviewer, "ring.png", png_bytes((250, 250, 250)))
    assert r.json() == {"name": "ring-2.png", "count": 2}


def test_jewellers_cannot_use_the_library(client):
    a = login(client, "a")
    assert client.get("/library", headers=a).status_code == 403
    assert upload(client, a, "ring.png", png_bytes()).status_code == 403
    assert client.post("/library/upload", params={"filename": "x.png"}).status_code == 401


def test_bad_uploads_are_rejected(client, monkeypatch):
    reviewer = login(client, "reviewer")
    assert upload(client, reviewer, "notes.txt", b"hello").status_code == 400
    assert upload(client, reviewer, "fake.png", b"not an image").status_code == 400
    monkeypatch.setattr("app.main.MAX_UPLOAD_BYTES", 10)
    assert upload(client, reviewer, "big.png", png_bytes()).status_code == 413


def test_filename_cannot_escape_the_folder(client, tmp_path):
    reviewer = login(client, "reviewer")
    r = upload(client, reviewer, "../../evil name.png", png_bytes())
    assert r.status_code == 200
    assert r.json()["name"] == "evil_name.png"
    assert (tmp_path / "reference_images" / "evil_name.png").exists()
    assert not (tmp_path.parent / "evil_name.png").exists()


def test_uploaded_image_is_used_for_similarity(client, tmp_path):
    from app.services import similarity
    reviewer = login(client, "reviewer")
    upload(client, reviewer, "ring.png", png_bytes())
    probe = tmp_path / "probe.png"
    probe.write_bytes(png_bytes())
    assert similarity.check_similarity(probe, "A") >= 99
