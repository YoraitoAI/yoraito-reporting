from yoraito_reporting.ai import (draft_commentary, suggest_anomaly, nl_to_sql,
                                 run_nl_query, detect_anomalies, _is_safe_sql)


def test_draft_commentary():
    def llm(p):
        return "Revenue grew."
    assert draft_commentary(llm, {"revenue": 100}) == "Revenue grew."


def test_suggest_anomaly():
    def llm(p):
        return "No anomalies."
    assert suggest_anomaly(llm, [1, 2, 3]) == "No anomalies."


def test_nl_to_sql():
    def llm(p):
        return "SELECT COUNT(*) AS n FROM trial_balance"
    sql = nl_to_sql(llm, "how many rows?", "trial_balance(tenant_id, account_name)")
    assert sql.startswith("SELECT")


def test_is_safe_sql():
    assert _is_safe_sql("SELECT 1") is True
    assert _is_safe_sql("SELECT 1; DROP TABLE x") is False
    assert _is_safe_sql("DELETE FROM x") is False


def test_run_nl_query():
    from yoraito_core.storage import SnapshotStore
    from yoraito_reporting.ingest import ingest_trial_balance
    from yoraito_reporting.paths import snapshot_root
    store = SnapshotStore(snapshot_root())
    ingest_trial_balance(store, "t1", [{"account_name": "Cash", "debit": 5, "credit": 0,
                                       "currency": "USD", "as_of": "2026-01-01"}])

    def llm(p):
        return "SELECT COUNT(*) AS n FROM trial_balance"
    res = run_nl_query(llm, "count rows", "trial_balance", store, "t1")
    assert res["rows"][0]["n"] == 1
    assert "sql" in res


def test_detect_anomalies():
    series = [1, 2, 3, 100]
    out = detect_anomalies(series)
    assert len(out) >= 1
    assert out[0]["value"] == 100


def test_detect_anomalies_empty():
    assert detect_anomalies([]) == []


def test_llm_from_env_none():
    from yoraito_reporting.ai import llm_from_env
    # no env configured -> None
    assert llm_from_env() is None


def test_as_callable():
    from yoraito_core.llm import LLM, ProviderConfig
    from yoraito_reporting.ai import as_callable
    llm = LLM(ProviderConfig(name="openai", model="m", base_url="http://x", api_key="k"),
              transport=lambda *a, **kw: (200, {"choices": [{"message": {"content": "hi"}}], "usage": {}}))
    call = as_callable(llm)
    assert call("prompt") == "hi"

def test_opencode_fallback_needs_a_key_set_on_purpose(tmp_path, monkeypatch):
    import json as _json
    from yoraito_reporting import ai
    auth = tmp_path / ".local" / "share" / "opencode"
    auth.mkdir(parents=True)
    (auth / "auth.json").write_text(_json.dumps({"opencode-go": {"key": "sk-opencode-login"}}), encoding="utf-8")
    import pathlib
    monkeypatch.setattr(pathlib.Path, "home", lambda: tmp_path)
    assert ai.llm_from_opencode() is None                       # OpenCode's saved login is not used
    monkeypatch.setenv("OPENCODE_GO_API_KEY", "sk-set-on-purpose")
    assert ai.llm_from_opencode() is not None


def test_opencode_transport_sends_no_built_in_session(monkeypatch):
    import httpx
    from yoraito_reporting import ai
    seen = {}

    class Client:
        def __init__(self, **kw): pass
        def request(self, method, url, headers=None, json=None, timeout=None):
            seen.update(headers or {})
            return httpx.Response(200, json={"ok": True})
        def close(self): pass
    monkeypatch.setattr(httpx, "Client", Client)
    monkeypatch.delenv("AI_SESSION_ID", raising=False)
    ai._opencode_transport("POST", "https://example.invalid/v1/chat/completions", {}, {}, 5)
    assert "x-opencode-session" not in seen
    monkeypatch.setenv("AI_SESSION_ID", "ses_mine")
    ai._opencode_transport("POST", "https://example.invalid/v1/chat/completions", {}, {}, 5)
    assert seen["x-opencode-session"] == "ses_mine"
