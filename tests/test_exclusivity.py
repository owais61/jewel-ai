import shutil
import sqlite3
import uuid

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app import db
from app.main import app
from app.services import generator, similarity


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path))
    db.init_db()
    return TestClient(app)


@pytest.fixture()
def fixed_image_generator(tmp_path, monkeypatch):
    """Every generated image is a copy of the same picture."""
    source = tmp_path / "fixed.png"
    img = Image.new("RGB", (300, 300), (200, 40, 40))
    ImageDraw.Draw(img).ellipse((60, 60, 240, 240), fill=(250, 250, 250))
    img.save(source)
    calls = []

    def fake(prompt, count=4):
        out_dir = db.data_dir() / "images"
        out_dir.mkdir(parents=True, exist_ok=True)
        paths = []
        for _ in range(count):
            target = out_dir / f"{uuid.uuid4().hex[:12]}.png"
            shutil.copy(source, target)
            paths.append(target)
        calls.append(count)
        return paths

    monkeypatch.setattr(generator, "generate_images", fake)
    return calls


def login(client, who):
    r = client.post("/auth/login", json={"email": f"{who}@demo.test", "password": "jewelai123"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def generate(client, headers, count=1):
    r = client.post("/designs/generate", json={"prompt": "red ring", "count": count},
                    headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def image_files(tmp_path):
    return list((tmp_path / "images").glob("*.png"))


def test_regenerates_only_until_not_high(client, tmp_path, monkeypatch, fixed_image_generator):
    scores = iter([(90.0, "reference"), (85.0, "reference"), (20.0, "reference")])
    monkeypatch.setattr(similarity, "check_all", lambda path, tenant: next(scores))
    design = generate(client, login(client, "a"))[0]
    assert design["attempts"] == 3 and design["similarity_level"] == "Low"
    assert len(fixed_image_generator) == 3 and len(image_files(tmp_path)) == 1


def test_retries_are_capped(client, tmp_path, monkeypatch, fixed_image_generator):
    monkeypatch.setattr(similarity, "check_all", lambda path, tenant: (95.0, "reference"))
    design = generate(client, login(client, "a"))[0]
    assert design["attempts"] == 3 and design["can_approve"] is False
    assert len(fixed_image_generator) == 3 and len(image_files(tmp_path)) == 1


def test_other_jewellers_protected_designs_block_new_ones(client, fixed_image_generator):
    a, b = login(client, "a"), login(client, "b")
    mine = generate(client, a)[0]
    assert client.post(f"/designs/{mine['id']}/approve", headers=a).status_code == 200
    again = generate(client, a)[0]  # own protected designs do not count as a conflict
    assert again["similarity_level"] == "Low"
    blocked = generate(client, b)[0]
    assert blocked["match_source"] == "protected"
    assert blocked["similarity_level"] == "High" and blocked["can_approve"] is False
    assert set(blocked) == {"id", "prompt", "similarity", "similarity_level", "quality",
                            "status", "created_at", "can_approve", "attempts", "match_source",
                            "review_note"}


def test_first_approved_wins(client, fixed_image_generator):
    a, b = login(client, "a"), login(client, "b")
    late = generate(client, b)[0]  # made before anyone approved
    assert late["can_approve"] is True
    first = generate(client, a)[0]
    assert client.post(f"/designs/{first['id']}/approve", headers=a).status_code == 200
    r = client.post(f"/designs/{late['id']}/approve", headers=b)
    assert r.status_code == 409 and "protected" in r.json()["detail"]


def test_old_database_gets_new_columns(tmp_path, monkeypatch):
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path))
    conn = sqlite3.connect(tmp_path / "jewelai.db")
    conn.execute("CREATE TABLE designs (id TEXT PRIMARY KEY, tenant_id TEXT, user_id INTEGER,"
                 " prompt TEXT, image_path TEXT, similarity REAL, similarity_level TEXT,"
                 " quality TEXT, scan_complete INTEGER DEFAULT 1, status TEXT DEFAULT 'Draft',"
                 " created_at TEXT)")
    conn.commit()
    conn.close()
    db.init_db()
    with db.connect() as c:
        columns = {r["name"] for r in c.execute("PRAGMA table_info(designs)")}
    assert {"attempts", "match_source"} <= columns
