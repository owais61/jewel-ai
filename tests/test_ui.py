from pathlib import Path

import requests
from streamlit.testing.v1 import AppTest

UI = str(Path(__file__).resolve().parents[1] / "ui" / "streamlit_app.py")


class Reply:
    ok = True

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
