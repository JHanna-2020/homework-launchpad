from datetime import datetime, timedelta, timezone


def make(client, headers, title="Essay draft", due_in_days=6):
    due = (datetime.now(timezone.utc) + timedelta(days=due_in_days)).isoformat()
    return client.post("/assignments", json={"title": title, "due_at": due}, headers=headers).json()["id"]


def test_breakdown_creates_planned_steps(client, headers):
    aid = make(client, headers)
    r = client.post(f"/assignments/{aid}/breakdown", headers=headers)
    assert r.status_code == 200
    steps = r.json()["steps"]
    assert len(steps) >= 4
    assert all(s["planned_for"] for s in steps)
    assert [s["planned_for"] for s in steps] == sorted(s["planned_for"] for s in steps)


def test_breakdown_twice_needs_replace(client, headers):
    aid = make(client, headers)
    client.post(f"/assignments/{aid}/breakdown", headers=headers)
    assert client.post(f"/assignments/{aid}/breakdown", headers=headers).status_code == 409
    assert client.post(f"/assignments/{aid}/breakdown?replace=true", headers=headers).status_code == 200


def test_finishing_all_steps_completes_the_assignment(client, headers):
    aid = make(client, headers, "Read chapter 9")
    steps = client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"]
    for s in steps:
        out = client.patch(f"/steps/{s['id']}", json={"done": True}, headers=headers).json()
    assert out["done"] is True
    out = client.patch(f"/steps/{steps[0]['id']}", json={"done": False}, headers=headers).json()
    assert out["done"] is False


def test_add_and_delete_step(client, headers):
    aid = make(client, headers)
    out = client.post(f"/assignments/{aid}/steps", json={"text": "Email TA"}, headers=headers).json()
    sid = out["steps"][0]["id"]
    out = client.delete(f"/steps/{sid}", headers=headers).json()
    assert out["steps"] == []


def test_steps_are_private_to_their_owner(client, headers):
    aid = make(client, headers)
    sid = client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"][0]["id"]
    other = client.post("/auth/register", json={"email": "b@example.com", "password": "password123"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.patch(f"/steps/{sid}", json={"done": True}, headers=h2).status_code == 404
    assert client.post(f"/assignments/{aid}/breakdown?replace=true", headers=h2).status_code == 404
    assert client.post("/focus-sessions", json={"assignment_id": aid, "minutes": 10}, headers=h2).status_code == 404


def test_focus_sessions_and_stats(client, headers):
    empty = client.get("/stats", headers=headers).json()
    assert (empty["streak"], empty["today_minutes"], empty["total_minutes"], empty["steps_done"]) == (0, 0, 0, 0)
    assert client.post("/focus-sessions", json={"minutes": 10}, headers=headers).status_code == 201
    assert client.post("/focus-sessions", json={"minutes": 25}, headers=headers).status_code == 201
    stats = client.get("/stats", headers=headers).json()
    assert stats["streak"] == 1
    assert stats["today_minutes"] == 35
    assert client.post("/focus-sessions", json={"minutes": 0}, headers=headers).status_code == 422


def test_completing_a_step_counts_toward_streak(client, headers):
    aid = make(client, headers)
    sid = client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"][0]["id"]
    client.patch(f"/steps/{sid}", json={"done": True}, headers=headers)
    stats = client.get("/stats", headers=headers).json()
    assert stats["streak"] == 1 and stats["steps_done"] == 1


def test_deleting_an_assignment_keeps_focus_history(client, headers):
    aid = make(client, headers)
    client.post("/focus-sessions", json={"assignment_id": aid, "minutes": 10}, headers=headers)
    assert client.delete(f"/assignments/{aid}", headers=headers).status_code == 204
    assert client.get("/stats", headers=headers).json()["total_minutes"] == 10


def test_breakdown_kind_param(client, headers):
    aid = make(client, headers, "Verilog lab 3")
    steps = client.post(f"/assignments/{aid}/breakdown?kind=problem_set", headers=headers).json()["steps"]
    assert "problem" in steps[0]["text"].lower()
    assert client.post(f"/assignments/{aid}/breakdown?kind=bogus&replace=true", headers=headers).status_code == 422
    assert "hardware" in client.get("/breakdown-kinds").json()


def test_deleting_last_open_step_completes_assignment(client, headers):
    aid = make(client, headers)
    steps = client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"]
    for s in steps[:-1]:
        client.patch(f"/steps/{s['id']}", json={"done": True}, headers=headers)
    out = client.delete(f"/steps/{steps[-1]['id']}", headers=headers).json()
    assert out["done"] is True
    out = client.post(f"/assignments/{aid}/steps", json={"text": "Forgot this"}, headers=headers).json()
    assert out["done"] is False


def test_regenerating_keeps_finished_steps(client, headers):
    aid = make(client, headers)
    first = client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"][0]
    client.patch(f"/steps/{first['id']}", json={"done": True, "actual_minutes": 7}, headers=headers)
    out = client.post(f"/assignments/{aid}/breakdown?replace=true", headers=headers).json()
    assert out["steps"][0]["id"] == first["id"] and out["steps"][0]["actual_minutes"] == 7
    assert [s["position"] for s in out["steps"]] == list(range(len(out["steps"])))


def test_focus_step_must_belong_to_assignment(client, headers):
    a1, a2 = make(client, headers, "Read chapter 1"), make(client, headers, "Read chapter 2")
    sid = client.post(f"/assignments/{a2}/breakdown", headers=headers).json()["steps"][0]["id"]
    r = client.post("/focus-sessions", json={"assignment_id": a1, "step_id": sid, "minutes": 10}, headers=headers)
    assert r.status_code == 400
