from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.frontend import mount_frontend


def test_no_build_means_nothing_is_mounted(tmp_path):
    app = FastAPI()
    assert mount_frontend(app, tmp_path) is False


def test_build_is_served_and_api_routes_still_win(tmp_path):
    (tmp_path / "index.html").write_text("<h1>Launchpad</h1>")
    (tmp_path / "app.js").write_text("console.log(1)")
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    assert mount_frontend(app, tmp_path) is True
    c = TestClient(app)
    assert "Launchpad" in c.get("/").text
    assert c.get("/app.js").status_code == 200
    assert c.get("/health").json() == {"status": "ok"}
    assert c.get("/nope.js").status_code == 404
