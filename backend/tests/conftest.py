import os

os.environ["DATABASE_URL"] = "sqlite:///./test.db"

import pytest
from fastapi.testclient import TestClient

from app.db import Base, engine
from app.main import app


@pytest.fixture()
def client():
    from app import social

    social.limiter.reset()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def headers(client):
    r = client.post("/auth/register", json={"email": "a@example.com", "password": "password123"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
