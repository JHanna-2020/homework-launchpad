def signup(client, email="a@example.com"):
    r = client.post("/auth/register", json={"email": email, "password": "password123"})
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_register_login_and_duplicate(client):
    signup(client)
    assert client.post("/auth/register", json={"email": "A@example.com", "password": "password123"}).status_code == 409
    assert client.post("/auth/login", json={"email": "a@example.com", "password": "password123"}).status_code == 200
    assert client.post("/auth/login", json={"email": "a@example.com", "password": "wrongpass1"}).status_code == 401


def test_assignments_require_auth(client):
    assert client.get("/assignments").status_code == 401


def test_assignment_crud(client):
    h = signup(client)
    r = client.post("/assignments", json={"title": "Essay", "course": "ENGL 1301"}, headers=h)
    assert r.status_code == 201
    aid = r.json()["id"]
    assert client.patch(f"/assignments/{aid}", json={"done": True}, headers=h).json()["done"] is True
    assert len(client.get("/assignments", headers=h).json()) == 1
    assert client.delete(f"/assignments/{aid}", headers=h).status_code == 204
    assert client.get("/assignments", headers=h).json() == []


def test_users_cannot_touch_each_others_assignments(client):
    a = signup(client, "a@example.com")
    b = signup(client, "b@example.com")
    aid = client.post("/assignments", json={"title": "Mine"}, headers=a).json()["id"]
    assert client.patch(f"/assignments/{aid}", json={"done": True}, headers=b).status_code == 404
    assert client.delete(f"/assignments/{aid}", headers=b).status_code == 404
    assert client.get("/assignments", headers=b).json() == []


def test_patch_with_null_is_rejected_not_500(client, headers):
    aid = client.post("/assignments", json={"title": "x"}, headers=headers).json()["id"]
    for body in ({"title": None}, {"done": None}, {"notes": None}):
        assert client.patch(f"/assignments/{aid}", json=body, headers=headers).status_code == 422
    assert client.patch(f"/assignments/{aid}", json={"due_at": None}, headers=headers).status_code == 200


def test_blank_title_rejected_and_due_at_is_utc(client, headers):
    assert client.post("/assignments", json={"title": "   "}, headers=headers).status_code == 422
    out = client.post("/assignments", json={"title": "x", "due_at": "2030-01-01T23:00:00Z"}, headers=headers).json()
    assert out["due_at"].endswith("Z") or out["due_at"].endswith("+00:00")
