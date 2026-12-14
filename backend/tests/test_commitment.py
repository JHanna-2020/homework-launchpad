from datetime import datetime, timedelta, timezone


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


def test_unkept_commitment_counts_as_made_only(client, headers):
    _, steps = setup(client, headers)
    client.put("/commitment", json={"step_id": steps[0]["id"]}, headers=headers)
    stats = client.get("/stats", headers=headers).json()
    assert (stats["commitments_made"], stats["commitments_kept"]) == (1, 0)


def test_deleting_a_committed_step_or_assignment_works(client, headers):
    aid, steps = setup(client, headers)
    client.put("/commitment", json={"step_id": steps[0]["id"]}, headers=headers)
    assert client.delete(f"/steps/{steps[0]['id']}", headers=headers).status_code == 200
    assert client.get("/commitment", headers=headers).json() is None
    client.put("/commitment", json={"step_id": steps[1]["id"]}, headers=headers)
    assert client.delete(f"/assignments/{aid}", headers=headers).status_code == 204
    assert client.get("/commitment", headers=headers).json() is None
