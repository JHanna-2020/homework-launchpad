from datetime import datetime, timedelta, timezone


def second_user(client, email="sam@example.com"):
    r = client.post("/auth/register", json={"email": email, "password": "password123"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def link(client, headers):
    h2 = second_user(client)
    code = client.get("/invite", headers=h2).json()["code"]
    r = client.post("/partners", json={"code": code}, headers=headers)
    assert r.status_code == 201
    return h2, r.json()


def test_invite_code_is_stable_and_unique(client, headers):
    a = client.get("/invite", headers=headers).json()["code"]
    assert a == client.get("/invite", headers=headers).json()["code"]
    assert a != client.get("/invite", headers=second_user(client)).json()["code"]
    assert len(a) >= 4


def test_linking_works_both_ways(client, headers):
    h2, partner = link(client, headers)
    assert partner["name"] == "sam"
    assert [p["name"] for p in client.get("/partners", headers=headers).json()] == ["sam"]
    assert [p["name"] for p in client.get("/partners", headers=h2).json()] == ["a"]


def test_bad_own_and_duplicate_codes(client, headers):
    assert client.post("/partners", json={"code": "NOPE1234"}, headers=headers).status_code == 404
    own = client.get("/invite", headers=headers).json()["code"]
    assert client.post("/partners", json={"code": own}, headers=headers).status_code == 409
    h2, _ = link(client, headers)
    code2 = client.get("/invite", headers=h2).json()["code"]
    assert client.post("/partners", json={"code": code2}, headers=headers).status_code == 409
    assert client.post("/partners", json={"code": "ab"}, headers=headers).status_code == 422


def test_codes_are_case_insensitive(client, headers):
    h2 = second_user(client)
    code = client.get("/invite", headers=h2).json()["code"].lower()
    assert client.post("/partners", json={"code": f" {code} "}, headers=headers).status_code == 201


def test_partner_sees_effort_but_never_your_work(client, headers):
    h2, _ = link(client, headers)
    due = (datetime.now(timezone.utc) + timedelta(days=4)).isoformat()
    aid = client.post("/assignments", json={"title": "SECRET thesis", "course": "SECRET 101", "due_at": due}, headers=h2).json()["id"]
    steps = client.post(f"/assignments/{aid}/breakdown", headers=h2).json()["steps"]
    client.post("/focus-sessions", json={"minutes": 25}, headers=h2)
    client.put("/commitment", json={"step_id": steps[0]["id"]}, headers=h2)
    view = client.get("/partners", headers=headers)
    assert view.json()[0]["today_minutes"] == 25 and view.json()[0]["one_thing"] == "pending"
    client.patch(f"/steps/{steps[0]['id']}", json={"done": True}, headers=h2)
    seen = client.get("/partners", headers=headers).json()[0]
    assert seen["one_thing"] == "kept" and seen["steps_done"] == 1 and seen["streak"] == 1
    raw = view.text + client.get("/partners", headers=headers).text
    assert "SECRET" not in raw and "Verilog" not in raw


def test_remove_partner_unlinks_both_sides(client, headers):
    h2, partner = link(client, headers)
    assert client.delete(f"/partners/{partner['user_id']}", headers=headers).status_code == 204
    assert client.get("/partners", headers=headers).json() == []
    assert client.get("/partners", headers=h2).json() == []
    assert client.delete(f"/partners/{partner['user_id']}", headers=headers).status_code == 404


def test_cheers_once_per_day_and_only_for_partners(client, headers):
    h2, partner = link(client, headers)
    assert client.post(f"/partners/{partner['user_id']}/cheer", headers=headers).status_code == 201
    assert client.post(f"/partners/{partner['user_id']}/cheer", headers=headers).status_code == 409
    assert client.get("/partners", headers=headers).json()[0]["cheered_today"] is True
    assert client.get("/cheers", headers=h2).json() == {"count_today": 1, "from_names": ["a"]}
    assert client.get("/cheers", headers=headers).json()["count_today"] == 0
    stranger = second_user(client, "x@example.com")
    me_id = client.get("/partners", headers=h2).json()[0]["user_id"]
    assert client.post(f"/partners/{me_id}/cheer", headers=stranger).status_code == 404


def test_partners_endpoints_require_auth(client):
    assert client.get("/partners").status_code == 401
    assert client.get("/invite").status_code == 401
    assert client.get("/cheers").status_code == 401
