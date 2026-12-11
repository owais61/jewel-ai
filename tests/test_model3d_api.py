import sys

from tests.test_exclusivity import fixed_image_generator  # noqa: F401 (fixture)
from tests.test_model3d import tool  # noqa: F401 (fixture)
from tests.test_report_and_sessions import approve_one, client, login  # noqa: F401 (fixture)


def test_3d_only_for_the_owner_of_an_approved_design(tool, client, fixed_image_generator):
    a, b = login(client), login(client, "b")
    record_id, _ = approve_one(client, a)
    url = f"/records/{record_id}/model3d"
    assert client.get(url, headers=a).status_code == 404  # not made yet
    assert client.post(url, headers=b).status_code == 404
    assert client.post(url, headers=a).status_code == 200
    assert client.get(url, headers=a).content == b"glTF-fake"
    assert client.get(url, headers=b).status_code == 404
