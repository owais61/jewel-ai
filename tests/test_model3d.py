import sys

import pytest

from app.services import model3d

FAKE_RUN = """import sys, pathlib
out = pathlib.Path(sys.argv[sys.argv.index("--output-dir") + 1]) / "0"
out.mkdir(parents=True)
(out / "mesh.glb").write_bytes(b"glTF-fake")
"""


@pytest.fixture()
def tool(tmp_path, monkeypatch):
    folder = tmp_path / "tool"
    folder.mkdir()
    (folder / "run.py").write_text(FAKE_RUN)
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("JEWELAI_3D_DIR", str(folder))
    monkeypatch.setenv("JEWELAI_3D_PYTHON", sys.executable)
    return folder


def test_makes_the_model_once(tool):
    path = model3d.make_model("design.png", "DR-A-2026-0001")
    assert path.read_bytes() == b"glTF-fake"
    (tool / "run.py").unlink()  # a second call must reuse the saved file
    assert model3d.make_model("design.png", "DR-A-2026-0001") == path


def test_not_configured(tool, monkeypatch):
    monkeypatch.delenv("JEWELAI_3D_DIR")
    with pytest.raises(model3d.NotConfigured):
        model3d.make_model("design.png", "DR-A-2026-0001")


def test_failure_leaves_no_file(tool):
    (tool / "run.py").write_text("raise SystemExit(1)")
    with pytest.raises(model3d.ModelError):
        model3d.make_model("design.png", "DR-A-2026-0001")
    assert not model3d.model_path("DR-A-2026-0001").exists()
