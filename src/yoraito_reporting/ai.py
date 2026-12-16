"""AI integration helpers.

AI proposes; code executes. The LLM never computes numbers: it may draft
text or propose SQL, and the code validates and runs it. No AI-generated
numbers ever reach the output.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from decimal import Decimal
from typing import Any, Callable

from yoraito_core.llm import LLM, ProviderConfig
from . import ai_config
from .query import run_sql
from .money import percentage_change

OLLAMA_URL = "http://localhost:11434"


def _is_local(base_url: str) -> bool:
    return ai_config.is_local_url(base_url) or "localhost" in base_url.lower() or "127.0.0.1" in base_url


def _local_models(base_url: str) -> list[str]:
    root = base_url.rstrip("/")
    ollama_root = root[:-3] if root.endswith("/v1") else root
    for url in (f"{ollama_root}/api/tags", f"{root}/models"):
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                data = json.loads(resp.read())
            if "models" in data:
                return [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            if "data" in data:
                return [m.get("id", "") for m in data.get("data", []) if m.get("id")]
        except Exception:
            continue
    return []


def _resolve_config() -> dict | None:
    env = ai_config.effective_env()
    provider = env["provider"]
    if provider in ("off", "none"):
        return None
    api_key = env["api_key"]
    base_url = env["base_url"]
    model = env["model"]
    if provider == "auto":
        if api_key.startswith("sk-ant-"):
            provider = "anthropic"
        elif base_url and _is_local(base_url):
            provider = "ollama"
        elif api_key:
            provider = "openai"
        elif base_url:
            provider = "openai"
        else:
            if _local_models(OLLAMA_URL):
                provider = "ollama"
            else:
                return None
    if provider == "anthropic":
        return {"provider": "anthropic", "model": model or "claude-sonnet-5-5",
                "base_url": "https://api.anthropic.com", "api_key": api_key, "local": False}
    if provider == "ollama":
        base_url = base_url or f"{OLLAMA_URL}/v1"
        model = model or (_local_models(base_url) or ["llama3.2"])[0]
        return {"provider": "ollama", "model": model, "base_url": base_url, "api_key": api_key or "ollama", "local": True}
    if provider == "openai":
        local = _is_local(base_url or "")
        base_url = base_url or "https://api.openai.com/v1"
        model = model or ((_local_models(base_url) or ["gpt-4o-mini"])[0] if local else "gpt-4o-mini")
        return {"provider": "openai", "model": model, "base_url": base_url, "api_key": api_key, "local": local}
    return None


def describe_model() -> dict:
    cfg = _resolve_config()
    if cfg is None:
        return {"configured": False}
    return {"configured": True, "provider": cfg["provider"], "model": cfg["model"], "local": cfg["local"]}


def llm_from_env(prefix: str = "YORAITO") -> LLM | None:
    """Build a core LLM from saved AI settings or YORAITO_AI_* environment variables; None when AI is off."""
    cfg = _resolve_config()
    if cfg is None:
        return None
    return LLM(ProviderConfig(name=cfg["provider"], model=cfg["model"], base_url=cfg["base_url"],
                              api_key=cfg["api_key"] or None))


def _opencode_transport(method: str, url: str, headers: dict, body: dict | None, timeout: float) -> tuple[int, dict]:
    import httpx
    session_id = os.environ.get("AI_SESSION_ID") or "ses_df7c7cce9ffems7mgs6RMzYVWm"
    h = dict(headers or {})
    h["x-opencode-session"] = session_id
    client = httpx.Client(trust_env=False, timeout=timeout)
    try:
        response = client.request(method, url, headers=h, json=body, timeout=timeout)
        try:
            data = response.json()
        except Exception:
            data = {"text": response.text}
        return response.status_code, data
    finally:
        client.close()


def llm_from_opencode() -> LLM | None:
    """Build a core LLM using OpenCode Go (DeepSeek) config, mirroring yoraito-dd.

    Reads key from YORAITO_AI_KEY / OPENCODE_GO_API_KEY env, or ~/.local/share/opencode/auth.json.
    Endpoint defaults to https://opencode.ai/inference/go/openai/v1, model deepseek-v4.1-flash.
    """
    import json
    from pathlib import Path
    key = os.environ.get("YORAITO_AI_KEY") or os.environ.get("OPENCODE_GO_API_KEY")
    if not key:
        try:
            auth = json.loads((Path.home() / ".local" / "share" / "opencode" / "auth.json").read_text())
            entry = auth.get("opencode-go") or {}
            key = entry.get("key") or entry.get("api_key")
        except Exception:
            key = None
    if not key:
        return None
    endpoint = os.environ.get("YORAITO_AI_ENDPOINT") or "https://opencode.ai/inference/go/openai/v1"
    model = os.environ.get("YORAITO_AI_MODEL") or "deepseek-v4.1-flash"
    try:
        return LLM(ProviderConfig(name="openai", model=model, base_url=endpoint, api_key=key),
                   transport=_opencode_transport)
    except Exception:
        return None


def default_llm() -> LLM | None:
    """Use the saved AI settings / YORAITO_AI_* configuration; fall back to OpenCode Go only when AI was not turned off."""
    env = ai_config.effective_env()
    if env["provider"] in ("off", "none"):
        return None
    llm = llm_from_env()
    if llm is not None:
        return llm
    return llm_from_opencode()


def as_callable(llm: LLM) -> Callable[[str], str]:
    """Wrap a core LLM into the simple (prompt -> str) callable used by ai helpers."""
    def call(prompt: str) -> str:
        return llm.get_llm_call()(prompt)
    return call


def _llm(llm: Callable[[str], str], prompt: str) -> str:
    return llm(prompt)


def draft_commentary(llm: Callable[[str], str], data: dict[str, Any]) -> str:
    prompt = f"Draft a short factual commentary for this financial data (no invented numbers): {data}"
    return _llm(llm, prompt)


def suggest_anomaly(llm: Callable[[str], str], series: list[Any]) -> str:
    prompt = f"Identify anomalies in this series (numbers already computed): {series}"
    return _llm(llm, prompt)


def nl_to_sql(llm: Callable[[str], str], question: str, schema_hint: str) -> str:
    """Ask the LLM to propose a SELECT SQL query. Code validates it."""
    prompt = (f"Given this schema:\n{schema_hint}\n\n"
              f"Write a single SELECT SQL query (no semicolons, no multiple statements) "
              f"to answer: {question}\nReturn only the SQL.")
    sql = _llm(llm, prompt).strip()
    # strip code fences
    sql = re.sub(r"^```(?:sql)?\s*", "", sql, flags=re.I)
    sql = re.sub(r"\s*```$", "", sql)
    return sql.strip()


def _is_safe_sql(sql: str) -> bool:
    s = sql.strip().rstrip(";").strip()
    if ";" in s:
        return False
    low = s.lower()
    if not low.startswith("select"):
        return False
    forbidden = ("insert", "update", "delete", "drop", "alter", "create", "attach", "copy")
    for w in forbidden:
        if re.search(r"\b" + w + r"\b", low):
            return False
    return True


def run_nl_query(llm: Callable[[str], str], question: str, schema_hint: str,
                 store, tenant_id: str) -> dict[str, Any]:
    """Propose SQL via LLM, validate, execute via code. Returns results."""
    sql = nl_to_sql(llm, question, schema_hint)
    if not _is_safe_sql(sql):
        raise ValueError(f"unsafe or non-SELECT SQL proposed: {sql}")
    sql = sql.strip().rstrip(";").strip()
    rows = run_sql(store, tenant_id, sql)
    return {"question": question, "sql": sql, "rows": rows}


def detect_anomalies(series: list[float], z_threshold: float = 1.5) -> list[dict[str, Any]]:
    """Code-based outlier detection (z-score). No LLM, no invented numbers."""
    if not series:
        return []
    n = len(series)
    mean = sum(series) / n
    var = sum((x - mean) ** 2 for x in series) / n
    std = var ** 0.5
    out = []
    for i, x in enumerate(series):
        z = (x - mean) / std if std else 0.0
        if abs(z) >= z_threshold:
            out.append({"index": i, "value": x, "z_score": round(z, 3)})
    return out