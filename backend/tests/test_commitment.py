from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from app.commitments import is_kept, tally


def setup(client, headers, title="Verilog lab 3"):
    due = (datetime.now(timezone.utc) + timedelta(days=4)).isoformat()
    aid = client.post("/assignments", json={"title": title, "due_at": due}, headers=headers).json()["id"]
    return aid, client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"]


def test_no_commitment_by_default(client, headers):
    assert client.get("/commitment", headers=headers).json() is None


def test_commit_replace_and_complete(client, headers):
    aid, steps = setup(client, headers)
    out = client.put("/commitment", json={"step_id": steps[0]["id"]}, headers=headers).json()
    assert out["step_id"] == steps[0]["id"] and out["assignment_title"] == "Verilog lab 3" and out["done"] is False
    out = client.put("/commitment", json={"step_id": steps[1]["id"]}, headers=headers).json()
    assert out["step_id"] == steps[1]["id"]
    assert client.get("/commitment", headers=headers).json()["step_id"] == steps[1]["id"]
    client.patch(f"/steps/{steps[1]['id']}", json={"done": True}, headers=headers)
    assert client.get("/commitment", headers=headers).json()["done"] is True
    stats = client.get("/stats", headers=headers).json()
    assert (stats["commitments_made"], stats["commitments_kept"]) == (1, 1)


def test_cannot_commit_to_finished_or_foreign_steps(client, headers):
    aid, steps = setup(client, headers)
    client.patch(f"/steps/{steps[0]['id']}", json={"done": True}, headers=headers)
    assert client.put("/commitment", json={"step_id": steps[0]["id"]}, headers=headers).status_code == 409
    other = client.post("/auth/register", json={"email": "b@example.com", "password": "password123"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.put("/commitment", json={"step_id": steps[1]["id"]}, headers=h2).status_code == 404
    assert client.get("/commitment", headers=h2).json() is None


def test_deleting_a_committed_step_or_assignment_works(client, headers):
    aid, steps = setup(client, headers)
    client.put("/commitment", json={"step_id": steps[0]["id"]}, headers=headers)
    assert client.delete(f"/steps/{steps[0]['id']}", headers=headers).status_code == 200
    assert client.get("/commitment", headers=headers).json() is None
    client.put("/commitment", json={"step_id": steps[1]["id"]}, headers=headers)
    assert client.delete(f"/assignments/{aid}", headers=headers).status_code == 204
    assert client.get("/commitment", headers=headers).json() is None


D = date(2026, 12, 10)
TODAY = date(2026, 12, 14)


def promise(day, done, completed_on=None, has_step=True):
    step = SimpleNamespace(done=done, completed_on=completed_on) if has_step else None
    return SimpleNamespace(day=day, step=step)


def test_kept_means_finished_on_the_promised_day():
    assert is_kept(promise(D, True, D))
    assert not is_kept(promise(D, True, date(2026, 12, 12)))  # finished days later
    assert not is_kept(promise(D, False))
    assert not is_kept(promise(D, False, has_step=False))  # step deleted
    assert not is_kept(promise(D, True, None))  # done but no completion date: never counts


def test_tally_ignores_todays_open_promise_but_counts_past_misses_and_deleted_steps():
    promises = [
        promise(D, True, D),  # kept
        promise(date(2026, 12, 11), False),  # missed
        promise(date(2026, 12, 12), True, TODAY),  # finished late: made, not kept
        promise(TODAY, False),  # still open today: not counted
        promise(date(2026, 12, 13), False, has_step=False),  # step deleted after the day passed: made, not kept
        promise(TODAY, False, has_step=False),  # deleted today: still not counted
    ]
    assert tally(promises, TODAY) == (4, 1)
    assert tally([promise(TODAY, True, TODAY)], TODAY) == (1, 1)  # today's kept one counts


def test_cannot_swap_after_keeping_todays_promise(client, headers):
    aid, steps = setup(client, headers)
    client.put("/commitment", json={"step_id": steps[0]["id"]}, headers=headers)
    client.patch(f"/steps/{steps[0]['id']}", json={"done": True}, headers=headers)
    r = client.put("/commitment", json={"step_id": steps[1]["id"]}, headers=headers)
    assert r.status_code == 409
    assert client.get("/commitment", headers=headers).json()["done"] is True


def test_todays_open_promise_is_not_counted_as_failed(client, headers):
    _, steps = setup(client, headers)
    client.put("/commitment", json={"step_id": steps[0]["id"]}, headers=headers)
    stats = client.get("/stats", headers=headers).json()
    assert (stats["commitments_made"], stats["commitments_kept"]) == (0, 0)


def test_deleting_a_step_keeps_the_promise_row_and_allows_repicking(client, headers):
    _, steps = setup(client, headers)
    client.put("/commitment", json={"step_id": steps[0]["id"]}, headers=headers)
    client.delete(f"/steps/{steps[0]['id']}", headers=headers)
    assert client.get("/commitment", headers=headers).json() is None
    out = client.put("/commitment", json={"step_id": steps[1]["id"]}, headers=headers)
    assert out.status_code == 200 and out.json()["step_id"] == steps[1]["id"]


def test_stats_loads_commitment_steps_in_bulk(client, headers):
    """/stats must not issue one query per commitment (selectinload)."""
    from sqlalchemy import event

    from app.db import engine

    aid, steps = setup(client, headers)
    client.put("/commitment", json={"step_id": steps[0]["id"]}, headers=headers)
    counts = []
    def count(*_):
        counts.append(1)
    event.listen(engine, "before_cursor_execute", count)
    try:
        client.get("/stats", headers=headers)
    finally:
        event.remove(engine, "before_cursor_execute", count)
    assert len(counts) < 12
