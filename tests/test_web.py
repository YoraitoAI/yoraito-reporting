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


def test_get_kpi():
    r = client.get("/api/kpis/revenue")
    assert r.status_code == 200
    assert r.json()["code"] == "revenue"


def test_get_kpi_not_found():
    r = client.get("/api/kpis/nope_xyz")
    assert r.status_code == 404


def test_lineage_endpoint():
    r = client.get("/api/lineage/rev")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_dashboard_endpoint():
    r = client.get("/api/dashboard")
    assert r.status_code == 200