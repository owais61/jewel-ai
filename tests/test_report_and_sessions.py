import pytest
from fastapi.testclient import TestClient

from app import db, main
from app.main import app
from tests.test_exclusivity import fixed_image_generator, generate  # noqa: F401 (fixture)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path))
    db.init_db()
    return TestClient(app)


def login(client, who="a"):
    r = client.post("/auth/login", json={"email": f"{who}@demo.test", "password": "jewelai123"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def approve_one(client, headers):
    design = generate(client, headers)[0]
    rec = client.post(f"/designs/{design['id']}/approve", headers=headers)
    assert rec.status_code == 200
    return rec.json()["record_id"], design["id"]


def test_report_shows_record_details(client, fixed_image_generator):
    a = login(client)
    record_id, design_id = approve_one(client, a)
    client.post(f"/designs/{design_id}/download", headers=a)
    r = client.get(f"/records/{record_id}/report", headers=a)
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    body = r.text
    assert record_id in body and design_id in body and "red ring" in body
    assert "data:image/jpeg;base64," in body
    assert "not legal proof" in body.lower()


def test_report_is_private_to_the_owner(client, fixed_image_generator):
    a, b = login(client, "a"), login(client, "b")
    record_id, _ = approve_one(client, a)
    assert client.get(f"/records/{record_id}/report", headers=b).status_code == 404
    assert client.get(f"/records/{record_id}/report").status_code == 401


def test_report_escapes_the_prompt(client, fixed_image_generator):
    a = login(client)
    r = client.post("/designs/generate", json={"prompt": "<script>alert(1)</script>", "count": 1},
                    headers=a)
    design_id = r.json()[0]["id"]
    record_id = client.post(f"/designs/{design_id}/approve", headers=a).json()["record_id"]
    body = client.get(f"/records/{record_id}/report", headers=a).text
    assert "<script>alert(1)</script>" not in body and "&lt;script&gt;" in body


def test_logout_ends_the_session(client):
    a = login(client)
    assert client.get("/designs", headers=a).status_code == 200
    assert client.post("/auth/logout", headers=a).status_code == 200
    assert client.get("/designs", headers=a).status_code == 401


def test_sessions_expire(client, monkeypatch):
    a = login(client)
    assert client.get("/designs", headers=a).status_code == 200
    monkeypatch.setattr(main, "SESSION_HOURS", 0)
    r = client.get("/designs", headers=a)
    assert r.status_code == 401 and "expired" in r.json()["detail"].lower()
