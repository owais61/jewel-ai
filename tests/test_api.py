import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path))
    db.init_db()
    return TestClient(app)


def login(client, who="a"):
    r = client.post("/auth/login", json={"email": f"{who}@demo.test", "password": "jewelai123"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def generate(client, headers):
    r = client.post("/designs/generate", json={"prompt": "gold ring with diamonds", "count": 4},
                    headers=headers)
    assert r.status_code == 200
    return r.json()


def test_login_rejects_wrong_password(client):
    r = client.post("/auth/login", json={"email": "a@demo.test", "password": "nope"})
    assert r.status_code == 401


def test_requires_login(client):
    assert client.get("/designs").status_code == 401


def test_generate_returns_four_checked_designs(client):
    designs = generate(client, login(client))
    assert len(designs) == 4
    assert all(d["quality"] in ("Pass", "Fail") for d in designs)


def test_tenant_isolation(client):
    a, b = login(client, "a"), login(client, "b")
    designs = generate(client, a)
    assert client.get("/designs", headers=b).json() == []
    assert client.get(f"/designs/{designs[0]['id']}/image", headers=b).status_code == 404
    assert client.post(f"/designs/{designs[0]['id']}/approve", headers=b).status_code == 404


def test_approve_creates_record_and_download_is_logged(client):
    h = login(client)
    ok = next(d for d in (x for _ in range(20) for x in generate(client, h)) if d["can_approve"])
    rec = client.post(f"/designs/{ok['id']}/approve", headers=h)
    assert rec.status_code == 200
    assert rec.json()["record_id"].startswith("DR-A-")
    assert len(rec.json()["fingerprint"]) == 64
    assert client.post(f"/designs/{ok['id']}/download", headers=h).status_code == 200
    records = client.get("/records", headers=h).json()
    assert len(records) == 1 and records[0]["downloads"] == 1


def test_cannot_approve_or_download_blocked_design(client):
    h = login(client)
    design = generate(client, h)[0]
    with db.connect() as conn:  # simulate a high-similarity match
        conn.execute("UPDATE designs SET similarity_level = 'High', similarity = 90 WHERE id = ?",
                     (design["id"],))
    assert client.post(f"/designs/{design['id']}/approve", headers=h).status_code == 400
    assert client.post(f"/designs/{design['id']}/download", headers=h).status_code == 400


def test_records_are_append_only(client):
    h = login(client)
    ok = next(d for d in (x for _ in range(20) for x in generate(client, h)) if d["can_approve"])
    client.post(f"/designs/{ok['id']}/approve", headers=h)
    with db.connect() as conn:
        with pytest.raises(Exception, match="append-only"):
            conn.execute("UPDATE records SET quality = 'Fail'")
        with pytest.raises(Exception, match="append-only"):
            conn.execute("DELETE FROM records")
