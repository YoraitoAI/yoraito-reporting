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


def test_ingest_endpoint():
    import io
    content = b'[{"tenant_id":"default","source_system":"t","report_name":"P&L","report_key":"k","row_index":1,"row_kind":"data","column_index":0,"row_label":"Rev","value_amount":5,"source_ref":"r"}]'
    r = client.post("/api/ingest?dataset=report_cells", files={"file": ("d.json", io.BytesIO(content), "application/json")})
    assert r.status_code == 200
    assert r.json()["ingested"] == 1


def test_gen_mis():
    r = client.post("/api/reports/mis", json={"title": "MIS", "rows": [{"code": "REV", "value": 1}]})
    assert r.status_code == 200
    assert r.content[:2] == b"PK"


def test_gen_board_pack():
    r = client.post("/api/reports/board_pack", json={"title": "BP", "lines": ["Revenue: 100"], "commentary": "x"})
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")


def test_ai_commentary():
    r = client.post("/api/ai/commentary", json={"data": {"revenue": 50000, "net_income": 25000}})
    assert r.status_code == 200
    assert "commentary" in r.json()


def test_ai_query():
    import io
    content = b'[{"tenant_id":"default","source_system":"t","account_name":"Cash","debit":5,"credit":0,"currency":"USD","as_of":"2026-01-01"}]'
    client.post("/api/ingest?dataset=trial_balance", files={"file": ("d.json", io.BytesIO(content), "application/json")})
    r = client.post("/api/ai/query", json={"question": "how many trial balance rows?", "tenant_id": "default"})
    assert r.status_code == 200
    assert "rows" in r.json()


def test_statements_endpoint():
    r = client.get("/api/statements/profit_and_loss")
    assert r.status_code == 200
    assert r.json()["type"] == "profit_and_loss"


def test_comparison_endpoint():
    r = client.post("/api/comparison", json={"entities": {"A": {"revenue": 100}, "B": {"revenue": 200}}, "metric": "revenue"})
    assert r.status_code == 200
    assert r.json()[0]["entity"] == "B"


def test_trend_endpoint():
    r = client.post("/api/trend", json={"data": [{"period": "2026-01", "value": 10}, {"period": "2026-02", "value": 12}]})
    assert r.status_code == 200
    assert len(r.json()) == 2


def test_forecast_endpoint():
    r = client.post("/api/forecast", json={"data": [{"period": "2026-01", "value": 10}, {"period": "2026-02", "value": 12}], "periods": 2})
    assert r.status_code == 200
    assert len(r.json()) == 4