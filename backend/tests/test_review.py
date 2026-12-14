from collections import Counter
from datetime import date, timedelta
from types import SimpleNamespace

from app.review import week_summary

TODAY = date(2026, 12, 14)


def test_week_summary_splits_this_week_from_last():
    focus = {TODAY: 25, TODAY - timedelta(days=6): 30, TODAY - timedelta(days=7): 60, TODAY - timedelta(days=20): 99}
    steps = Counter({TODAY: 2, TODAY - timedelta(days=8): 1})
    s = week_summary(TODAY, focus, steps, [])
    assert [d["day"] for d in s["days"]][0] == TODAY - timedelta(days=6) and s["days"][-1]["day"] == TODAY
    assert s["this_week"] == {"minutes": 55, "steps_done": 2, "active_days": 2, "promises_made": 0, "promises_kept": 0}
    assert s["last_week"]["minutes"] == 60 and s["last_week"]["steps_done"] == 1 and s["last_week"]["active_days"] == 2


def test_week_summary_counts_promises_by_window():
    done = SimpleNamespace(done=True, completed_on=TODAY - timedelta(days=2))
    kept = SimpleNamespace(day=TODAY - timedelta(days=2), step=done)
    missed = SimpleNamespace(day=TODAY - timedelta(days=3), step=SimpleNamespace(done=False, completed_on=None))
    old = SimpleNamespace(day=TODAY - timedelta(days=9), step=SimpleNamespace(done=False, completed_on=None))
    s = week_summary(TODAY, {}, Counter(), [kept, missed, old])
    assert (s["this_week"]["promises_made"], s["this_week"]["promises_kept"]) == (2, 1)
    assert (s["last_week"]["promises_made"], s["last_week"]["promises_kept"]) == (1, 0)


def test_review_endpoint(client, headers):
    client.post("/focus-sessions", json={"minutes": 25}, headers=headers)
    r = client.get("/review", headers=headers)
    assert r.status_code == 200
    body = r.json()
    assert len(body["days"]) == 7 and body["this_week"]["minutes"] == 25 and body["this_week"]["active_days"] == 1
    assert body["last_week"]["minutes"] == 0
    assert client.get("/review").status_code == 401
