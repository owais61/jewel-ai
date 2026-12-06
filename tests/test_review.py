import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app
from tests.test_exclusivity import fixed_image_generator, generate  # noqa: F401 (fixture)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path))
    db.init_db()
    return TestClient(app)


def login(client, who):
    r = client.post("/auth/login", json={"email": f"{who}@demo.test", "password": "jewelai123"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def make_high_and_send(client, headers):
    design = generate(client, headers)[0]
    with db.connect() as conn:  # simulate a high match against the reference library
        conn.execute("UPDATE designs SET similarity_level='High', similarity=88 WHERE id=?",
                     (design["id"],))
    r = client.post(f"/designs/{design['id']}/review", headers=headers)
    assert r.status_code == 200 and r.json()["status"] == "Under review"
    return design["id"]


def test_reviewer_login_has_role(client):
    r = client.post("/auth/login", json={"email": "reviewer@demo.test", "password": "jewelai123"})
    assert r.json()["role"] == "reviewer"


def test_jewellers_cannot_use_review_endpoints(client, fixed_image_generator):
    a = login(client, "a")
    assert client.get("/review/queue", headers=a).status_code == 403
    design_id = make_high_and_send(client, a)
    assert client.post(f"/review/{design_id}/decision", json={"decision": "approve"},
                       headers=a).status_code == 403
    assert client.post(f"/designs/{design_id}/approve", headers=a).status_code == 400


def test_reviewer_approves_after_human_review(client, fixed_image_generator):
    a, reviewer = login(client, "a"), login(client, "reviewer")
    design_id = make_high_and_send(client, a)
    queue = client.get("/review/queue", headers=reviewer).json()
    assert [q["design_id"] for q in queue] == [design_id]
    assert client.get(f"/review/{design_id}/image", headers=reviewer).status_code == 200
    r = client.post(f"/review/{design_id}/decision", json={"decision": "approve"},
                    headers=reviewer)
    assert r.status_code == 200 and r.json()["record_id"].startswith("DR-A-")
    records = client.get("/records", headers=a).json()
    assert records[0]["reviewed_by"] == "Reviewer"
    assert client.post(f"/designs/{design_id}/download", headers=a).status_code == 200
    assert client.get("/review/queue", headers=reviewer).json() == []


def test_reviewer_rejects_with_note(client, fixed_image_generator):
    a, reviewer = login(client, "a"), login(client, "reviewer")
    design_id = make_high_and_send(client, a)
    r = client.post(f"/review/{design_id}/decision",
                    json={"decision": "reject", "note": "Too close to a known pattern"},
                    headers=reviewer)
    assert r.status_code == 200
    mine = client.get("/designs", headers=a).json()[0]
    assert mine["status"] == "Rejected" and "known pattern" in mine["review_note"]
    assert client.post(f"/designs/{design_id}/approve", headers=a).status_code == 400
    assert client.post(f"/review/{design_id}/decision", json={"decision": "approve"},
                       headers=reviewer).status_code == 400  # already decided


def test_reviewer_cannot_override_another_jewellers_protected_design(client,
                                                                     fixed_image_generator):
    a, b, reviewer = login(client, "a"), login(client, "b"), login(client, "reviewer")
    first = generate(client, a)[0]
    assert client.post(f"/designs/{first['id']}/approve", headers=a).status_code == 200
    design_id = generate(client, b)[0]["id"]  # matches A's protected design
    client.post(f"/designs/{design_id}/review", headers=b)
    r = client.post(f"/review/{design_id}/decision", json={"decision": "approve"},
                    headers=reviewer)
    assert r.status_code == 409


def test_only_drafts_can_be_sent_for_review(client, fixed_image_generator):
    a = login(client, "a")
    design_id = make_high_and_send(client, a)
    assert client.post(f"/designs/{design_id}/review", headers=a).status_code == 400


def test_reviews_are_append_only(client, fixed_image_generator):
    a, reviewer = login(client, "a"), login(client, "reviewer")
    design_id = make_high_and_send(client, a)
    client.post(f"/review/{design_id}/decision", json={"decision": "reject", "note": "no"},
                headers=reviewer)
    with db.connect() as conn:
        with pytest.raises(Exception, match="append-only"):
            conn.execute("DELETE FROM reviews")
