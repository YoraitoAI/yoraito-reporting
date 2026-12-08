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


class _FakeLLM:
    def __init__(self, text):
        self.text = text

    def get_llm_call(self):
        return lambda prompt: self.text


def test_ai_commentary(monkeypatch):
    import yoraito_reporting.ai as ai
    monkeypatch.setattr(ai, "default_llm", lambda: _FakeLLM("Revenue grew 20%."))
    r = client.post("/api/ai/commentary", json={"data": {"revenue": 50000, "net_income": 25000}})
    assert r.status_code == 200
    assert "commentary" in r.json()


def test_ai_query(monkeypatch):
    import io
    import yoraito_reporting.ai as ai
    monkeypatch.setattr(ai, "default_llm", lambda: _FakeLLM("SELECT COUNT(*) AS n FROM trial_balance"))
    content = b'[{"tenant_id":"default","source_system":"t","account_name":"Cash","debit":5,"credit":0,"currency":"USD","as_of":"2026-01-01"}]'
    client.post("/api/ingest?dataset=trial_balance", files={"file": ("d.json", io.BytesIO(content), "application/json")})
    r = client.post("/api/ai/query", json={"question": "how many trial balance rows?", "tenant_id": "default"})
    assert r.status_code == 200
    assert "rows" in r.json()


def test_ai_off_without_a_model():
    r = client.post("/api/ai/commentary", json={"data": {"revenue": 1}})
    assert r.status_code == 503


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


def test_cash_flow_endpoint():
    r = client.post("/api/cash_flow", json={"values": {"operating_cash_flow": 100, "investing_cash_flow": -20, "financing_cash_flow": -10, "beginning_cash": 50}})
    assert r.status_code == 200
    assert "waterfall" in r.json()


def test_profitability_endpoint():
    r = client.post("/api/profitability", json={"values": {"revenue": 100, "cogs": 40, "operating_expenses": 20}})
    assert r.status_code == 200
    assert "net_income" in r.json()


def test_insights_endpoint():
    r = client.post("/api/insights", json={"entities": {"A": {"revenue": 100}, "B": {"revenue": 200}}, "metrics": ["revenue"]})
    assert r.status_code == 200
    assert "portfolio" in r.json()


def test_benchmark_endpoint():
    r = client.post("/api/benchmark", json={"entities": {"A": {"revenue": 100}, "B": {"revenue": 200}}, "metric": "revenue"})
    assert r.status_code == 200
    assert r.json()[0]["entity"] == "B"


def test_templates_endpoint():
    r = client.post("/api/templates", json={})
    assert r.status_code == 200
    assert len(r.json()) >= 5
    r2 = client.post("/api/templates", json={"template_id": "board_pack"})
    assert r2.status_code == 200
    assert "sections" in r2.json()


def test_auto_text_endpoint():
    r = client.post("/api/auto_text", json={"text": "Revenue: {{revenue}}", "values": {"revenue": 100}})
    assert r.status_code == 200
    assert r.json()["resolved"] == "Revenue: 100"


def test_three_way_forecast_endpoint():
    r = client.post("/api/forecast/three_way", json={"values": {"revenue": 100, "cogs": 40, "operating_expenses": 20}, "periods": 3})
    assert r.status_code == 200
    assert "pl" in r.json()


def test_lineage_chain_endpoint():
    r = client.post("/api/lineage/chain", json={"kpi_id": "rev", "tenant_id": "default"})
    assert r.status_code == 200
    assert "levels" in r.json()


def test_divisional_endpoint():
    r = client.post("/api/divisional", json={"rows": [{"department": "Sales", "revenue": 100, "expenses": 40}], "dimension": "department"})
    assert r.status_code == 200


def test_goalseek_endpoint():
    r = client.post("/api/goalseek", json={"target": 1000, "current": 800, "driver": "revenue", "sensitivity": 0.5})
    assert r.status_code == 200
    assert "gap" in r.json()


def test_sharing_endpoint():
    r = client.post("/api/sharing/share", json={"report_id": "r1", "emails": ["a@b.com"], "role": "viewer"})
    assert r.status_code == 200
    assert r.json()["shared"] is True


def test_presentation_endpoint():
    r = client.post("/api/presentation", json={"report": {"id": "r1", "title": "R"}})
    assert r.status_code == 200
    assert r.json()["mode"] == "presentation"


def test_observation_endpoint():
    r = client.post("/api/observation", json={"values": {"revenue": 100}, "rules": [{"kpi": "revenue", "operator": ">", "threshold": 50, "message": "high"}]})
    assert r.status_code == 200
    assert len(r.json()["messages"]) == 1


def test_notifications_endpoint():
    r = client.post("/api/notifications", json={"action": "create", "user_id": "u1", "title": "T", "message": "M"})
    assert r.status_code == 200


def test_nfc_endpoint():
    r = client.post("/api/non_financial_consolidation", json={"entities": {"A": {"employees": 10}}, "metric": "employees"})
    assert r.status_code == 200
    assert r.json()["total"] == 10


def test_branded_endpoint():
    r = client.post("/api/reports/branded", json={"title": "BP", "lines": ["L1"], "brand": {"company_name": "Acme"}})
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")


def test_schedule_endpoint():
    r = client.post("/api/reports/schedule", json={"report_id": "r1", "schedule": "daily", "recipients": ["a@b.com"]})
    assert r.status_code == 200
    assert r.json()["status"] == "scheduled"


def test_sidecar_endpoint():
    r = client.post("/api/lineage/sidecar", json={"kpi_id": "rev", "tenant_id": "default"})
    assert r.status_code == 200
    assert "lineage" in r.json()