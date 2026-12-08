import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app
from tests.test_exclusivity import fixed_image_generator  # noqa: F401 (fixture)
from tests.test_report_and_sessions import approve_one, login

BODY = {"gold_carat": 22, "gold_weight_g": 12.5, "maker": "Ravi <b>Works</b>",
        "made_on": "2026-12-01", "stones": [{"kind": "Diamond", "count": 3, "carat": 0.6}]}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path))
    db.init_db()
    return TestClient(app)


def test_passport_flow_and_public_page(client, fixed_image_generator):
    a = login(client)
    record_id, _ = approve_one(client, a)
    r = client.post(f"/records/{record_id}/passport", json=BODY, headers=a)
    assert r.status_code == 200
    public_id = r.json()["public_id"]
    page = client.get(f"/p/{public_id}")  # no login needed
    assert page.status_code == 200
    assert "22 carat" in page.text and "12.5 g" in page.text and "Diamond" in page.text
    assert "<b>Works" not in page.text  # escaped
    assert "not independently verified" in page.text
    qr = client.get(f"/records/{record_id}/passport/qr", headers=a)
    assert qr.status_code == 200 and qr.content.startswith(b"\x89PNG")


def test_one_passport_per_record_and_private_to_owner(client, fixed_image_generator):
    a, b = login(client), login(client, "b")
    record_id, _ = approve_one(client, a)
    assert client.post(f"/records/{record_id}/passport", json=BODY, headers=a).status_code == 200
    assert client.post(f"/records/{record_id}/passport", json=BODY, headers=a).status_code == 409
    assert client.post(f"/records/{record_id}/passport", json=BODY, headers=b).status_code == 404
    assert client.get(f"/records/{record_id}/passport", headers=b).status_code == 404
    assert client.get("/p/doesnotexist").status_code == 404


def test_bad_details_rejected(client, fixed_image_generator):
    a = login(client)
    record_id, _ = approve_one(client, a)
    bad = dict(BODY, gold_carat=30)
    assert client.post(f"/records/{record_id}/passport", json=bad, headers=a).status_code == 422
