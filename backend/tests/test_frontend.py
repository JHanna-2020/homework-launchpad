from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.frontend import mount_frontend

HTML = {"accept": "text/html"}


def build_site(tmp_path):
    (tmp_path / "index.html").write_text("<h1>Launchpad</h1>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "robots.txt").write_text("User-agent: *")
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/things")
    def things():
        return {"ok": True}

    assert mount_frontend(app, tmp_path) is True
    return TestClient(app, follow_redirects=False)


def test_no_build_means_nothing_is_mounted(tmp_path):
    assert mount_frontend(FastAPI(), tmp_path) is False


def test_site_assets_and_api_coexist(tmp_path):
    c = build_site(tmp_path)
    assert "Launchpad" in c.get("/").text
    assert c.get("/assets/app.js").status_code == 200
    assert c.get("/health").json() == {"status": "ok"}


def test_browser_deep_links_fall_back_to_index(tmp_path):
    c = build_site(tmp_path)
    assert "Launchpad" in c.get("/some/deep/link", headers=HTML).text
    assert c.get("/robots.txt", headers=HTML).text == "User-agent: *"


def test_api_clients_still_get_json_errors(tmp_path):
    c = build_site(tmp_path)
    r = c.get("/nope", headers={"accept": "application/json"})
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}
    assert c.post("/missing").status_code == 404  # not 405 from a root mount
    assert c.get("/things").status_code == 405  # real route, wrong method


def test_trailing_slash_redirects_still_work(tmp_path):
    c = build_site(tmp_path)
    r = c.get("/health/")
    assert r.status_code == 307 and r.headers["location"].endswith("/health")


def test_missing_assets_are_real_404s(tmp_path):
    c = build_site(tmp_path)
    assert c.get("/assets/missing.js", headers=HTML).status_code == 404


def test_cannot_escape_the_site_directory(tmp_path):
    """Encoded dots reach the server as '..'; removing the guard in frontend.py makes this fail."""
    site = tmp_path / "site"
    site.mkdir()
    (tmp_path / "secret.txt").write_text("top secret")
    c = build_site(site)
    for raw in ("/..%2fsecret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt"):
        r = c.get(raw, headers=HTML)
        assert "top secret" not in r.text, raw


def test_root_files_like_the_manifest_are_served_without_an_html_accept_header(tmp_path):
    (tmp_path / "manifest.webmanifest").write_text('{"name": "x"}')
    c = build_site(tmp_path)
    r = c.get("/manifest.webmanifest")  # browsers fetch it with Accept: */*
    assert r.status_code == 200 and r.json() == {"name": "x"}
    assert c.get("/nope.json").status_code == 404  # unknown files are still real 404s
