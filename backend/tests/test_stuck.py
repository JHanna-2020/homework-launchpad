import pytest

from app.stuck import REASONS, rescue, summarize
from tests.test_steps import make


def test_every_reason_has_a_rescue():
    for r in REASONS:
        fix = rescue(r, "Write the introduction", 25)
        assert fix.new_steps and fix.message
        assert all(1 <= m <= 600 and len(t) <= 300 for t, m in fix.new_steps)


def test_too_big_splits_and_replaces():
    fix = rescue("too_big", "Draft the body", 45)
    assert fix.replace_original and len(fix.new_steps) == 3
    assert fix.new_steps[0][1] == 5
    assert sum(m for _, m in fix.new_steps) >= 45 - 5


@pytest.mark.parametrize("est", [1, 5, 10, 19, 20, 45, 120])
def test_too_big_never_adds_time(est):
    fix = rescue("too_big", "Draft the body", est)
    assert sum(m for _, m in fix.new_steps) <= max(est, 1) and all(m >= 1 for _, m in fix.new_steps)


def test_repeated_split_does_not_nest():
    once = rescue("too_big", "Draft the body", 45).new_steps[1][0]
    again = rescue("too_big", once, 20).new_steps
    assert all(t.count("First half of") == 0 or t.startswith("First half of: Draft") for t, _ in again)
    assert "First half of: First half of" not in " ".join(t for t, _ in again)


def test_deleting_assignment_with_stuck_events(client, headers):
    aid = make(client, headers)
    sid = client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"][0]["id"]
    client.post(f"/steps/{sid}/stuck", json={"reason": "tired"}, headers=headers)
    assert client.delete(f"/assignments/{aid}", headers=headers).status_code == 204
    assert client.get("/stuck/insights", headers=headers).json()["total"] == 1


def test_long_step_text_is_shortened():
    fix = rescue("dreading", "x" * 290, 25)
    assert len(fix.new_steps[0][0]) <= 300


def test_unknown_reason_rejected():
    with pytest.raises(ValueError):
        rescue("bored", "x", 10)


def test_insights_need_three_events():
    assert summarize(["tired", "tired"]).top_reason is None
    s = summarize(["tired", "too_big", "tired", "bogus"])
    assert (s.total, s.top_reason, s.by_reason["tired"]) == (3, "tired", 2)


def _steps(client, headers, aid):
    return client.get("/assignments", headers=headers).json()[0]["steps"]


def test_stuck_too_big_replaces_the_step(client, headers):
    aid = make(client, headers, "Read chapter 9")
    steps = client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"]
    target = steps[2]
    r = client.post(f"/steps/{target['id']}/stuck", json={"reason": "too_big"}, headers=headers)
    assert r.status_code == 200
    out = r.json()["assignment"]["steps"]
    assert len(out) == len(steps) + 2
    assert target["text"] not in [s["text"] for s in out]
    assert [s["position"] for s in out] == list(range(len(out)))
    assert [s["planned_for"] for s in out] == sorted(s["planned_for"] for s in out)


def test_stuck_dreading_inserts_before_and_keeps_original(client, headers):
    aid = make(client, headers, "Read chapter 9")
    steps = client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"]
    target = steps[1]
    out = client.post(f"/steps/{target['id']}/stuck", json={"reason": "dreading"}, headers=headers).json()["assignment"]["steps"]
    texts = [s["text"] for s in out]
    assert len(out) == len(steps) + 1
    assert texts.index(target["text"]) == 2 and "worst possible version" in texts[1]


def test_stuck_rejects_done_step_bad_reason_and_strangers(client, headers):
    aid = make(client, headers)
    sid = client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"][0]["id"]
    assert client.post(f"/steps/{sid}/stuck", json={"reason": "bored"}, headers=headers).status_code == 422
    other = client.post("/auth/register", json={"email": "b@example.com", "password": "password123"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.post(f"/steps/{sid}/stuck", json={"reason": "tired"}, headers=h2).status_code == 404
    client.patch(f"/steps/{sid}", json={"done": True}, headers=headers)
    assert client.post(f"/steps/{sid}/stuck", json={"reason": "tired"}, headers=headers).status_code == 409


def test_insights_endpoint_counts_per_user(client, headers):
    aid = make(client, headers)
    ids = [s["id"] for s in client.post(f"/assignments/{aid}/breakdown", headers=headers).json()["steps"]]
    for reason in ("tired", "tired", "unclear"):
        client.post(f"/steps/{ids[-1]}/stuck", json={"reason": reason}, headers=headers)
    ins = client.get("/stuck/insights", headers=headers).json()
    assert (ins["total"], ins["top_reason"], ins["by_reason"]["tired"]) == (3, "tired", 2)
    other = client.post("/auth/register", json={"email": "b@example.com", "password": "password123"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get("/stuck/insights", headers=h2).json()["total"] == 0


def test_rescuing_a_rescue_opener_does_not_nest():
    opener = rescue("too_big", "Draft the body", 45).new_steps[0][0]
    again = rescue("too_big", opener, 45).new_steps[0][0]
    assert again.count("Just 5 minutes") == 1
