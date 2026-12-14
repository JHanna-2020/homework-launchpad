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


def test_regenerating_a_code_invalidates_the_old_one(client, headers):
    h2 = second_user(client)
    old = client.get("/invite", headers=h2).json()["code"]
    new = client.post("/invite/regenerate", headers=h2).json()["code"]
    assert new != old and client.get("/invite", headers=h2).json()["code"] == new
    assert client.post("/partners", json={"code": old}, headers=headers).status_code == 404
    assert client.post("/partners", json={"code": new}, headers=headers).status_code == 201


def test_regenerating_keeps_existing_partners(client, headers):
    h2, _ = link(client, headers)
    client.post("/invite/regenerate", headers=h2)
    assert len(client.get("/partners", headers=headers).json()) == 1


def test_too_many_wrong_codes_are_rate_limited(client, headers):
    for i in range(10):
        assert client.post("/partners", json={"code": f"WRONG{i:03d}"}, headers=headers).status_code == 404
    assert client.post("/partners", json={"code": "WRONG999"}, headers=headers).status_code == 429
    good = client.get("/invite", headers=second_user(client)).json()["code"]
    assert client.post("/partners", json={"code": good}, headers=headers).status_code == 429  # even a right code waits


def test_rate_limit_is_per_user(client, headers):
    for i in range(10):
        client.post("/partners", json={"code": f"WRONG{i:03d}"}, headers=headers)
    h2 = second_user(client)
    assert client.post("/partners", json={"code": "WRONGXYZ"}, headers=h2).status_code == 404


def test_limiter_window_expires():
    from app.social import AttemptLimiter

    lim = AttemptLimiter(max_failures=2, window_seconds=0)
    lim.record_failure(1)
    lim.record_failure(1)
    assert lim.blocked(1) is False  # zero-second window: everything has already expired


def test_partner_day_uses_the_partners_own_timezone(client, headers):
    h2, _ = link(client, headers)
    client.get("/stats?tz_offset=840", headers=h2)  # sam is in UTC+14
    client.post("/focus-sessions?tz_offset=840", json={"minutes": 25}, headers=h2)
    seen = client.get("/partners?tz_offset=-720", headers=headers).json()[0]  # alex in UTC-12
    assert seen["today_minutes"] == 25 and seen["streak"] == 1


def test_cheers_land_on_the_recipients_day(client, headers):
    h2, partner = link(client, headers)
    client.get("/cheers?tz_offset=840", headers=h2)  # sam is far ahead of alex
    client.post(f"/partners/{partner['user_id']}/cheer?tz_offset=-720", headers=headers)
    assert client.get("/cheers?tz_offset=840", headers=h2).json()["count_today"] == 1
    assert client.get("/partners?tz_offset=-720", headers=headers).json()[0]["cheered_today"] is True


def test_removing_a_partner_clears_their_cheers(client, headers):
    h2, partner = link(client, headers)
    assert client.post(f"/partners/{partner['user_id']}/cheer", headers=headers).status_code == 201
    assert client.get("/cheers", headers=h2).json()["count_today"] == 1
    assert client.delete(f"/partners/{partner['user_id']}", headers=headers).status_code == 204
    assert client.get("/cheers", headers=h2).json()["count_today"] == 0


def test_invite_code_is_not_replaced_once_created(client, headers):
    first = client.get("/invite", headers=headers).json()["code"]
    assert all(client.get("/invite", headers=headers).json()["code"] == first for _ in range(3))


def test_partner_timezone_is_saved_from_commitment_and_reality_calls(client, headers):
    h2, partner = link(client, headers)
    client.get("/reality?tz_offset=-360", headers=h2)
    # Sam's "today" now follows his clock: a cheer lands on that day without error.
    assert client.post(f"/partners/{partner['user_id']}/cheer", headers=headers).status_code == 201


def test_partner_list_survives_a_deleted_promised_step(client, headers):
    h2, partner = link(client, headers)
    aid = client.post("/assignments", json={"title": "Lab"}, headers=h2).json()["id"]
    steps = client.post(f"/assignments/{aid}/breakdown", headers=h2).json()["steps"]
    client.put("/commitment", json={"step_id": steps[0]["id"]}, headers=h2)
    client.delete(f"/steps/{steps[0]['id']}", headers=h2)
    r = client.get("/partners", headers=headers)
    assert r.status_code == 200 and r.json()[0]["one_thing"] == "none"


def test_removing_a_partner_rotates_my_invite_code(client, headers):
    h2, partner = link(client, headers)
    old = client.get("/invite", headers=headers).json()["code"]
    assert client.delete(f"/partners/{partner['user_id']}", headers=headers).status_code == 204
    assert client.get("/invite", headers=headers).json()["code"] != old
    assert client.post("/partners", json={"code": old}, headers=h2).status_code == 404


def test_omitting_tz_offset_does_not_reset_the_saved_one(client, headers):
    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models import User

    def saved():
        with SessionLocal() as db:
            return db.scalar(select(User.tz_offset).where(User.email == "a@example.com"))

    client.get("/stats?tz_offset=-360", headers=headers)
    assert saved() == -360
    client.get("/stats", headers=headers)  # no tz_offset: must not overwrite
    assert saved() == -360


def test_invite_code_is_single_use(client, headers):
    h2 = second_user(client)
    code = client.get("/invite", headers=h2).json()["code"]
    assert client.post("/partners", json={"code": code}, headers=headers).status_code == 201
    third = second_user(client, "third@example.com")
    assert client.post("/partners", json={"code": code}, headers=third).status_code == 404  # used up
    assert client.get("/invite", headers=h2).json()["code"] != code
