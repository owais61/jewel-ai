from PIL import Image, ImageDraw

from app.services import similarity


def make_image(path, color, shape=False):
    img = Image.new("RGB", (300, 300), color)
    if shape:
        ImageDraw.Draw(img).ellipse((60, 60, 240, 240), fill=(250, 250, 250))
    img.save(path)
    return path


def test_empty_library_scores_zero(tmp_path, monkeypatch):
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path))
    probe = make_image(tmp_path / "probe.png", (200, 30, 30))
    assert similarity.check_similarity(probe, "A") == 0.0


def test_same_image_scores_high_and_different_scores_lower(tmp_path, monkeypatch):
    monkeypatch.setenv("JEWELAI_DATA", str(tmp_path))
    ref = make_image(tmp_path / "ref.png", (200, 30, 30), shape=True)
    similarity.add_reference(ref, "ref")
    same = similarity.check_similarity(ref, "A")
    other = make_image(tmp_path / "other.png", (10, 10, 200))
    different = similarity.check_similarity(other, "A")
    assert same >= 99
    assert different < same
    assert similarity.similarity_level(same) == "High"


def test_levels():
    assert similarity.similarity_level(10) == "Low"
    assert similarity.similarity_level(50) == "Medium"
    assert similarity.similarity_level(85) == "High"
