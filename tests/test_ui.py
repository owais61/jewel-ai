from pathlib import Path

import requests
from streamlit.testing.v1 import AppTest

UI = str(Path(__file__).resolve().parents[1] / "ui" / "streamlit_app.py")


class Reply:
    ok = True
    status_code = 200

    def __init__(self, data=None):
        self.data = data
        self.content = b""

    def json(self):
        return self.data


def design(status):
    return {"id": "d1", "prompt": "gold ring", "similarity": 0.0, "similarity_level": "Low",
            "quality": "Pass", "status": status, "can_approve": status == "Draft",
            "attempts": 1, "match_source": "reference"}


def button(app, label):
    return next(b for b in app.button if b.label == label)


def test_approve_updates_the_create_page(monkeypatch):
    state = {"status": "Draft"}

    def fake(method, url, **kw):
        if url.endswith("/approve"):
            state["status"] = "Approved"
            return Reply({"record_id": "DR-A-2026-0001"})
        if url.endswith("/designs"):
            return Reply([design(state["status"])])
        failed = Reply()
        failed.ok = False  # no image needed for this test
        failed.status_code = 404
        return failed

    monkeypatch.setattr(requests, "request", fake)
    app = AppTest.from_file(UI)
    app.session_state["token"] = "t"
    app.session_state["name"] = "Jeweller A"
    app.session_state["latest"] = [design("Draft")]
    app.run()
    assert button(app, "Download").disabled
    button(app, "Approve").click().run()
    assert not button(app, "Download").disabled
    assert button(app, "Approve").disabled
    assert app.success[0].value == "Record created: DR-A-2026-0001"


def test_reviewer_sees_only_the_review_queue(monkeypatch):
    item = {"design_id": "d9", "tenant_id": "A", "prompt": "gold ring", "similarity": 88.0,
            "similarity_level": "High", "quality": "Pass", "match_source": "reference",
            "attempts": 3, "created_at": "2026-12-06T10:00:00+00:00"}
    sent = []

    def fake(method, url, **kw):
        if url.endswith("/review/queue"):
            return Reply([item])
        if url.endswith("/decision"):
            sent.append(kw["json"])
            return Reply({"decision": kw["json"]["decision"], "record_id": None})
        failed = Reply()
        failed.ok = False
        failed.status_code = 404
        return failed

    monkeypatch.setattr(requests, "request", fake)
    app = AppTest.from_file(UI)
    app.session_state["token"] = "t"
    app.session_state["name"] = "Reviewer"
    app.session_state["role"] = "reviewer"
    app.run()
    assert app.header[0].value == "Review queue"
    assert [r.label for r in app.sidebar.radio] == ["Menu"]
    assert app.sidebar.radio[0].options == ["Review queue", "Reference library"]
    app.text_input[0].set_value("Looks like a known pattern")
    button(app, "Reject").click().run()
    assert sent == [{"decision": "reject", "note": "Looks like a known pattern"}]


def test_expired_session_returns_to_login(monkeypatch):
    expired = Reply()
    expired.ok = False
    expired.status_code = 401
    monkeypatch.setattr(requests, "request", lambda *a, **k: expired)
    app = AppTest.from_file(UI)
    app.session_state["token"] = "old"
    app.session_state["name"] = "Jeweller A"
    app.run()
    app.sidebar.radio[0].set_value("My designs").run()  # this page calls the API
    assert "token" not in app.session_state
    assert "Session expired" in app.info[0].value


def test_reviewer_library_page_shows_the_count(monkeypatch):
    def fake(method, url, **kw):
        if url.endswith("/library"):
            return Reply({"count": 490})
        failed = Reply()
        failed.ok = False
        failed.status_code = 404
        return failed

    monkeypatch.setattr(requests, "request", fake)
    app = AppTest.from_file(UI)
    app.session_state["token"] = "t"
    app.session_state["name"] = "Reviewer"
    app.session_state["role"] = "reviewer"
    app.run()
    app.sidebar.radio[0].set_value("Reference library").run()
    assert app.header[0].value == "Reference library"
    assert app.metric[0].value == "490"
    assert not app.exception
