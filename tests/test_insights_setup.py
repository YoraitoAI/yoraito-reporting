from fastapi.testclient import TestClient

from yoraito_reporting.web.app import app

client = TestClient(app)


def test_the_first_admin_can_be_created_once_on_this_computer():
    assert client.get("/api/auth/me").json()["configured"] is False
    r = client.post("/api/auth/setup", json={"username": "admin", "password": "a-long-password"})
    assert r.status_code == 200
    assert r.json()["authenticated"] is True
    assert r.json()["user"]["role"] == "admin"
    assert client.get("/api/auth/me").json()["configured"] is True
    again = client.post("/api/auth/setup", json={"username": "second", "password": "another-password"})
    assert again.status_code == 409


def test_setup_refuses_a_short_password():
    r = client.post("/api/auth/setup", json={"username": "admin", "password": "short"})
    assert r.status_code == 422
    assert client.get("/api/auth/me").json()["configured"] is False
