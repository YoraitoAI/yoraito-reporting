from yoraito_reporting.daemon import create_app
from fastapi.testclient import TestClient


def test_daemon_health():
    app = create_app()
    c = TestClient(app)
    r = c.get("/api/health")
    assert r.status_code == 200