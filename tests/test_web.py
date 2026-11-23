from fastapi.testclient import TestClient
from yoraito_reporting.web.app import app

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_index_page():
    r = client.get("/")
    assert r.status_code == 200
    assert "yoraito-reporting" in r.text


def test_list_kpis():
    r = client.get("/api/kpis")
    assert r.status_code == 200
    data = r.json()
    assert len(data) >= 10


def test_evaluate_kpi():
    r = client.post("/api/kpis/evaluate", json={"formula": "a + b", "values": {"a": 10, "b": 5}})
    assert r.status_code == 200
    assert r.json()["result"] == "15"