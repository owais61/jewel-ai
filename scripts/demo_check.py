"""Run the demo flow against a running API: two jewellers, approve, download, protection.

Usage: python scripts/demo_check.py [api_url]
Approves a design, so use it on a fresh or throwaway data folder.
"""
import sys

import requests

API = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
PROMPT = "gold ring with a ruby"


def call(method, path, token="", expect=200, **kw):
    r = requests.request(method, API + path, headers={"Authorization": f"Bearer {token}"},
                         timeout=900, **kw)
    assert r.status_code == expect, f"{method} {path}: {r.status_code} {r.text[:300]}"
    return r


def login(who):
    body = {"email": f"{who}@demo.test", "password": "jewelai123"}
    return call("POST", "/auth/login", json=body).json()["token"]


def generate(token, who):
    designs = call("POST", "/designs/generate", token, json={"prompt": PROMPT, "count": 4}).json()
    for d in designs:
        print(f"  {who}: score {d['similarity']} {d['similarity_level']} "
              f"({d['match_source']}), quality {d['quality']}, attempts {d['attempts']}")
    return designs


def main():
    a, b = login("a"), login("b")
    mine = generate(a, "A")
    design = next(d for d in mine if d["can_approve"])
    record = call("POST", f"/designs/{design['id']}/approve", a).json()
    image = call("POST", f"/designs/{design['id']}/download", a).content
    assert image.startswith(b"\x89PNG")
    assert call("GET", "/records", a).json()[0]["downloads"] == 1
    print(f"A approved and downloaded {record['record_id']}")
    call("GET", f"/designs/{design['id']}/image", b, expect=404)
    assert call("GET", "/records", b).json() == []
    theirs = generate(b, "B")
    assert all(d["match_source"] == "protected" and d["similarity"] > 0 for d in theirs), \
        "B's designs were not compared with A's protected design"
    warned = sum(d["similarity_level"] == "High" for d in theirs)
    print(f"Protected warning on {warned} of {len(theirs)} designs for B")
    print("Demo flow OK")


if __name__ == "__main__":
    main()
