import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app import google_auth

CID = "test-client-id.apps.googleusercontent.com"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(key=KEY, **over):
    claims = {
        "iss": "https://accounts.google.com",
        "aud": CID,
        "sub": "1234567890",
        "email": "Student@Example.com",
        "email_verified": True,
        "exp": int(time.time()) + 600,
    }
    claims.update(over)
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm="RS256", headers={"kid": "k1"})


@pytest.fixture()
def configured(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CID)
    monkeypatch.setattr(google_auth._jwks, "get_signing_key_from_jwt", lambda t: SimpleNamespace(key=KEY.public_key()))


def test_valid_token_is_accepted(configured):
    assert google_auth.verify_google_token(token())["email"] == "Student@Example.com"


@pytest.mark.parametrize(
    "bad",
    [
        {"aud": "someone-elses-client"},
        {"iss": "https://evil.example.com"},
        {"exp": int(time.time()) - 10},
        {"email_verified": False},
        {"email": None},
    ],
)
def test_bad_claims_are_rejected(configured, bad):
    with pytest.raises(google_auth.GoogleAuthError):
        google_auth.verify_google_token(token(**bad))


def test_token_signed_by_another_key_is_rejected(configured):
    with pytest.raises(google_auth.GoogleAuthError):
        google_auth.verify_google_token(token(key=OTHER_KEY))


def test_unconfigured_server_refuses(monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    with pytest.raises(google_auth.GoogleAuthError):
        google_auth.verify_google_token("x" * 30)


# ---- endpoints ----


def fake_verify(email="student@example.com"):
    return lambda credential: {"email": email, "sub": "1"}


def test_config_endpoint_reports_client_id(client, monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    assert client.get("/auth/config").json() == {"google_client_id": None}
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CID)
    assert client.get("/auth/config").json() == {"google_client_id": CID}


def test_google_login_creates_an_account_and_logs_in(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CID)
    monkeypatch.setattr(google_auth, "verify_google_token", fake_verify("New.Person@Example.com"))
    r = client.post("/auth/google", json={"credential": "x" * 30})
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/settings", headers=h).json()["display_name"] == "new.person"
    # Same Google account again: same user, not a duplicate.
    again = client.post("/auth/google", json={"credential": "x" * 30}).json()["access_token"]
    assert client.get("/settings", headers={"Authorization": f"Bearer {again}"}).status_code == 200


def test_google_login_links_to_an_existing_password_account_by_email(client, headers, monkeypatch):
    client.post("/assignments", json={"title": "Existing work"}, headers=headers)
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CID)
    monkeypatch.setattr(google_auth, "verify_google_token", fake_verify("a@example.com"))  # conftest user
    t = client.post("/auth/google", json={"credential": "x" * 30}).json()["access_token"]
    items = client.get("/assignments", headers={"Authorization": f"Bearer {t}"}).json()
    assert [a["title"] for a in items] == ["Existing work"]


def test_google_only_accounts_cannot_use_password_login(client, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CID)
    monkeypatch.setattr(google_auth, "verify_google_token", fake_verify("g@example.com"))
    client.post("/auth/google", json={"credential": "x" * 30})
    r = client.post("/auth/login", json={"email": "g@example.com", "password": "password123"})
    assert r.status_code == 401


def test_google_login_errors(client, monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    assert client.post("/auth/google", json={"credential": "x" * 30}).status_code == 503
    monkeypatch.setenv("GOOGLE_CLIENT_ID", CID)

    def boom(credential):
        raise google_auth.GoogleAuthError("That Google sign-in couldn't be verified")

    monkeypatch.setattr(google_auth, "verify_google_token", boom)
    assert client.post("/auth/google", json={"credential": "x" * 30}).status_code == 401
    assert client.post("/auth/google", json={"credential": "short"}).status_code == 422
