import base64
import io

import pytest
import requests
from PIL import Image

from app.services import generator


class FakeResponse:
    def __init__(self, status=200, payload=None):
        self.status_code = status
        self.ok = status < 400
        self._payload = payload

    def json(self):
        return self._payload


def fake_image_response():
    buf = io.BytesIO()
    Image.new("RGB", (300, 300), (120, 40, 40)).save(buf, format="JPEG")
    return FakeResponse(200, {"result": {"image": base64.b64encode(buf.getvalue()).decode()}})


@pytest.fixture()
def cloudflare_env(tmp_path, monkeypatch):
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path))
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "tok")


def test_falls_back_to_mock_without_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path))
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN", raising=False)
    assert generator.provider() == "mock"
    assert len(generator.generate_images("ring", 2)) == 2


def test_cloudflare_images_are_saved_as_png(cloudflare_env, monkeypatch):
    calls = []

    def fake_post(url, headers, json, timeout):
        calls.append((url, headers, json))
        return fake_image_response()

    monkeypatch.setattr(requests, "post", fake_post)
    paths = generator.generate_images("gold ring", 3)
    assert len(paths) == 3 and all(p.suffix == ".png" and p.exists() for p in paths)
    url, headers, body = calls[0]
    assert "flux-1-schnell" in url and headers["Authorization"] == "Bearer tok"
    assert "gold ring" in body["prompt"]


@pytest.mark.parametrize("status,text", [(401, "credentials"), (429, "limit"), (500, "failed")])
def test_cloudflare_errors_become_clear_messages(cloudflare_env, monkeypatch, status, text):
    monkeypatch.setattr(requests, "post", lambda *a, **k: FakeResponse(status))
    with pytest.raises(generator.GenerationError, match=text):
        generator.generate_images("ring", 1)


def test_unreachable_service(cloudflare_env, monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError()

    monkeypatch.setattr(requests, "post", boom)
    with pytest.raises(generator.GenerationError, match="reach"):
        generator.generate_images("ring", 1)
