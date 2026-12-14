from datetime import datetime, timedelta, timezone


def test_default_and_update_settings(client, headers):
    assert client.get("/settings", headers=headers).json() == {"daily_minutes": 90}
    assert client.put("/settings", json={"daily_minutes": 45}, headers=headers).json() == {"daily_minutes": 45}
    assert client.get("/settings", headers=headers).json()["daily_minutes"] == 45


def test_settings_validation_and_auth(client, headers):
    assert client.put("/settings", json={"daily_minutes": 5}, headers=headers).status_code == 422
    assert client.put("/settings", json={"daily_minutes": 9999}, headers=headers).status_code == 422
    assert client.get("/settings").status_code == 401


def test_settings_are_per_user(client, headers):
    client.put("/settings", json={"daily_minutes": 30}, headers=headers)
    other = client.post("/auth/register", json={"email": "b@example.com", "password": "password123"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get("/settings", headers=h2).json()["daily_minutes"] == 90


def test_reality_uses_saved_budget_and_allows_override(client, headers):
    due = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    aid = client.post("/assignments", json={"title": "Verilog lab 3", "due_at": due}, headers=headers).json()["id"]
    client.post(f"/assignments/{aid}/breakdown", headers=headers)
    roomy = client.get("/reality", headers=headers).json()
    assert roomy["daily_minutes"] == 90
    client.put("/settings", json={"daily_minutes": 15}, headers=headers)
    tight = client.get("/reality", headers=headers).json()
    assert tight["daily_minutes"] == 15
    assert tight["assignments"][str(aid)]["verdict"] == "unrealistic"
    assert client.get("/reality?daily_minutes=600", headers=headers).json()["daily_minutes"] == 600
