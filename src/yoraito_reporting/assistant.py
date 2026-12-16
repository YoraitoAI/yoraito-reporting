"""The in-app AI assistant (chat bubble), backed by OpenRouter.

Rules that keep it consistent with the rest of the app ("all figures computed by code, never by AI"):

* the assistant is **off by default** and only runs when the person switches it on in the sidebar;
* it never computes a figure: every number it may quote comes from a text summary of what the code already computed for the
  report on screen (:func:`build_context`), and the system prompt tells it to use only those numbers;
* the API key belongs to the **server**: ``OPENROUTER_API_KEY`` from the environment or a ``.env`` file (same name the other yoraito
  services use). Users only switch the assistant on; they never type, see or replace a key, and it is never sent to the browser.

Only the standard library is used for the HTTP call, so nothing extra has to be installed.
"""

from __future__ import annotations

import json
import os
import threading
import urllib.error
import urllib.request
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Any

from .atomic import replace

DEFAULT_MODEL = ""  # no default model: the administrator sets OPENROUTER_MODEL
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
MAX_HISTORY, MAX_MESSAGE, MAX_REPLY_TOKENS, TIMEOUT = 12, 4000, 900, 60


class AssistantError(Exception):
    """A problem to show the person as it is (no key, bad key, no credit, network, ...). ``status`` is the HTTP code to answer with."""

    def __init__(self, message: str, status: int = 502) -> None:
        super().__init__(message)
        self.status = status


# -- the server's key, and the on/off switch ------------------------------------------------------------------------

def load_env_file(*folders: Path) -> list[Path]:
    """Read ``KEY=value`` lines from a ``.env`` file in each folder (default: the folder the server was started in and the project
    folder) into the environment. A variable that is already set is never overridden, so a real environment variable wins."""
    found = []
    for folder in folders or (Path.cwd(), Path(__file__).resolve().parents[2]):
        path = Path(folder) / ".env"
        try:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        except OSError:
            continue
        found.append(path)
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, _, value = line.partition("=")
            name, value = name.strip().removeprefix("export ").strip(), value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            if name and value:
                os.environ.setdefault(name, value)
    return found


class AiSettings:
    """Only the on/off switch is stored (``ai_settings.json`` in the data folder). The **key and model belong to the server**:
    ``OPENROUTER_API_KEY`` and ``OPENROUTER_MODEL`` from the environment or a ``.env`` file. Users never type or see a key."""

    def __init__(self, root: Path) -> None:
        self.path = Path(root) / "ai_settings.json"
        self._lock = threading.RLock()

    def _read(self) -> dict:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f"{self.path.name}.{uuid.uuid4().hex}.tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        replace(tmp, self.path)

    def api_key(self) -> str:
        return (os.environ.get("OPENROUTER_API_KEY") or "").strip()

    def model(self) -> str:
        return (os.environ.get("OPENROUTER_MODEL") or "").strip()

    def enabled(self) -> bool:
        return bool(self._read().get("enabled"))

    def public(self) -> dict:
        """What the browser may see: on or off, and whether the server has a key and model. Never the key."""
        return {"enabled": self.enabled(), "configured": bool(self.api_key() and self.model()), "model": self.model()}

    def update(self, *, enabled: bool) -> dict:
        with self._lock:
            data = self._read()
            data["enabled"] = bool(enabled)
            self._write(data)
        return self.public()


# -- what the assistant is told ------------------------------------------------------------------------------------

SYSTEM_PROMPT = """You are the assistant inside "yoraito-reporting", a single-user app that turns a trial balance and a budget into a
P&L (budget vs actual), balance sheet, cash flow, scorecard, reliability checks, MIS exports and a review / sign-off step.

You help with three things:
1. Tasks in the app: how to upload a trial balance, import a budget, read a page, download the MIS pack, submit or approve a review.
   Pages: Overview, Scorecard, P&L, Analysis, Balance sheet, Cash flow, Revenue FX, Checks, Reports, Review & sign-off, Data.
2. Summaries and questions about the report on screen. Use ONLY the figures in the REPORT CONTEXT below for anything about this
   company. Quote them exactly as given. Never calculate, estimate or invent a company figure; if the context does not have it,
   say so and say where in the app it might be found. "Favourable" and "adverse" are always meant for profit.
3. General finance and accounting questions (ratios, variances, working capital, IFRS / GAAP concepts, how to read statements).
   Answer these from your own knowledge, keep them practical, and say when something depends on the jurisdiction.

Style: short, plain language, lead with the answer; use bullets for lists; amounts in the units the report uses. You are not a
substitute for the accountant's judgement or for the sign-off step; do not give tax or legal advice as fact."""


def _n(v: Any) -> str:
    try:
        return f"{Decimal(str(v)):,.2f}"
    except Exception:  # noqa: BLE001
        return str(v)


def build_context(result: dict | None, *, title: str = "", page: str = "", period: list[str] | None = None, currency: str = "") -> str:
    """A compact plain-text summary of what the code computed for the report on screen. This is all the model may quote."""
    if not result:
        return "No report is loaded."
    out = [f"Report: {title or 'untitled'}", f"Page the person is on: {page or 'overview'}",
           f"Period: {', '.join(period or result.get('period_months') or []) or 'all periods'}" + (f" | currency/symbol: {currency}" if currency else "")]
    bva = result.get("bva") or {}
    for key, label in (("income", "Income"), ("expenses", "Expenses"), ("net", "Net profit")):
        t = bva.get(key)
        if t:
            out.append(f"{label}: actual {_n(t['actual'])}, budget {_n(t['budget'])}, variance {_n(t['variance'])} ({_n(t['variance_pct'])}%), {t['status']} for profit")
    counts = bva.get("counts")
    if counts:
        out.append("Lines: " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in counts.items()))
    rows = bva.get("rows") or []
    if rows:
        out.append(f"\nP&L lines (line | section | actual | budget | profit impact | status), {min(len(rows), 60)} of {len(rows)}:")
        for r in sorted(rows, key=lambda r: abs(Decimal(str(r.get("profit_impact") or 0))), reverse=True)[:60]:
            out.append(f"- {r['line']} | {r['section']} | {_n(r['actual'])} | {_n(r['budget'])} | {_n(r['profit_impact'])} | {r['status']}")
    if bva.get("drivers"):
        out.append("\nBiggest drivers of the profit variance: " + "; ".join(f"{d['line']} ({_n(d['profit_impact'])})" for d in bva["drivers"]))
    trend = result.get("trend") or []
    if trend:
        out.append("\nBy month: " + "; ".join(", ".join(f"{k} {_n(v) if k != 'month' else v}" for k, v in t.items()) for t in trend[-12:]))
    sc = result.get("scorecard") or {}
    if sc.get("cards"):
        out.append(f"\nScorecard for {sc.get('month')} (previous {sc.get('previous_month')}):")
        for c in sc["cards"]:
            if c.get("value") is not None:
                out.append(f"- {c['name']} [{c.get('unit')}]: {_n(c['value'])}" + (f" (previous {_n(c['previous'])})" if c.get("previous") is not None else "") + f", {c.get('status')}")
    bs = result.get("balance_sheet")
    if bs and bs.get("totals"):
        out.append(f"\nBalance sheet totals ({bs.get('period')}): " + ", ".join(f"{k} {_n(v)}" for k, v in bs["totals"].items() if isinstance(v, (int, float, str, Decimal))))
    cf = result.get("cash_flow")
    if cf:
        out.append("\nCash flow: " + ", ".join(f"{k} {_n(v)}" for k, v in cf.items() if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool)))
    ck = result.get("checks") or {}
    if ck.get("has_data"):
        out.append(f"\nReliability checks: {ck['pass']} pass, {ck['warn']} warning, {ck['fail']} fail; sign-off gate {'open' if ck['gate_open'] else 'CLOSED'}.")
        for c in ck.get("checks", []):
            if c["status"] != "pass":
                out.append(f"- {c['status'].upper()}: {c['check']}: {c['detail']}")
    if result.get("narrative"):
        out.append("\nThe app's own written summary:\n" + str(result["narrative"])[:1500])
    text = "\n".join(out)
    return text[:14000]


# -- the call ------------------------------------------------------------------------------------------------------

def _clean_messages(messages: Any) -> list[dict]:
    if not isinstance(messages, list):
        raise AssistantError("Send the conversation as a list of messages.", 422)
    cleaned = [{"role": m["role"], "content": str(m.get("content", ""))[:MAX_MESSAGE]} for m in messages
               if isinstance(m, dict) and m.get("role") in ("user", "assistant") and str(m.get("content", "")).strip()]
    cleaned = cleaned[-MAX_HISTORY:]
    while cleaned and cleaned[0]["role"] != "user":
        cleaned.pop(0)
    if not cleaned or cleaned[-1]["role"] != "user":
        raise AssistantError("Type a question first.", 422)
    return cleaned


def _friendly(status: int, body: str) -> AssistantError:
    detail = ""
    try:
        err = json.loads(body).get("error") or {}
        detail = str(err.get("message") or "")[:200]
    except Exception:  # noqa: BLE001
        pass
    table = {401: "OpenRouter rejected the server's API key. The administrator needs to check OPENROUTER_API_KEY.",
             402: "The OpenRouter account has no credit left for this model. The administrator needs to add credit or choose a cheaper OPENROUTER_MODEL.",
             403: "OpenRouter refused this request (key restrictions or a moderated prompt).",
             404: "OpenRouter does not know this model name. The administrator needs to check OPENROUTER_MODEL.",
             408: "OpenRouter took too long to answer. Try again.",
             429: "OpenRouter says there are too many requests right now. Wait a moment and try again."}
    return AssistantError(table.get(status) or f"OpenRouter returned an error ({status}). {detail}".strip(), 502)


def chat(settings: AiSettings, messages: Any, context: str, *, opener: Any = None) -> str:
    """Send the conversation to OpenRouter and return the reply text. ``opener`` is for tests (replaces ``urllib.request.urlopen``)."""
    if not settings.enabled():
        raise AssistantError("The AI assistant is switched off. Turn it on in the sidebar.", 403)
    key = settings.api_key()
    if not key:
        raise AssistantError("The AI assistant is not set up on this server yet: the administrator needs to set OPENROUTER_API_KEY (for example in a .env file) and restart.", 400)
    model = settings.model()
    if not model:
        raise AssistantError("The AI assistant has no model set: the administrator needs to set OPENROUTER_MODEL (for example in a .env file) and restart.", 400)
    msgs = _clean_messages(messages)
    base = (os.environ.get("OPENROUTER_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
    payload = {"model": model, "max_tokens": MAX_REPLY_TOKENS, "temperature": 0.2,
               "messages": [{"role": "system", "content": SYSTEM_PROMPT + "\n\nREPORT CONTEXT (computed by the app's code):\n" + context}] + msgs}
    req = urllib.request.Request(base + "/chat/completions", data=json.dumps(payload).encode("utf-8"), method="POST",
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                          "HTTP-Referer": "http://localhost/yoraito-reporting", "X-Title": "yoraito-reporting"})
    try:
        with (opener or urllib.request.urlopen)(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise _friendly(exc.code, exc.read().decode("utf-8", "replace")) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise AssistantError("Cannot reach OpenRouter. Check the internet connection and try again.", 502) from None
    except ValueError:
        raise AssistantError("OpenRouter sent a reply that could not be read.", 502) from None
    try:
        text = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        err = (data.get("error") or {}).get("message") if isinstance(data, dict) else None
        raise AssistantError(f"The model returned no answer. {err or ''}".strip(), 502) from None
    text = (text or "").strip()
    if not text:
        raise AssistantError("The model returned an empty answer. Try rephrasing.", 502)
    return text
