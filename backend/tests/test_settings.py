from datetime import datetime, timedelta, timezone


def test_default_and_update_settings(client, headers):
    assert client.get("/settings", headers=headers).json()["daily_minutes"] == 90
    assert client.put("/settings", json={"daily_minutes": 45}, headers=headers).json()["daily_minutes"] == 45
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


def test_display_name_defaults_to_email_prefix_and_can_be_set_and_cleared(client, headers):
    default = client.get("/settings", headers=headers).json()["display_name"]
    assert default and "@" not in default
    r = client.put("/settings", json={"display_name": "  Alex   R  "}, headers=headers).json()
    assert r["display_name"] == "Alex R" and r["daily_minutes"] == 90
    # Changing only the budget leaves the name alone.
    assert client.put("/settings", json={"daily_minutes": 60}, headers=headers).json()["display_name"] == "Alex R"
    # Blank goes back to the default.
    assert client.put("/settings", json={"display_name": "   "}, headers=headers).json()["display_name"] == default


def test_display_name_validation(client, headers):
    assert client.put("/settings", json={"display_name": "x" * 25}, headers=headers).status_code == 422


def test_partner_sees_chosen_display_name(client, headers):
    other = client.post("/auth/register", json={"email": "friend@example.com", "password": "password123"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    client.put("/settings", json={"display_name": "Sam"}, headers=h2)
    code = client.get("/invite", headers=h2).json()["code"]
    assert client.post("/partners", json={"code": code}, headers=headers).status_code in (200, 201)
    assert [p["name"] for p in client.get("/partners", headers=headers).json()] == ["Sam"]


def test_display_name_ignores_invisible_characters_and_measures_after_cleanup(client, headers):
    default = client.get("/settings", headers=headers).json()["display_name"]
    for blank in ("\u200b", "\u2800", "\u200b  \u2800"):
        assert client.put("/settings", json={"display_name": blank}, headers=headers).json()["display_name"] == default
    padded = "  " + "x" * 24 + "   "
    assert client.put("/settings", json={"display_name": padded}, headers=headers).json()["display_name"] == "x" * 24


def test_display_name_needs_a_letter_or_number(client, headers):
    assert client.put("/settings", json={"display_name": "!!!"}, headers=headers).status_code == 422
    assert client.put("/settings", json={"display_name": "\u3164"}, headers=headers).status_code == 200


def test_zero_width_joiners_are_kept_but_other_invisibles_are_not(client, headers):
    persian = "\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645"  # contains ZWNJ
    assert client.put("/settings", json={"display_name": persian}, headers=headers).json()["display_name"] == persian
    assert client.put("/settings", json={"display_name": "Al\u200bex"}, headers=headers).json()["display_name"] == "Alex"


def test_null_budget_is_rejected(client, headers):
    assert client.put("/settings", json={"daily_minutes": None}, headers=headers).status_code == 422


def test_tabs_and_newlines_become_spaces(client, headers):
    assert client.put("/settings", json={"display_name": "Alex\tR\nZ"}, headers=headers).json()["display_name"] == "Alex R Z"
