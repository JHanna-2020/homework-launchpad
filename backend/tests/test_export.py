def test_export_contains_my_data_and_no_secrets(client, headers):
    aid = client.post("/assignments", json={"title": "Verilog lab 3", "course": "ECEN 3300"}, headers=headers).json()["id"]
    client.post(f"/assignments/{aid}/breakdown", headers=headers)
    client.post("/focus-sessions", json={"minutes": 25}, headers=headers)
    code = client.get("/invite", headers=headers).json()["code"]
    r = client.get("/export", headers=headers)
    assert r.status_code == 200
    data = r.json()
    assert data["assignments"][0]["title"] == "Verilog lab 3" and len(data["assignments"][0]["steps"]) > 3
    assert data["focus_sessions"][0]["minutes"] == 25
    assert set(data) == {"exported_at", "account", "assignments", "focus_sessions", "daily_promises"}
    assert set(data["account"]) == {"email", "display_name", "daily_minutes"}
    assert code not in r.text and "$2b$" not in r.text  # no invite code, no bcrypt hash


def test_export_is_private_per_user_and_needs_login(client, headers):
    client.post("/assignments", json={"title": "Mine"}, headers=headers)
    other = client.post("/auth/register", json={"email": "b@example.com", "password": "password123"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get("/export", headers=h2).json()["assignments"] == []
    assert client.get("/export").status_code == 401
