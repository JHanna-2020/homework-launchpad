from datetime import date, datetime, timedelta, timezone

from app.reality import assess, calibration_factor, estimate_for, remaining_minutes

TODAY = date(2026, 12, 14)


def test_estimate_defaults():
    assert estimate_for("Submit") == 5
    assert estimate_for("Write the ugliest possible first draft of the body") == 45
    assert estimate_for("Gather the syllabus, notes and slides in one place") == 25


def test_calibration_needs_enough_samples():
    assert calibration_factor([(25, 50), (25, 50)]) == (1.0, 2)
    assert calibration_factor([(20, 40), (30, 60), (10, 20)]) == (2.0, 3)


def test_calibration_is_clamped_and_ignores_empty_actuals():
    assert calibration_factor([(10, 100)] * 3)[0] == 4.0
    assert calibration_factor([(100, 10)] * 3)[0] == 0.5
    assert calibration_factor([(10, 0), (10, 0), (10, 0)]) == (1.0, 0)


def test_assess_verdicts():
    due = date(2026, 12, 20)  # work days: Dec 14-19 = 6 days -> 540 min at 90/day
    assert assess(0, 1.0, TODAY, due, 90).verdict == "done"
    assert assess(120, 1.0, TODAY, due, 90).verdict == "ok"
    assert assess(400, 1.0, TODAY, due, 90).verdict == "tight"
    assert assess(400, 2.0, TODAY, due, 90).verdict == "unrealistic"
    assert assess(60, 1.0, TODAY, date(2026, 12, 1), 90).verdict == "overdue"
    assert assess(60, 1.0, TODAY, None, 90).verdict == "no_due_date"


def test_start_by_date_uses_personal_factor():
    r = assess(180, 2.0, TODAY, date(2026, 12, 20), 90)  # 360 adjusted -> 4 days, last work day Dec 19
    assert r.adjusted_minutes == 360 and r.start_by == date(2026, 12, 16)


def make(client, headers, title="Essay draft", days=6):
    due = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
    aid = client.post("/assignments", json={"title": title, "due_at": due}, headers=headers).json()["id"]
    return aid, client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"]


def test_steps_get_default_estimates(client, headers):
    _, steps = make(client, headers)
    assert all(s["estimate_minutes"] > 0 for s in steps)
    assert all(s["actual_minutes"] is None for s in steps)


def test_reality_report_for_open_assignments(client, headers):
    aid, _ = make(client, headers)
    rep = client.get("/reality", headers=headers).json()
    assert rep["estimate_factor"] == 1.0 and rep["calibration_samples"] == 0
    assert rep["assignments"][str(aid)]["verdict"] in {"ok", "tight", "unrealistic"}


def test_reality_gets_stricter_when_you_run_slow(client, headers):
    aid, steps = make(client, headers, days=4)
    before = client.get("/reality", headers=headers).json()["assignments"][str(aid)]["adjusted_minutes"]
    for s in steps[:3]:  # finish three steps taking 3x the estimate
        client.patch(f"/steps/{s['id']}", json={"done": True, "actual_minutes": s["estimate_minutes"] * 3}, headers=headers)
    rep = client.get("/reality", headers=headers).json()
    assert rep["estimate_factor"] == 3.0 and rep["calibration_samples"] == 3
    remaining = sum(s["estimate_minutes"] for s in steps[3:])
    assert rep["assignments"][str(aid)]["adjusted_minutes"] == remaining * 3
    assert rep["assignments"][str(aid)]["adjusted_minutes"] != before
    assert client.get("/stats", headers=headers).json()["estimate_factor"] == 3.0


def test_focus_time_counts_toward_step_actuals(client, headers):
    aid, steps = make(client, headers)
    sid = steps[0]["id"]
    client.post("/focus-sessions", json={"assignment_id": aid, "step_id": sid, "minutes": 10}, headers=headers)
    client.post("/focus-sessions", json={"assignment_id": aid, "step_id": sid, "minutes": 5}, headers=headers)
    step = client.get("/assignments", headers=headers).json()[0]["steps"][0]
    assert step["actual_minutes"] == 15


def test_edit_estimate_and_validation(client, headers):
    _, steps = make(client, headers)
    sid = steps[0]["id"]
    out = client.patch(f"/steps/{sid}", json={"estimate_minutes": 90}, headers=headers).json()
    assert out["steps"][0]["estimate_minutes"] == 90
    assert client.patch(f"/steps/{sid}", json={"estimate_minutes": 0}, headers=headers).status_code == 422


def test_reality_is_per_user(client, headers):
    make(client, headers)
    other = client.post("/auth/register", json={"email": "b@example.com", "password": "password123"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get("/reality", headers=h2).json()["assignments"] == {}


def test_logged_time_reduces_remaining_but_never_to_zero():
    assert remaining_minutes(45, None) == 45
    assert remaining_minutes(45, 30) == 15
    assert remaining_minutes(45, 60) == 5


def test_due_time_already_past_today_is_overdue():
    assert assess(30, 1.0, TODAY, TODAY, 90, due_passed=True).verdict == "overdue"
    assert assess(30, 1.0, TODAY, TODAY, 90, due_passed=False).verdict != "overdue"


def test_reality_api_marks_an_hour_ago_as_overdue(client, headers):
    due = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    aid = client.post("/assignments", json={"title": "Essay draft", "due_at": due}, headers=headers).json()["id"]
    client.post(f"/assignments/{aid}/breakdown", headers=headers)
    assert client.get("/reality", headers=headers).json()["assignments"][str(aid)]["verdict"] == "overdue"
